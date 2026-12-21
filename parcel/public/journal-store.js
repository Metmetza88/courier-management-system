import {services} from './bills.js'
import {carriers} from './model.js'

export const parcels=['FLE','JNTP','SPX','EMST']
export const kinds=new Map([...services.map(s=>[s.id,s.name]),...parcels.map(c=>[c,carriers[c]])])
export const dayAt = instant => new Date(Date.parse(instant)+7*3600000).toISOString().slice(0,10)
export const today = ()=>dayAt(new Date().toISOString())

// The carrier printed this number, the operator enters it. Format only, no provider verification.
export function waybill(kind,value){
  if(!parcels.includes(kind))throw Error('เลือกขนส่งตามใบปะหน้า')
  const raw=typeof value==='string'?value.replace(/\s/g,''):''
  if(!/^[A-Za-z0-9]{8,26}$/.test(raw)||!/[0-9]/.test(raw)||/demo|sandbox|test|sample/i.test(raw))
    throw Error('ตรวจเลขจากใบจริง ใช้อักษรอังกฤษและตัวเลข 8–26 ตัว ห้ามใช้เลขทดสอบ')
  const tracking=raw.toUpperCase()
  // Reuse the unique journal key so a second tab cannot add the same label twice.
  return {tracking,ref:kind+'-'+tracking}
}

export function share(amount,bp){
  if(!Number.isSafeInteger(amount)||!Number.isSafeInteger(bp)||bp<0||bp>10000)
    throw Error('อัตราต้องอยู่ระหว่าง 0 ถึง 100%')
  return Math.floor((Math.max(amount,0)*bp+5000)/10000)
}
export function systemFee(entry){
  const bp=entry.system_bp??0
  if(!parcels.includes(entry.kind)&&bp!==0)throw Error('คิดค่าระบบกับพัสดุเท่านั้น')
  return share(amounts(entry).profit,bp)
}
export const sumFees=rows=>rows.reduce((sum,row)=>sum+(row.voided?0:systemFee(row)),0)
export function amounts(entry){
  const {ref,kind,amount,fee,cost,discount}=entry
  if(entry.tracking!==undefined){
    const expected=waybill(kind,entry.tracking)
    if(ref!==expected.ref||entry.tracking!==expected.tracking)throw Error('เลขพัสดุไม่ตรงกับรหัสรายการ')
  }
  if(typeof ref!=='string' || !/^[A-Z][A-Z0-9_-]{2,31}$/.test(ref))
    throw Error('รหัสร้านต้องขึ้นต้นด้วย A–Z ใช้ตัวอักษรอังกฤษ ตัวเลข - หรือ _ รวม 3–32 ตัว')
  if(!kinds.has(kind) || ![amount,fee,cost,discount].every(n=>Number.isSafeInteger(n)&&n>=0&&n<1e9) || amount===0)
    throw Error('กรุณาตรวจประเภทและยอดเงิน ยอดต้องมากกว่า 0 บาท')
  const principal=parcels.includes(kind)?0:amount
  const revenue=amount+fee-discount-principal
  if(revenue<0)throw Error('ส่วนลดเกินรายได้ร้าน')
  return {principal,revenue,profit:revenue-cost,total:revenue+principal}
}
export function rollup(rows){
  const totals={count:0,principal:0,revenue:0,profit:0,total:0,cost:0}
  for(const entry of rows){
    if(entry.voided)continue
    const values=amounts(entry)
    totals.count++
    totals.cost+=entry.cost
    for(const k of Object.keys(values))totals[k]+=values[k]
  }
  return totals
}
export function csv(rows){
  const lines=[['วันที่เวลาไทย','รหัสร้าน','บริการ','ยอดบิลหรือราคาขาย','ค่าบริการ','ต้นทุน','ส่วนลด','ยอดรับแทน','ยอดรับรวม','รายได้ร้าน','กำไรขั้นต้น','สถานะ','อัตราค่าระบบ (%)','ค่าระบบ','กำไรหลังค่าระบบ']]
  const thTime=instant=>new Date(Date.parse(instant)+7*3600000).toISOString().slice(0,19).replace('T',' ')
  for(const entry of rows){
    const {ref,kind,amount,fee,cost,discount,voided}=entry
    const {principal,total,revenue,profit}=amounts(entry)
    const values=[amount,fee,cost,discount,principal,total,revenue,profit]
    lines.push([thTime(entry.created),ref,kinds.get(kind),...values.map(n=>((voided?0:n)/100).toFixed(2)),voided?'ยกเลิก '+thTime(voided):'บันทึกด้วยมือ',
      ((entry.system_bp??0)/100).toFixed(2),((voided?0:systemFee(entry))/100).toFixed(2),
      ((voided?0:profit-systemFee(entry))/100).toFixed(2)])
  }
  return '\uFEFF'+lines.map(line=>line.join(',')).join('\r\n')
}

