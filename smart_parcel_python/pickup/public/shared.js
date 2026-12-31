export const $ = (id) => document.getElementById(id);
export const thb = (n) => (n / 100).toFixed(2) + " บาท";
export function el(tag, text = "", parent) {
  const item = document.createElement(tag);
  item.textContent = text;
  parent?.append(item);
  return item;
}
export function button(parent, label, fn) {
  const btn = el("button", label, parent);
  btn.type = "button";
  btn.onclick = async () => {
    btn.disabled = true;
    try {
      await fn(btn);
    } finally {
      btn.disabled = false;
    }
  };
  return btn;
}
export function error(e) {
  $("error").textContent = e.message || "ติดต่อระบบไม่ได้";
}
window.addEventListener("unhandledrejection", (e) => error(e.reason));
export let token = "";
export function auth(value) {
  token = value;
}
export async function api(path, data, blob = false) {
  $("error").textContent = "";
  const res = await fetch("/api/" + path, {
    headers: token ? { Authorization: "Bearer " + token } : {},
    method: data ? "POST" : "GET",
    body: data instanceof Blob ? data : data ? JSON.stringify(data) : null,
  });
  if (blob && res.ok) return res.blob();
  const out = await res.json();
  if (!res.ok) throw Error(out.error || "ไม่พบข้อมูล");
  return out;
}
export function input(parent, title, key, type = "text", options = {}) {
  const label = el("label", title, parent);
  const i = el(type === "select" ? "select" : "input", "", label);
  if (type !== "select") i.type = type;
  Object.assign(i, { name: key, required: true }, options);
  return i;
}
export function choices(i, items) {
  i.replaceChildren(new Option("เลือก", ""));
  for (const value of items) i.add(new Option(value, value));
}
export const states = {
  new: "รอร้านรับออเดอร์",
  accepted: "รับออเดอร์",
  going: "ไปรับ",
  collected: "รับแล้ว",
  sent: "ส่งเข้าขนส่ง",
  cancelled: "ยกเลิกแล้ว",
};
export const payments = {
  pending: "รอชำระ",
  cash_on_pickup: "ชำระเงินสดกับพนักงานตอนรับพัสดุ",
  slip_uploaded: "รอตรวจสลิป",
  paid: "ชำระเงินแล้ว",
  failed: "กรุณาส่งสลิปใหม่",
};
export function summary(parent, p) {
  parent.replaceChildren();
  if (p.outside) el("strong", "อยู่นอกเขตรับฟรี", parent).className = "danger";
  el("p", p.store + " • ระยะเส้นตรง " + p.distance + " กม.", parent);
  for (const [title, value] of [
    ["ค่าส่ง", p.shipping],
    ["ค่ารับ", p.pickup],
    ["ส่วนลด", p.discount],
    ["ยอดสุทธิ", p.total],
  ]) {
    const row = el("div", title, parent);
    row.className = "row";
    el("b", thb(value), row);
  }
}
