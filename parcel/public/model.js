export const carriers = {
  JNTP: 'J&T Express', JNTD: 'J&T Dropoff', FLE: 'Flash Express',
  FLEDS: 'Flash Dropoff', EMST: 'ไปรษณีย์ไทย EMS', SPX: 'SPX Express'
}

export const example = {
  from: {name:'ผู้ส่งตัวอย่าง ทดสอบไม่ต้องเข้ารับ', tel:'0800000000', address:'1 ถนนพญาไท', district:'ถนนพญาไท', state:'ราชเทวี', province:'กรุงเทพมหานคร', postcode:'10400'},
  to: {name:'ผู้รับตัวอย่าง', tel:'0800000000', address:'2 ถนนสีลม', district:'สีลม', state:'บางรัก', province:'กรุงเทพมหานคร', postcode:'10500'},
  parcel: {name:'เสื้อผ้า', weight:1000, width:15, length:20, height:10}, cod_amount:0
}

export function satang(value) {
  if (!['number','string'].includes(typeof value) || !/^\d{1,7}(\.\d{1,2})?$/.test(String(value)))
    throw new Error('จำนวนเงินไม่ถูกต้อง')
  return Math.round(Number(value)*100)
}

export const initialPricing = {markup:1200, fee:500, discount:0}

export function totals(cost, {sale,fee,discount}) {
  if (![cost,sale,fee,discount].every(n=>Number.isSafeInteger(n) && n>=0 && n<1e9)
      || discount>sale+fee) throw new Error('โปรดตรวจสอบราคาและส่วนลด')
  const net = sale+fee-discount
  return {net,profit:net-cost}
}

export function sampleRates(input) {
  const {weight,width,length,height}=input.parcel
  const kg=Math.ceil(Math.max(weight/1000,width*length*height/5000))
  const codFee=Math.ceil(input.cod_amount*3)
  return Object.entries({FLE:29,JNTP:32,SPX:34,EMST:40}).map(([code,base])=>{
    const shipping=(base+(kg-1)*8)*100
    return {code,shipping,codFee,cost:shipping+codFee,eta:code==='EMST'?'1–3 วัน':'1–2 วัน'}
  })
}