const conflict='รหัสนี้ถูกบันทึกแล้ว ตรวจประวัติก่อนทำรายการใหม่'
const diskError='เปิดพื้นที่เก็บข้อมูลไม่ได้ โปรดตรวจสิทธิ์และพื้นที่ว่างของเบราว์เซอร์'
const databaseName='express-counter-journal'
const blocked='มีหน้าสมุดร้านอื่นเปิดอยู่ กรุณาปิดแท็บอื่นแล้วลองอีกครั้ง'
export class StorageIssue extends Error {}

function openJournal(version){
  return new Promise((resolve,reject)=>{
    let req, blockedTimer, stopped=false
    const timeout=setTimeout(()=>fail(diskError),8000)
    function clearTimers(){
      clearTimeout(timeout)
      clearTimeout(blockedTimer)
    }
    function fail(message){
      stopped=true
      clearTimers()
      reject(new StorageIssue(message))
    }
    try{
      // Opening the current version works for fresh profiles and previously repaired ones.
      req=version===undefined?indexedDB.open(databaseName):indexedDB.open(databaseName,version)
    }catch{return fail(diskError)}
    // WebKit may briefly report a blocker while the earlier connection is closing.
    req.onblocked=()=>{blockedTimer=setTimeout(()=>fail(blocked),1500)}
    req.onerror=()=>fail(diskError)
    req.onupgradeneeded=()=>{
      clearTimeout(blockedTimer)
      if(stopped)return req.transaction.abort()
      const db=req.result
      const entries=db.objectStoreNames.contains('entries')
        ?req.transaction.objectStore('entries')
        :db.createObjectStore('entries',{keyPath:'ref'})
      if(!entries.indexNames.contains('day'))entries.createIndex('day','day')
    }
    req.onsuccess=()=>{
      clearTimers()
      const db=req.result
      if(stopped)return db.close()
      db.onversionchange=()=>db.close()
      resolve(db)
    }
  })
}

function inspectJournal(db){
  if(!db.objectStoreNames.contains('entries'))return false
  const tx=db.transaction(['entries'],'readonly')
  const entries=tx.objectStore('entries')
  if(entries.keyPath!=='ref')throw new StorageIssue('รูปแบบสมุดไม่ตรงกับรุ่นนี้ ระบบหยุดเพื่อรักษารายการเดิม')
  if(!entries.indexNames.contains('day'))return new Promise((resolve,reject)=>{
    tx.oncomplete=()=>resolve(false)
    tx.onabort=()=>reject(new StorageIssue(diskError))
  })
  const day=entries.index('day')
  if(day.keyPath!=='day'||day.unique)throw new StorageIssue('ดัชนีวันที่ไม่ตรงกับรุ่นนี้ ระบบหยุดเพื่อรักษารายการเดิม')
  return true
}

