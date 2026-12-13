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

  async #post(path, fields, multipart = false) {
    const payload = {...fields, api_key:this.key}
    const form = new FormData()
    if (multipart) for (const [key,value] of Object.entries(payload)) form.set(key,value)
    const response = await this.request('https://mkpservice.shippop.dev/'+path+'/', {
      method:'POST', redirect:'error', signal:AbortSignal.timeout(20000),
      headers:multipart ? {} : {'Content-Type':'application/json'},
      body:multipart ? form : JSON.stringify(payload)
    })
    check(response.ok)
    const result = await response.json()
    check(result.status === true && !JSON.stringify(result).includes(this.key))
    return result
  }

  async quote(input) {
    const {data} = await this.#post('pricelist',{data:{0:{...input,showall:1}}})
    check(data?.[0] && typeof data[0] === 'object')
    const rates = []
    for (const [code,row] of Object.entries(data[0])) {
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
