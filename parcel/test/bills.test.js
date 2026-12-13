import {test} from 'node:test'
import assert from 'node:assert/strict'
import {services,reviewBill,recordBill,billSummary} from '../public/bills.js'

const initial = () => ({balance:500000, bills:[], ledger:[]})
const draft = {service:'water',sample:'A',amount:'126.25',fee:'11.50',cost:'2'}

test('preview and cancellation leave credit and history unchanged', () => {
  const state = initial()
  assert.equal(reviewBill(state,draft).total,13775)
  assert.deepEqual(state, initial())
})
test('record once, reject repeats and separate fees from the bill value', () => {
  const state = initial()
  recordBill(state,draft)
  assert.throws(()=>recordBill(state,{...draft,amount:'5'}),/บันทึกบิลนี้แล้ว/)
  assert.equal(state.balance,487175)
  assert.equal(state.ledger.length,1)
  assert.equal(state.ledger[0].amount,-12825)
  assert.deepEqual(billSummary(state.bills),{principal:12625,fee:1150,cost:200,profit:950,total:13775})
})
test('all six independent categories support a cost above the fee', () => {
  const state = initial()
  for (const {id} of services) {
    recordBill(state,{...draft,service:id,fee:'0'})
  }
  assert.equal(state.bills.length,6)
  assert.equal(billSummary(state.bills).profit,-1200)
})
test('reject non-demo references, invalid amounts, rounding and insufficient credit', () => {
  const state = initial()
  for (const change of [{sample:'123456789'}, {service:'unknown'}, {cost:'-2'}, {amount:'0'},
      {amount:'1.001'}, {amount:'5000'}, {fee:'1e5'}]) {
    assert.throws(()=>recordBill(state,{...draft,...change}))
  }
  assert.deepEqual(state, initial())
})
test('revalidate available credit after preview', () => {
  const state = initial()
  reviewBill(state,draft)
  state.balance=12625
  assert.throws(()=>recordBill(state,draft), /เครดิตทดลองไม่พอ/)
  assert.equal(state.ledger.length,0)
  assert.equal(state.balance,12625)
})