async function connectJournal(){
  let db=await openJournal()
  try{
    if(await inspectJournal(db))return db
    // Only incomplete schemas need a version change. Never delete a database, store or index.
    const next=db.version+1
    db.close()
    db=await openJournal(next)
    if(await inspectJournal(db))return db
    throw new StorageIssue(diskError)
  }catch(error){
    db.close()
    throw error instanceof StorageIssue?error:new StorageIssue(diskError)
  }
}

export async function deviceStore(){
  let db=await connectJournal()
  // Resolve after the commit, including uniqueness checks across simultaneous tabs.
  async function run(mode,task){
    let tx
    try{
      tx=db.transaction(['entries'],mode)
    }catch{
      // A mobile browser may have suspended this connection. No request has been submitted yet.
      db.close()
      db=await connectJournal()
      try{tx=db.transaction(['entries'],mode)}catch{throw new StorageIssue(diskError)}
    }
    return new Promise((resolve,reject)=>{
      let message, result
      tx.oncomplete=()=>resolve(result)
      tx.onabort=()=>{
        if(message)return reject(Error(message))
        if(tx.error?.name==='ConstraintError')return reject(Error(conflict))
        reject(new StorageIssue(diskError))
      }
      try{
        task(tx.objectStore('entries'),data=>{result=data},reason=>{message=reason;tx.abort()})
      }catch{
        tx.abort()
        reject(new StorageIssue(diskError))
      }
    })
  }
  function get(day){
    return run('readonly',(db,done)=>{
      const req=day?db.index('day').getAll(day):db.getAll()
      req.onsuccess=()=>done(req.result)
    })
  }
  return {
    get,
    close:()=>db.close(),
    add(item){
      systemFee(item)
      const created=new Date().toISOString()
      return run('readwrite',db=>db.add({...item,created,day:dayAt(created),voided:null}))
    },
    void(ref){
      return run('readwrite',(db,done,abort)=>{
        const read=db.get(ref)
        read.onsuccess=()=>{
          if(!read.result||read.result.voided)return abort('รายการนี้ถูกยกเลิกแล้ว')
          db.put({...read.result,voided:new Date().toISOString()})
        }
      })
    },
    restore(rows){
      const clean=validateFile(rows)
      return run('readwrite',(db,done,abort)=>{
        const req=db.getAll()
        req.onsuccess=()=>{
          const current=new Map(req.result.map(item=>[item.ref,item]))
          let added=0
          for(const row of clean){
            const existing=current.get(row.ref)
            if(existing){
              if(existing.tracking!==row.tracking || Object.keys(row).some(k=>(k==='system_bp'?(existing[k]??0):existing[k])!==row[k]))
                return abort('รหัส '+row.ref+' มีข้อมูลต่างกัน ยกเลิกการนำเข้าทั้งไฟล์')
            }else{
              db.add(row)
              added++
            }
          }
          done(added)
        }
      })
    }
  }
}

