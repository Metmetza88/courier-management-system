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
