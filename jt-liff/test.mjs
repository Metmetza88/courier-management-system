import assert from 'node:assert/strict'
import {createHmac} from 'node:crypto'
import {Readable} from 'node:stream'
import webhook from './api/webhook.mjs'
import {rules,jtReply} from './public/rules.mjs'
Object.assign(process.env,{JT_LINE_SECRET:'test',JT_LINE_TOKEN:'mock',JT_BOT_ID:'bot'})
const sent=[]
global.fetch=async(url,opts)=>{sent.push(JSON.parse(opts.body));return {ok:true}}
const events=rules.map(r=>({source:{type:'user'},replyToken:'mock',type:'message',message:{type:'text',text:r.keywords[0]}}))
for(const r of rules)assert.equal(jtReply('jt',{type:'postback',postback:{data:'oa=jt&do='+r.key}}).text,r.text)
events.push({...events[0],source:{type:'group'}},{...events[0],mode:'standby'},{...events[0],message:{type:'text',text:'ขอรถเข้ารับ\nย่าน ตลาด'}})
async function check(destination,secret){
 const raw=Buffer.from(JSON.stringify({events,destination}))
 const req=Object.assign(Readable.from([raw]),{method:'POST',headers:{'x-line-signature':createHmac('sha256',secret).update(raw).digest('base64')}})
 const res={end(){}}
 await webhook(req,res)
 return res.statusCode
}
assert.equal(await check('bot','bad'),401)
assert.equal(await check('other','test'),400)
assert.equal(await check('bot','test'),200)
assert.deepEqual(sent.map(s=>s.messages[0].text),rules.map(r=>r.text))

import {register} from './register.mjs'
await assert.rejects(register(''),/Missing/)
let apps=[]
let creates=0
async function mockLogin(url,options){
  assert.equal(url,'https://api.line.me/liff/v1/apps')
  if(options.method==='GET')return Response.json({apps})
  const payload=JSON.parse(options.body)
  assert.deepEqual(payload.scope,['openid'])
  creates++
  apps.push({...payload,liffId:'123-ABC'})
  return Response.json({liffId:'123-ABC'})
}
assert.equal(await register('test',mockLogin),'123-ABC')
assert.equal(await register('test',mockLogin),'123-ABC')
assert.equal(creates,1)
await assert.rejects(register('test',async()=>new Response(null,{status:401})),/401/)

import {install} from './menu/install.mjs'
let current=null,uploads=0
const mockMenu=async(url,opts)=>{
 const path=new URL(url).pathname.slice('/v2/bot/'.length)
 switch(path){
 case 'info':return Response.json({basicId:'@699pewdz'})
 case 'user/all/richmenu':return current?Response.json(current):new Response(null,{status:404})
 case 'channel/webhook/endpoint':return Response.json({active:true})
 case 'richmenu/validate':{
   const {areas}=JSON.parse(opts.body)
   assert.equal(areas.length,6)
   assert.equal(areas.reduce((a,{bounds:b})=>a+b.width*b.height,0),2500*1686)
   return Response.json({})
 }
 case 'richmenu':return Response.json({richMenuId:'richmenu-abc'})
 case 'richmenu/richmenu-abc/content':
   assert.equal(new URL(url).host,'api-data.line.me')
   assert.ok(opts.body.length<1000000)
   uploads++
   return Response.json({})
 case 'user/all/richmenu/richmenu-abc':
   current={richMenuId:'richmenu-abc'}
   return Response.json({})
 default:throw Error(path)
 }
}
const setup={token:'mock',request:mockMenu,apply:true}
await assert.rejects(install({...setup,request:async()=>Response.json({basicId:'@other'})}),/Wrong OA/)
await install({...setup,apply:false})
assert.equal(uploads,0)
assert.equal((await install(setup)).defaultMenu,'richmenu-abc')
await assert.rejects(install(setup),/preserved/)
assert.equal(uploads,1)
