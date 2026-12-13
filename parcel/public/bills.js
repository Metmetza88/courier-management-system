// Demonstration only. No accounts, payment credentials, external providers or real transfers.
import {satang} from './model.js'

export const services = [
  {id:'power', name:'ค่าไฟ', amount:86550},
  {id:'water', name:'ค่าน้ำ', amount:12625},
  {id:'phone', name:'โทรศัพท์', amount:39900},
  {id:'wifi', name:'อินเทอร์เน็ต', amount:59900},
  {id:'airtime', name:'เติมมือถือ', amount:10000},
  {id:'tv', name:'ทีวีรายเดือน', amount:29900}
]
export const samples = ['A','B','C']
export const defaultFees = {fee:1000, cost:200}

export function reviewBill(state, {service, sample, amount, fee, cost}) {
  const type = services.find(s => s.id === service)
  if (!type || !samples.includes(sample)) throw Error('เลือกบิลตัวอย่าง')
  const ref = 'DEMO-' + service.toUpperCase() + '-' + sample
  if (state.bills.some(b => b.ref === ref)) throw Error('บันทึกบิลนี้แล้ว กรุณาเลือกบิลตัวอย่างอื่น')
  const principal = satang(amount), income = satang(fee), expense = satang(cost)
  if (principal <= 0) throw Error('ยอดบิลต้องมากกว่า 0 บาท')
  const debit = principal + expense
  if (debit > state.balance) throw Error('เครดิตทดลองไม่พอ เพิ่มเครดิตที่เมนูกระเป๋า')
  return {ref, name:type.name, principal, fee:income, cost:expense,
    total:principal+income, profit:income-expense, debit}
}

export function recordBill(state, draft) {
  // Check credit and duplicate references again at confirmation.
  const item = reviewBill(state, draft)
  state.bills.unshift(item)
  state.balance -= item.debit
  state.ledger.unshift({label:item.name+' · '+item.ref, amount:-item.debit})
  return item
}

export function billSummary(bills) {
  const result = {principal:0, fee:0, cost:0, profit:0, total:0}
  for (const item of bills) {
    for (const key of Object.keys(result)) result[key] += item[key]
  }
  return result
}
