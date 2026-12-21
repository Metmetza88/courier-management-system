import {test} from 'node:test'
import assert from 'node:assert/strict'
import {amounts,dayAt,rollup,csv,backup,readBackup} from '../public/journal-store.js'

const item={ref:'W-20',kind:'water',amount:12625,fee:1150,cost:200,discount:125,created:'2026-12-13T17:00:00.000Z',voided:null}

test('daily cut-off is midnight Bangkok time',()=>{
  assert.equal(dayAt('2026-12-13T16:59:59.999Z'),'2026-12-13')
  assert.equal(dayAt(item.created),'2026-12-14')
})
test('only net service fees count as revenue for bills',()=>{
  assert.deepEqual(amounts(item),{principal:12625,revenue:1025,profit:825,total:13650})
  assert.throws(()=>amounts({...item,discount:1151}))
  assert.equal(amounts({...item,kind:'FLE',discount:1151}).profit,12424)
})
test('voided entries remain in journal but never inflate totals',()=>{
  const voided={...item,voided:item.created}
  assert.deepEqual(rollup([voided]),{count:0,total:0,cost:0,profit:0,principal:0,revenue:0})
  assert.match(csv([voided]),/W-20,ค่าน้ำ,0.00,0.00,0.00,0.00,0.00,0.00,0.00,0.00,ยกเลิก/)
})
test('reject formula input, malformed cents and unknown categories',()=>{
  for(const changed of [{ref:'=SUM(A1)'},{kind:'__proto__'},{amount:0},{cost:1.5},{fee:-1},{discount:1e9}])
    assert.throws(()=>csv([{...item,...changed}]))
})
test('modified encrypted backup fails authentication',async()=>{
  const password='example-test-passphrase'
  const file=await backup([item],password)
  const damaged=new Uint8Array(await file.arrayBuffer())
  damaged[damaged.length-1]^=1
  await assert.rejects(readBackup(new Blob([damaged]),password),/ไม่มีการนำเข้า/)
})

import {share,systemFee,sumFees} from '../public/journal-store.js'
test('per-item fee on positive parcel margin only, including rounding',()=>{
  const order={...item,kind:'FLE',amount:6500,fee:0,discount:0,cost:4500,system_bp:1500}
  assert.equal(systemFee(order),300)
  assert.equal(systemFee({...order,cost:7500}),0)
  assert.equal(share(5,1000),1)
  assert.equal(share(490000,1000),49000)
  assert.throws(()=>systemFee({...item,system_bp:1500}))
  assert.throws(()=>systemFee({...order,system_bp:10001}))
  assert.equal(sumFees([order,{...order,voided:order.created},item]),300)
  assert.match(csv([order]),/15.00,3.00,17.00/)
})
test('fee snapshots round trip through a protected backup',async()=>{
  const order={...item,kind:'EMST',system_bp:1500}
  const password='example-test-passphrase'
  const file=await backup([order],password)
  const [restored]=await readBackup(file,password)
  assert.equal(restored.system_bp,1500)
  assert.equal(systemFee(restored),systemFee(order))
})

import {waybill} from '../public/journal-store.js'
test('manual carrier references use one normalized key and reject test markers',()=>{
  const code='AB123456789CD'
  assert.deepEqual(waybill('EMST',' ab 123456789 cd '),{tracking:code,ref:'EMST-'+code})
  for(const invalid of ['DEMO1234567','SANDBOX000','TEST00001','123','A123,7890','A123456=','ABCDEFGHI',undefined])
    assert.throws(()=>waybill('FLE',invalid))
  assert.throws(()=>waybill('water',code))
  const saved={...item,kind:'FLE',...waybill('FLE',code)}
  assert.throws(()=>amounts({...saved,kind:'EMST'}))
  assert.throws(()=>amounts({...saved,ref:'SHOP-123'}))
  assert.throws(()=>amounts({...saved,tracking:code.toLowerCase()}))
})

test('manual tracking survives encrypted backup without including label or tender',async()=>{
  const order={...item,kind:'FLE',...waybill('FLE','AB123456789CD'),system_bp:2500}
  const password='example-test-passphrase'
  const file=await backup([{...order,pdf:'private-document',tender:4500}],password)
  assert.equal(await file.slice(0,5).text(),'EXPR3')
  const [restored]=await readBackup(file,password)
  assert.deepEqual(restored,{...order,day:dayAt(item.created)})
})
