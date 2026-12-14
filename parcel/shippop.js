import {carriers, satang} from './public/model.js'

function check(valid) {
  if (!valid) throw new Error('Invalid SHIPPOP response')
}

function identifier(value) {
  check((typeof value === 'string' || Number.isSafeInteger(value)) && /^[a-zA-Z0-9_-]{1,100}$/.test(value))
  return String(value)
}

// Sandbox only. Neither the hostname nor the path can be supplied by a client.
export class Shippop {
  constructor(key, email, request = fetch) {
    if (!key?.trim()) throw new Error('Missing SHIPPOP_SANDBOX_API_KEY')
    this.key = key.trim()
    this.email = email
    this.request = request
  }

  async #post(path, fields, multipart = false, authenticated = true) {
    const payload = authenticated ? {...fields, api_key:this.key} : fields
    const form = new FormData()
    if (multipart) for (const [key,value] of Object.entries(payload)) form.set(key,value)
    const response = await this.request('https://mkpservice.shippop.dev/'+path+'/', {
      method:'POST', redirect:'error', signal:AbortSignal.timeout(20000),
      headers:multipart ? {} : {'Content-Type':'application/json'},
      body:multipart ? form : JSON.stringify(payload)
    })
    if (!response.ok) throw new Error('HTTP '+response.status)
    const result = await response.json()
    check(!JSON.stringify(result).includes(this.key))
    if (result.status !== true) {
      const code = /^\d{3,5}$/.test(result.code) ? result.code : 'unknown'
      const message=String(result.message ?? result.msg ?? '')
      const reason=['date','email','permission','not found','no data','empty','required','invalid','ไม่พบ','วันที่','สิทธิ์']
        .find(word=>message.toLowerCase().includes(word))
      const error=new Error('Rejected '+code)
      error.category=reason
      throw error
    }
    return result
  }

  async couriers(username,password) {
    check(username && password)
    const response=await this.request('https://api.shippop.dev/v1/couriers/api/courier/information/TH',{
      headers:{Authorization:'Basic '+Buffer.from(username+':'+password).toString('base64')},
      redirect:'error',signal:AbortSignal.timeout(15000)
    })
    check(response.ok)
    const {data}=await response.json()
    check(data && typeof data==='object')
    return Object.values(data).map(row=>({code:identifier(row.courier_code),name:String(row.courier_name)}))
  }

  async services(input) {
    const {data} = await this.#post('pricelist',{data:{0:{...input,showall:1}}})
    check(data?.[0] && typeof data[0] === 'object')
    return data[0]
  }

  async quote(input) {
    const services = await this.services(input)
    const rates = []
    for (const [code,row] of Object.entries(services)) {
      if (!Object.hasOwn(carriers,code) || row.available !== true || row.courier_code !== code) continue
      const shipping = satang(row.price)
      const codFee = satang(row.price_cod ?? 0) + satang(row.price_cod_vat ?? 0)
      rates.push({code,shipping,codFee,cost:shipping+codFee,eta:String(row.estimate_time ?? '').slice(0,100)})
    }
    return rates.sort((a,b)=>a.cost-b.cost)
  }

  async book(input,code) {
    check(this.email && Object.hasOwn(carriers,code))
    const result = await this.#post('booking',{email:this.email,data:[{...input,courier_code:code}]})
    const item = result.data?.[0]
    check(item?.status === true && item.courier_code === code && /^[1-9]\d*$/.test(result.purchase_id))
    return {purchase:identifier(result.purchase_id), reference:identifier(item.tracking_code),
      providerDiscount:satang(item.discount ?? 0),
      cost:satang(result.total_price)+satang(result.total_cod_charge ?? 0)+satang(result.total_cod_charge_vat ?? 0)}
  }

  async confirm(order) {
    const {result} = await this.#post('confirm',{purchase_id:order.purchase},true)
    const row = result?.[0]
    check(row?.status === true && row.courier_code === order.code && row.tracking_code === order.reference)
    return {tracking:identifier(row.courier_tracking_code)}
  }

  async track(order) {
    const item=await this.#post('tracking',{tracking_code:order.reference},false,false)
    check(item.tracking_code===order.reference && item.courier_code===order.code && item.order_status)
    return {status:identifier(item.order_status), events:Object.values(item.state ?? {}).map(row=>({
      time:String(row.datetime), description:String(row.description)
    }))}
  }

  async purchase(order) {
    const result=await this.#post('tracking_purchase',{purchase_id:order.purchase},true)
    check(String(result.purchase_id)===order.purchase && result.data?.[0]?.tracking_code===order.reference)
    return identifier(result.purchase_status)
  }

  async codReport(day,end=day) {
    const result=await this.#post('report-cod',{filter_date:'SHIPPING',start_date:day,end_date:end})
    check(Array.isArray(result.data))
    return result.data
  }

  async codSummary(day) {
    const result=await this.#post('report-cod/summary',{start_date:day,end_date:day})
    check(result.summary && typeof result.summary==='object')
  }

  async codTransfers(day) {
    const result=await this.#post('report-cod/transfer/date',{start_date:day,end_date:day})
    check(result.data && typeof result.data==='object')
  }

  async pickups(day) {
    const result=await this.#post('pickup',{page:1,created_at:{start:day+' 00:00:00',end:day+' 23:59:59'}})
    check(Array.isArray(result.data?.items))
  }

  async label(order) {
    const {pdf} = await this.#post('label',{purchase_id:order.purchase,type:'pdf',size:'sticker4x6'})
    const bytes = Buffer.from(pdf,'base64')
    check(bytes.subarray(0,5).toString() === '%PDF-')
    return bytes
  }

  async pickup(order,datetime) {
    check(['FLE','EMST'].includes(order.code) && order.tracking)
    const body = {tracking_code:order.tracking,num_of_parcel:1}
    if (order.code === 'EMST') body.datetime_pickup = datetime
    const result = await this.#post('calltopickup',body)
    check(result.data?.status !== false)
    return {ticket:identifier(result.courier_ticket_id), pickup:identifier(result.courier_pickup_id)}
  }
}