function validateFile(rows){
  if(!Array.isArray(rows)||rows.length>50000)throw Error('ไฟล์ต้องมีไม่เกิน 50,000 รายการ')
  const refs=new Set()
  const validTime=value=>typeof value==='string' && /^\d{4}-/.test(value) && new Date(value).toISOString()===value
  return rows.map(({ref,kind,amount,fee,cost,discount,created,voided,system_bp=0,tracking})=>{
    if(refs.has(ref)||!validTime(created)||(voided!==null&&(!validTime(voided)||voided<created)))
      throw Error('ข้อมูลสำรองไม่ถูกต้อง')
    refs.add(ref)
    const row={ref,kind,amount,fee,cost,discount,created,voided,system_bp,day:dayAt(created)}
    if(tracking!==undefined)row.tracking=tracking
    systemFee(row)
    return row
  })
}
const bytes=text=>new TextEncoder().encode(text)
async function key(password,salt){
  if(password.length<10)throw Error('ใช้รหัสผ่านอย่างน้อย 10 ตัวอักษร')
  const material=await crypto.subtle.importKey('raw',bytes(password),'PBKDF2',false,['deriveKey'])
  return crypto.subtle.deriveKey({name:'PBKDF2',salt,iterations:600000,hash:'SHA-256'},material,
    {name:'AES-GCM',length:256},false,['encrypt','decrypt'])
}
const headers=['EXPR1','EXPR2','EXPR3'].map(bytes)
export async function backup(rows,password){
  const salt=crypto.getRandomValues(new Uint8Array(16)), iv=crypto.getRandomValues(new Uint8Array(12))
  const plain=bytes(JSON.stringify(validateFile(rows)))
  const cipher=await crypto.subtle.encrypt({name:'AES-GCM',iv},await key(password,salt),plain)
  // Older clients must not silently drop tracking or fee snapshots.
  const header=headers[rows.some(row=>row.tracking)?2:rows.some(row=>row.system_bp)?1:0]
  return new Blob([header,salt,iv,cipher],{type:'application/octet-stream'})
}
export async function readBackup(file,password){
  if(!file||file.size>16*1024*1024||file.size<50)throw Error('เลือกไฟล์สำรอง .express ขนาดไม่เกิน 16 MB')
  try{
    const data=new Uint8Array(await file.arrayBuffer())
    if(!headers.some(header=>header.every((b,i)=>b===data[i])))throw Error()
    const plain=await crypto.subtle.decrypt({name:'AES-GCM',iv:data.slice(21,33)},
      await key(password,data.slice(5,21)),data.slice(33))
    return validateFile(JSON.parse(new TextDecoder().decode(plain)))
  }catch{throw Error('รหัสผ่านไม่ตรงหรือไฟล์เสียหาย ไม่มีการนำเข้าข้อมูล')}
}

export async function branchStore(token){
  const errors={duplicate:conflict,
    rate_changed:'อัตราค่าระบบเปลี่ยน โปรดโหลดใหม่และตรวจยอดก่อนบันทึก',
    already_active:'สาขานี้มีแพ็กเกจแล้ว',inactive_referrer:'ผู้แนะนำต้องเป็นสาขาที่เปิดแพ็กเกจแล้ว',
    unchanged:'อัตราเท่าเดิม',not_active:'ยังไม่มีแพ็กเกจ',over_balance:'ยอดไม่ถูกต้องหรือเกินยอดคงค้าง กรุณาโหลดใหม่',
    journal_disabled:'ยังไม่ได้เปิดสมุดรายวันบนเซิร์ฟเวอร์',forbidden:'ไม่มีสิทธิ์หรือเซสชันหมดอายุ โปรดเข้าสู่ระบบอีกครั้ง',invalid_input:'ข้อมูลไม่ครบหรือไม่ถูกต้อง'}
  async function send(action,body={}){
    let reply
    try{
      const response=await fetch('../server/parcel.php',{method:'POST',cache:'no-store',
        headers:{'Content-Type':'application/json','X-Parcel-Token':token},
        body:JSON.stringify({action:'journal_'+action,...body})})
      reply=await response.json()
    }catch{}
    if(!reply?.ok)throw Error(errors[reply?.error]||'ติดต่อสมุดสาขาไม่ได้ ตรวจประวัติก่อนบันทึกซ้ำ')
    return reply.data
  }
  const {branches,partners}=await send('branches')
  if(!branches.length)throw Error('ไม่พบสาขาที่มีสิทธิ์')
  return {
    branches,
    partner:partners?branch_id=>send('partner',{branch_id}):null,
    event:(event,branch_id)=>send('event',{event,branch_id}),
    async get(day,branch_id){
      const rows=[]
      let after
      for(;;){
        const {items,more}=await send('day',{day,branch_id,after})
        rows.push(...items)
        if(!more)return rows
        after=items.at(-1).ref
      }
    },
    add:({system_bp:accepted_bp=0,...item},branch_id)=>send('add',{item,branch_id,accepted_bp}),
    void:(ref,branch_id)=>send('void',{ref,branch_id})
  }
}
