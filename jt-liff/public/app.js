import {rules} from './rules.mjs'
const services = {
 pickup:['ขอรถเข้ารับ','ย่านหรือหมู่บ้าน','จำนวนกล่อง','วันและเวลาที่สะดวก'],
 express:['เช็กค่าส่ง','รหัสไปรษณีย์ปลายทาง','น้ำหนัก (กก.)','กว้าง × ยาว × สูง (ซม.)'],
 pack:['กล่องและกันกระแทก','สินค้าที่ส่งและความเปราะบาง','ขนาดสินค้า (ซม.)','จำนวนชิ้น'],
 drop:['ฝาก Drop-off','ชื่อแอป','ขนส่งที่แอประบุ'],
 hours:['เวลาเปิดร้าน','ขนส่งและเวลาที่จะแวะมา'],
 branch:['พิกัดร้าน']
}
const $ = s => document.querySelector(s)
const link = (label,url) => Object.assign(document.createElement('a'),{textContent:label,href:url})
const chat = text => link('เปิดแชตร้านใน LINE','https://line.me/R/oaMessage/%40699pewdz/?'+encodeURIComponent(text))
function select(key) {
 const [title,...fields]=services[key]
 const rule=rules.find(r=>r.key===key)
 for(const button of $('nav').children) button.setAttribute('aria-pressed',button.name===key)
 $('h2').textContent=title
 $('#info').textContent=rule.text.split('https://')[0]
 const form=$('form'), result=$('#result')
 form.replaceChildren()
 result.replaceChildren()
 if(key==='branch'){
   result.append(link('เปิดแผนที่',rule.text.slice(rule.text.indexOf('https://'))),chat('สอบถามเส้นทางมาร้าน'))
   return
 }
 const inputs=fields.map(name=>{
   const label=document.createElement('label')
   const input=Object.assign(document.createElement('input'),{required:true,maxLength:80,pattern:'.*\\S.*'})
   if(name.startsWith('จำนวน'))Object.assign(input,{type:'number',min:1,max:9999})
   if(name.startsWith('น้ำหนัก'))Object.assign(input,{type:'number',min:0.001,step:'any',max:9999})
   if(name.startsWith('รหัส'))Object.assign(input,{inputMode:'numeric',pattern:'[0-9]{5}',maxLength:5})
   label.append(name,input)
   form.append(label)
   return input
 })
 form.append(Object.assign(document.createElement('button'),{textContent:'ตรวจข้อความ'}))
 form.oninput=()=>result.replaceChildren()
 form.onsubmit=e=>{
   e.preventDefault()
   const text=[rule.keywords[0],...fields.map((n,i)=>n+' '+inputs[i].value.trim())].join('\n')
   const p=document.createElement('p')
   p.textContent=text
   result.replaceChildren(p,chat(text),'ตรวจอีกครั้งแล้วกดส่งใน LINE')
   result.scrollIntoView({block:'nearest'})
 }
}
for(const [name,[textContent]] of Object.entries(services)){
 $('nav').append(Object.assign(document.createElement('button'),{name,textContent,onclick:()=>select(name)}))
}
function route(){
 const key=new URLSearchParams(location.search).get('service')
 select(Object.hasOwn(services,key)?key:'pickup')
}
route()
async function init(){
 const {liffId}=await (await fetch('/api/config')).json()
 if(!liffId)return
 await new Promise((resolve,reject)=>{
   document.head.append(Object.assign(document.createElement('script'),{
    src:'https://static.line-scdn.net/liff/edge/2/sdk.js',onload:resolve,onerror:reject}))
 })
 await window.liff.init({liffId})
}
init().catch(()=>console.warn('LINE SDK unavailable'))
