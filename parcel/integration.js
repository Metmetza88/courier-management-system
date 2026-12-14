// One explicit Sandbox exercise. Never print response bodies, IDs or addresses.
import {Shippop} from './shippop.js'
import {example} from './public/model.js'

const key=process.env.SHIPPOP_SANDBOX_API_KEY
if (!key?.trim()) throw new Error('Missing Sandbox credential')
const api=new Shippop(key,process.env.SHIPPOP_SANDBOX_EMAIL || 'test@shippop.com')
const day=new Date(Date.now()+7*3600000).toISOString().slice(0,10)

async function run(name,fn) {
  if (!fn) {
    console.log('SKIP',name,'missing prerequisite')
    process.exitCode=1
    return
  }
  try {
    const result=await fn()
    console.log('PASS',name)
    return result
  } catch (e) {
    console.log('FAIL',name,/^(HTTP \d{3}|Rejected (unknown|\d{3,5}))$/.test(e.message)?e.message:e.name,e.category ?? '')
    process.exitCode=1
  }
}

const {SHIPPOP_SANDBOX_USERNAME:username,SHIPPOP_SANDBOX_PASSWORD:password}=process.env
if (username && password) await run('courier information TH',()=>api.couriers(username,password))
else console.log('SKIP courier information TH: requires separate member Basic Auth')
const services=await run('pricelist',()=>api.services(example))
if (services) {
  for (const [code,row] of Object.entries(services))
    if (/^[A-Z0-9]{2,10}$/.test(code) && row.courier_code===code)
      console.log('RATE',code,row.available===true?'available':'unavailable')
}
await run('COD price',async()=>{
  const rates=await api.quote({...example,cod_amount:300})
  if (!rates.some(row=>row.codFee>0)) throw new Error()
})
for (const method of ['codReport','codSummary','codTransfers','pickups'])
  await run(method,()=>api[method](day))

if (process.env.EXERCISE_ORDER!=='yes') process.exit(process.exitCode || 0)
const code=['FLE','EMST'].find(c=>services?.[c]?.available===true)
const booking=await run('booking',code && (()=>api.book(example,code)))
const order={code,...booking}
const confirmed=await run('confirm',booking && (()=>api.confirm(order)))
await run('tracking_purchase',booking && (()=>api.purchase(order)))
await run('tracking',booking && (()=>api.track(order)))
await run('label PDF',confirmed && (()=>api.label(order)))
const tomorrow=new Date(Date.now()+31*3600000).toISOString().slice(0,10)
await run('calltopickup',confirmed && (()=>api.pickup({...order,...confirmed},tomorrow+' 09:00:00')))
