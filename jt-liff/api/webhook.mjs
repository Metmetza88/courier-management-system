import {createHmac,timingSafeEqual} from 'node:crypto'
import {jtReply} from '../public/rules.mjs'
export const config={api:{bodyParser:false}}
export default async function webhook(req,res){
 const end=code=>{res.statusCode=code;res.end()}
 if(req.method!=='POST')return end(405)
 const {JT_LINE_SECRET:secret,JT_LINE_TOKEN:token,JT_BOT_ID:bot}=process.env
 if(!secret||!token||!bot)return end(503)
 const chunks=[]
 let size=0
 for await(const chunk of req){
   if((size+=chunk.length)>1048576)return end(413)
   chunks.push(chunk)
 }
 const raw=Buffer.concat(chunks)
 const sig=Buffer.from(req.headers['x-line-signature']||'')
 const expected=Buffer.from(createHmac('sha256',secret).update(raw).digest('base64'))
 if(sig.length!==expected.length||!timingSafeEqual(sig,expected))return end(401)
 let body
 try{body=JSON.parse(raw)}catch{return end(400)}
 if(body?.destination!==bot||!Array.isArray(body.events))return end(400)
 let status=200
 for(const event of body.events){
   if(event?.source?.type!=='user'||!event.replyToken)continue
   const message=jtReply('jt',event)
   if(!message)continue
   try{
     const response=await fetch('https://api.line.me/v2/bot/message/reply',{
       method:'POST',signal:AbortSignal.timeout(4000),
       headers:{Authorization:'Bearer '+token,'Content-Type':'application/json'},
       body:JSON.stringify({replyToken:event.replyToken,messages:[message]})
     })
     if(!response.ok)status=502
   }catch{status=502}
 }
 end(status)
}
