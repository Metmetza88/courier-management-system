'use strict';
const $ = id => document.getElementById(id);
const {live, locations, samples, snapshots} = JSON.parse($('settings').textContent);
const providers = {
  JNTP: ['J&T Express', 'รับพัสดุ', 'J&amp;T<small>EXPRESS</small>'],
  FLE: ['Flash Express', 'ส่งด่วน', 'FLASH<small>EXPRESS</small>'],
  EMST: ['ไปรษณีย์ไทย', 'EMS', '<svg viewBox="0 0 50 32" aria-hidden="true"><path d="M2 13 47 2 29 29l-5-10 15-11-19 9zM5 19l14 1 4 8z"/></svg>']
};
const number = new Intl.NumberFormat('th-TH', {minimumFractionDigits:2, maximumFractionDigits:2});
const icon = id => '<svg aria-hidden="true"><use href="#' + id + '"/></svg>';
const prompt = 'กรอกข้อมูลพัสดุแล้วกดเปรียบเทียบราคา';
let revision = 0;
let report = '';
let pending;
const offlineHint = 'แสดงได้เฉพาะตัวอย่างที่บันทึกไว้ เลือกชุดด้านล่าง หรือเปิดผ่าน Python ที่เชื่อมกับ SHIPPOP Sandbox เพื่อเช็กราคาอื่น';
$('how').textContent = live ? 'เชื่อมต่อ SHIPPOP Sandbox ผ่าน Python กดเปรียบเทียบราคาเพื่อขอราคาใหม่' : offlineHint;
$('helpBtn').onclick = () => $('helpDialog').showModal();
$('closeHelp').onclick = () => $('helpDialog').close();
function areas(code, select, choice = 0) {
  const input = $(code), dropdown = $(select);
  const list = locations[input.value] || [];
  dropdown.replaceChildren();
  dropdown.disabled = !list.length;
  input.setCustomValidity(list.length ? '' : 'กรุณาระบุรหัสไปรษณีย์ที่มีในระบบ');
  if (!list.length) dropdown.add(new Option(input.value.length === 5 ? 'ไม่พบรหัสนี้' : 'กรอกให้ครบ 5 หลัก', ''));
  list.forEach((row, i) => dropdown.add(new Option(row.join(' · ').replace('กรุงเทพมหานคร','กรุงเทพฯ'), i)));
  dropdown.value = String(choice);
  if (!list.length) dropdown.selectedIndex = 0;
  dropdown.title = dropdown.selectedOptions[0]?.text || '';
}
function fields() {
  return {
    origin: $('origin').value, destination: $('destination').value,
    start: Number($('start').value), end: Number($('end').value),
    grams: Math.round($('weight').valueAsNumber * 1000),
    width: $('width').valueAsNumber, length: $('length').valueAsNumber,
    height: $('height').valueAsNumber
  };
}
const matches = (a, b) => Object.keys(a).every(k => a[k] === b[k]);
function selectPreset(data) {
  [...$('options').children].forEach((b,i) => b.setAttribute('aria-pressed', matches(samples[i], data)));
}
function fill(data) {
  $('origin').value = data.origin;
  $('destination').value = data.destination;
  areas('origin','start',data.start);
  areas('destination','end',data.end);
  $('weight').value = data.grams / 1000;
  for (const id of ['width','length','height']) $(id).value = data[id];
  selectPreset(data);
}
function message(info, note = '') {
  $('copy').hidden = true;
  $('summary').textContent = '';
  $('note').textContent = note || 'ใช้เพื่อทดสอบราคาเท่านั้น ไม่มีการสร้างรายการจัดส่ง';
  const box = document.createElement('p');
  box.className = 'message';
  box.textContent = info;
  $('rates').replaceChildren(box);
  $('source').textContent = live ? 'Sandbox' : 'โหมดออฟไลน์';
}
function resetResult() {
  ++revision;
  pending?.abort();
  $('calculate').disabled = false;
  $('calculate').querySelector('span').textContent = 'เปรียบเทียบราคา';
  $('copy').querySelector('span').textContent = 'คัดลอกผลเปรียบเทียบ';
  selectPreset(fields());
  message(prompt, live ? '' : offlineHint);
}
$('calculator').addEventListener('input', event => {
  const id = event.target.id;
  if (id === 'origin') areas('origin','start');
  if (id === 'destination') areas('destination','end');
  if (id === 'start' || id === 'end') event.target.title = event.target.selectedOptions[0].text;
  resetResult();
});
$('exchange').onclick = () => {
  const a = $('origin').value, b = $('destination').value;
  const i = $('start').value, j = $('end').value;
  $('origin').value = b;
  $('destination').value = a;
  areas('origin','start',j);
  areas('destination','end',i);
  resetResult();
};
function show(data, rates, saved) {
  const codes = Object.keys(providers);
  if (!codes.every(code => rates[code] === null || /^\d{1,8}(\.\d{1,2})?$/.test(rates[code]))) throw Error();
  const amount = code => rates[code] === null ? Infinity : Number(rates[code]);
  codes.sort((a,b) => amount(a) - amount(b));
  const route = data.origin+' → '+data.destination;
  const size = [data.width, data.length, data.height].join(' × ')+' ซม.';
  const weight = data.grams/1000+' กก.';
  $('summary').innerHTML = data.origin + icon('arrow') + data.destination + '<i></i>' + weight + '<i></i>' + size;
  $('source').textContent = saved ? 'ผล Sandbox ที่บันทึกไว้' : 'ผลจาก Sandbox';
  $('rates').replaceChildren();
  const lines = ['Smart Parcel · ' + $('source').textContent, route + ' · ' + weight + ' · ' + size];
  for (const code of codes) {
    const [name, service, logo] = providers[code];
    const valid = Number.isFinite(amount(code));
    const best = valid && amount(code) === amount(codes[0]);
    const row = document.createElement('div');
    row.className = 'rate' + (best ? ' best' : '');
    const cost = valid ? number.format(amount(code)) : 'ไม่มีราคา';
    const detail = service + (best ? ' · ราคาต่ำสุด' : '');
    row.innerHTML = '<div class="logo '+code+'" aria-hidden="true">'+logo+'</div><div class="service"><strong>'+name+'</strong><span>'+detail+'</span></div>' +
      (valid ? '<span class="price">'+cost+'<small>บาท</small></span>' : '<span class="none">ไม่มีราคา</span>');
    $('rates').append(row);
    lines.push(name+' '+service+'  '+cost+(valid?' บาท':''));
  }
  const date = saved ? new Date(snapshots.date+'T12:00:00+07:00').toLocaleDateString('th-TH', {day:'numeric',month:'short',year:'numeric',timeZone:'Asia/Bangkok'}) : '';
  $('note').textContent = (saved ? 'ราคา Sandbox ณ '+date : 'ราคาจาก SHIPPOP Sandbox') + ' · ทดสอบเท่านั้น ไม่มีการจองพัสดุ';
  report = [...lines, $('note').textContent].join('\n');
  $('copy').hidden = false;
}
function scrollResults() {
  if (window.matchMedia('(max-width:830px)').matches) $('result').scrollIntoView({block:'start'});
}
async function compare(scroll = true) {
  resetResult();
  const data = fields(), request = revision;
  if (!live) {
    const found = snapshots?.rows.find(row => matches(data,row.fields));
    if (found) show(data, found.rates, true);
    else message('ยังไม่มีราคาที่บันทึกไว้สำหรับพัสดุนี้', snapshots ? offlineHint : 'กรุณาเปิดผ่าน Python ที่ตั้งค่า Sandbox แล้ว หรือใช้ไฟล์ทดลองพร้อมตัวอย่าง');
    if (scroll) scrollResults();
    return;
  }
  $('calculate').disabled = true;
  $('calculate').querySelector('span').textContent = 'กำลังเช็กราคา…';
  message('กำลังขอราคาจาก SHIPPOP Sandbox…');
  const controller = new AbortController();
  pending = controller;
  const timer = setTimeout(() => controller.abort(), 25000);
  try {
    const response = await fetch('/api/pricelist', {
      method:'POST', headers:{'Content-Type':'application/json'},
      body:JSON.stringify(data), signal:controller.signal
    });
    if (!response.ok) throw Error();
    const rates = await response.json();
    if (request === revision) show(data,rates,false);
  } catch {
    if (request === revision) message('เช็กราคาไม่ได้ในขณะนี้ กรุณาตรวจสอบการเชื่อมต่อ Sandbox แล้วลองอีกครั้ง');
  } finally {
    clearTimeout(timer);
    if (request === revision) {
      $('calculate').disabled = false;
      $('calculate').querySelector('span').textContent = 'เปรียบเทียบราคา';
      if (scroll) scrollResults();
    }
  }
}
$('calculator').onsubmit = event => { event.preventDefault(); compare(); };
$('reset').onclick = () => {
  fill(samples[0]);
  if (live) resetResult(); else compare(false);
};
$('copy').onclick = async () => {
  let copied = false;
  try { await navigator.clipboard.writeText(report); copied = true; }
  catch {
    const box = document.createElement('textarea');
    box.value = report;
    document.body.append(box);
    box.select();
    copied = document.execCommand('copy');
    box.remove();
  }
  $('copy').querySelector('span').textContent = copied ? 'คัดลอกแล้ว' : 'คัดลอกไม่ได้';
};
samples.forEach((data,i) => {
  const b = document.createElement('button');
  b.type = 'button';
  const city = locations[data.destination][data.end][2].replace('กรุงเทพมหานคร','กรุงเทพฯ');
  b.innerHTML = icon('cube')+'<span>'+city+' · '+data.grams/1000+' กก.<small>'+[data.width,data.length,data.height].join(' × ')+' ซม.</small></span>';
  b.onclick = () => { fill(data); compare(); };
  $('options').append(b);
});
$('reset').click();
