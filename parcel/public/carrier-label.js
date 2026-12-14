// The shop selects an existing carrier document. No rendering, upload, storage or re-encoding.
export async function labelFile(file){
  if(!file||file.size>10*1024*1024||!file.name.toLowerCase().endsWith('.pdf'))
    throw Error('เลือกไฟล์ PDF จากขนส่ง ขนาดไม่เกิน 10 MB')
  const bytes=await file.arrayBuffer()
  // Basic screening only. Neither a PDF parser nor a way to authenticate a booking.
  const text=new TextDecoder('latin1').decode(bytes)
  if(!/^%PDF-\d\.\d[\r\n]/.test(text)||!/%%EOF\s*$/.test(text.slice(-1024))||
      /\/(?:JavaScript|JS|Launch|EmbeddedFile|SubmitForm|ImportData)\b|<script\b/i.test(text))
    throw Error('เปิดไม่ได้ กรุณาดาวน์โหลดใบปะหน้า PDF ต้นฉบับจากขนส่งอีกครั้ง')
  if(/sandbox|test[ _-]*only|do not ship|\bDEMO\b/i.test(text)||/(sandbox|demo|sample|(?:^|[^a-z])test)/i.test(file.name))
    throw Error('พบคำเตือนทดสอบ ห้ามใช้ส่งของ กรุณาเลือกใบจริงจากขนส่ง')
  return new File([bytes],'carrier-label.pdf',{type:'application/pdf'})
}

export function carrierLabel(panel){
  panel.innerHTML=`
    <h2><span class="stepNumber">1</span>พิมพ์ใบติดกล่อง</h2>
    <p>จองในระบบขนส่งของร้านก่อน แล้วเลือกใบปะหน้า PDF ที่ได้จากการจองนั้น</p>
    <input type="file" id="labelFile" accept=".pdf,application/pdf" hidden>
    <button type="button" id="pickLabel" class="primary">
      <svg aria-hidden="true" viewBox="0 0 24 24"><path d="M6 9V3h12v6M6 17H3V9h18v8h-3M6 14h12v7H6zM16 11.5h2"/></svg>
      เลือกใบปะหน้า PDF จากเครื่อง
    </button>
    <div id="labelActions" hidden>
      <b id="labelName"></b>
      <p>ตรวจเลขพัสดุ ชื่อผู้รับ และบาร์โค้ดในไฟล์ก่อนพิมพ์ เว็บไม่ได้ตรวจสอบกับขนส่ง</p>
      <button class="primary" id="shareLabel" type="button">เปิดเมนูแชร์ / พิมพ์ PDF</button>
      <a class="secondary" id="openLabel" target="_blank" rel="noopener noreferrer">เปิด PDF ต้นฉบับเพื่อพิมพ์</a>
      <p>iPhone แตะปุ่มแชร์ → พิมพ์ ถ้าเครื่องดาวน์โหลดแทน ให้เปิดในแอปไฟล์ เลือกขนาดตามต้นฉบับ ตรวจว่าบาร์โค้ดไม่ถูกตัด</p>
      <div class="labelTools"><a id="saveLabel" download="carrier-label.pdf">บันทึกสำเนา PDF</a>
      <button type="button" class="quiet" id="clearLabel">เอาไฟล์ออก</button></div>
    </div>
    <p role="alert" class="loss" id="labelError"></p>
    <small>เว็บไม่เก็บไฟล์ · ห้ามใช้ใบ DEMO หรือ Sandbox</small>
    <details><summary>ยังไม่มีใบปะหน้า ต้องทำอย่างไร?</summary>
    <p>หน้านี้ยังจองขนส่งไม่ได้ ให้จองและยืนยันผ่านระบบขนส่งที่ร้านมีสิทธิ์ใช้งาน เลือกพิมพ์ใบปะหน้าแล้วบันทึก PDF ในแอปไฟล์ จากนั้นกลับมาเลือกไฟล์ด้านบน</p>
    <p>ถ้าร้านมีแค่บัญชี Sandbox ให้ขอเปิดบัญชีใช้งานจริงกับผู้ให้บริการก่อน อย่าใช้ใบตรวจยอดติดกล่อง</p>
    <p id="activationText" class="note">สวัสดีครับ ร้าน Chaylueklab Express ต้องการเปิดใช้งาน SHIPPOP API แบบ Production สำหรับเช็กราคา จอง ยืนยัน ออกใบปะหน้า 4×6 นิ้ว ติดตามพัสดุ เรียกรถและ COD รบกวนแจ้งเอกสาร ขั้นตอนทดสอบ ค่าบริการ และสิทธิ์ของ J&amp;T, Flash, ไปรษณีย์ไทย และ SPX ด้วยครับ</p>
    <button type="button" class="quiet" id="copyRequest">คัดลอกข้อความไปขอสิทธิ์ SHIPPOP</button>
    <p role="status" id="copyStatus"></p></details>`
  const get=id=>panel.querySelector('#'+id)
  const input=get('labelFile'), actions=get('labelActions'), error=get('labelError')
  let selected,url,revision=0
  get('copyRequest').onclick=async()=>{
    try{
      await navigator.clipboard.writeText(get('activationText').textContent)
      get('copyStatus').textContent='คัดลอกแล้ว กรุณาเพิ่ม Market ID ของร้านก่อนส่งให้ SHIPPOP ผ่านช่องทางทางการ'
    }catch{get('copyStatus').textContent='แตะข้อความค้างไว้เพื่อคัดลอก แล้วเพิ่ม Market ID ของร้านก่อนส่ง'}
  }
  function clear(){
    revision++
    if(url)URL.revokeObjectURL(url)
    selected=url=null
    input.value=''
    get('openLabel').removeAttribute('href')
    get('saveLabel').removeAttribute('href')
    get('labelName').textContent=error.textContent=''
    actions.hidden=true
    get('pickLabel').hidden=false
  }
  get('pickLabel').onclick=()=>input.click()
  get('clearLabel').onclick=clear
  input.onchange=async()=>{
    const file=input.files[0]
    clear()
    if(!file)return
    const current=revision
    try{
      const result=await labelFile(file)
      if(current!==revision)return
      selected=result
      url=URL.createObjectURL(selected)
      get('openLabel').href=get('saveLabel').href=url
      get('labelName').textContent=file.name
      get('shareLabel').hidden=!(navigator.share&&navigator.canShare?.({files:[selected]}))
      actions.hidden=false
      get('pickLabel').hidden=true
    }catch(e){
      if(current===revision)error.textContent=e instanceof DOMException?'อ่านไฟล์ไม่ได้ กรุณาเลือกใหม่':e.message
    }
  }
  get('shareLabel').onclick=async()=>{
    if(!selected)return
    const current=revision
    try{await navigator.share({files:[selected]})}catch(e){
      if(current===revision&&e.name!=='AbortError')error.textContent='กรุณากดเปิด PDF ต้นฉบับ แล้วเลือกพิมพ์จากเมนูของเครื่อง'
    }
  }
  addEventListener('pagehide',clear)
  return clear
}
