import {
  $,
  el,
  button,
  api,
  auth,
  input,
  states,
  payments,
  summary,
  thb,
} from "./shared.js";
const cfg = await api("config");
$("mode").textContent =
  cfg.mode === "live" ? "ระบบร้าน" : "ทดสอบ • ห้ามรับเงินจริง";
for (const [k, v] of Object.entries(states)) $("status").add(new Option(v, k));
const active = ["new", "accepted", "going", "collected", "sent"];
const address = (p) =>
  [p.destination, p.sub, p.district, p.province, p.zip].join(" ");
function print(o, size) {
  const receipt = size === "receipt",
    p = o.detail,
    box = $("paper");
  box.replaceChildren();
  const style = el(
    "style",
    "@page{size:" + (size === "A6" ? "A6" : "100mm 150mm") + ";margin:0}",
    box,
  );
  el(
    "b",
    (cfg.mode === "live" ? "" : "TEST • ") +
      (receipt ? "ใบเสร็จรับเงิน" : "ใบรับงานภายใน • ไม่ใช่ใบขนส่ง"),
    box,
  );
  el("p", "chaylueklab EXPRESS • " + o.store + " • " + o.ref, box);
  if (receipt) {
    el(
      "p",
      o.paid_at + " • " + o.carrier + " × " + p.count + " • " + o.method,
      box,
    );
    summary(el("div", "", box), o.price);
  } else {
    el("b", o.carrier + " × " + p.count + " • COD " + p.cod + " บาท/ชิ้น", box);
    el("p", "จาก " + p.sender + " " + p.phone + " " + p.address, box);
    el("b", "ถึง " + p.receiver + " " + p.mobile, box);
    el("p", address(p), box);
    const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
    box.append(svg);
    JsBarcode(svg, o.tracking || o.ref, { format: "CODE128", height: 55 });
  }
  window.print();
}
window.onafterprint = () => $("paper").replaceChildren();
async function list(day, status = "") {
  return api(
    "staff/list?day=" +
      encodeURIComponent(day) +
      "&status=" +
      encodeURIComponent(status),
  );
}
async function report(month) {
  const date = $("day").value.slice(0, month ? 7 : 10);
  const { orders } = await list(date);
  const rows = [
    [
      "ขนส่ง",
      "รายการ",
      "ชิ้น",
      "รับชำระ (บาท)",
      "รับฟรี (งาน)",
      "คอมมิชชั่น (บาท)",
    ],
  ];
  const box = $("reports");
  box.replaceChildren();
  for (const carrier of ["J&T", "Flash", "EMS", "รวม"]) {
    const data = orders.filter(
      (o) =>
        o.status !== "cancelled" &&
        (carrier === "รวม" || o.carrier === carrier),
    );
    const sum = (fn) => data.reduce((a, o) => a + fn(o), 0);
    rows.push([
      carrier,
      data.length,
      sum((o) => o.detail.count),
      (sum((o) => (o.state === "paid" ? o.total : 0)) / 100).toFixed(2),
      sum((o) => Number(o.price.free)),
      (sum((o) => (o.state === "paid" ? o.commission : 0)) / 100).toFixed(2),
    ]);
  }
  el("b", date, box);
  for (const row of rows) el("p", row.join(" / "), box);
  const a = el("a", "ดาวน์โหลด CSV", box);
  a.download = "express-" + date + ".csv";
  a.href =
    "data:text/csv;charset=utf-8," +
    encodeURIComponent("\ufeff" + rows.map((r) => r.join(",")).join("\r\n"));
}
function config(data) {
  const box = $("config");
  box.replaceChildren();
  function group(title, action, fields, initial = {}, extra = {}) {
    const panel = el("details", "", box);
    el("summary", title, panel);
    const form = el("form", "", panel);
    for (const [k, label] of Object.entries(fields)) {
      const i = input(form, label, k, "text", {
        required: !["holidays", "notify"].includes(k),
      });
      i.value = initial[k] ?? "";
    }
    el("button", "บันทึก", form);
    form.onsubmit = async (e) => {
      e.preventDefault();
      await api("staff/config", {
        ...Object.fromEntries(new FormData(form)),
        action,
        ...extra,
      });
      await reload();
    };
  }
  group(
    "รอบรับ",
    "settings",
    {
      radius: "รัศมีฟรี (กม.)",
      minimum: "จำนวนขั้นต่ำ",
      per_km: "ค่ารับสตางค์/กม. เต็มระยะ ปัดขึ้น",
      capacity: "จำนวนคิว/รอบ",
      opens: "เปิด HH:MM",
      closes: "ปิด HH:MM",
      holidays: "วันหยุด YYYY-MM-DD คั่นด้วย ,",
    },
    data.settings,
  );
  for (const r of data.rates)
    group(
      r.carrier,
      "rate",
      { base: "กก. แรก (สตางค์)", extra: "กก. ถัดไป (สตางค์)" },
      r,
      { carrier: r.carrier },
    );
  group("คูปอง", "coupon", {
    coupon: "รหัส",
    discount: "ส่วนลด (สตางค์)",
    expires: "หมดอายุ YYYY-MM-DD",
  });
  group("สาขา", "partner", {
    name: "ชื่อสาขา",
    lat: "ละติจูด",
    lng: "ลองจิจูด",
    commission: "ค่าคอมมิชชั่น %",
    notify: "LINE userId ผู้รับแจ้งเตือน",
  });
}
async function reload() {
  const data = await list(
    $("day").value ||
      new Intl.DateTimeFormat("sv-SE", { timeZone: "Asia/Bangkok" }).format(
        new Date(),
      ),
    $("status").value,
  );
  if (!$("day").value) $("day").value = data.today;
  $("desk").hidden = false;
  $("login").hidden = true;
  $("count").textContent =
    data.orders.length + " รายการ • คิวแจ้งเตือน " + data.queue;
  config(data);
  const box = $("list");
  box.replaceChildren();
  for (const o of data.orders) {
    const card = el("section", "", box),
      p = o.detail;
    el("h2", o.slot + " • " + states[o.status], card);
    el("b", o.ref + " / " + o.carrier + " × " + p.count, card);
    el(
      "p",
      (p.delivery === "shop" ? "ส่งที่ร้าน" : "ไปรับ") +
        " • " +
        p.sender +
        " " +
        p.phone +
        " " +
        p.address +
        " " +
        p.note,
      card,
    );
    const a = el("a", "เปิดหมุด", card);
    a.href = "https://www.google.com/maps?q=" + p.lat + "," + p.lng;
    a.target = "_blank";
    a.rel = "noreferrer";
    el("p", "ผู้รับ " + p.receiver + " " + p.mobile + " " + address(p), card);
    el(
      "p",
      p.kind +
        " " +
        p.grams +
        " กรัม " +
        [p.width, p.length, p.height].join(" × ") +
        " ซม. • มูลค่า " +
        thb(p.value) +
        " • COD " +
        p.cod +
        " บาท/ชิ้น",
      card,
    );
    summary(el("div", "", card), o.price);
    el(
      "p",
      payments[o.state] + " " + (o.tracking || "") + " " + o.progress,
      card,
    );
    el("p", "สร้าง " + o.created + " • คอมมิชชั่น " + thb(o.commission), card);
    const url = "?ref=" + o.ref;
    const change = async (action, more = {}) => {
      await api("staff/change" + url, { action, expected: o.status, ...more });
      await reload();
    };
    const row = el("div", "", card);
    row.className = "row";
    if (o.source === "sandbox" && o.tracking)
      button(row, "ใบปะหน้า Sandbox (ทดสอบ)", async () => {
        const a = el("a", "");
        a.href = URL.createObjectURL(
          await api("staff/label" + url, null, true),
        );
        a.download = "TEST-" + o.ref + ".pdf";
        a.click();
        setTimeout(() => URL.revokeObjectURL(a.href), 60000);
      });
    if (o.has_slip)
      button(row, "ดูสลิป", async (btn) => {
        const src = URL.createObjectURL(
          await api("staff/slip" + url, null, true),
        );
        const img = el("img", "", card);
        img.onload = () => URL.revokeObjectURL(src);
        img.src = src;
        btn.remove();
      });
    if (o.status !== "cancelled") {
      if (["slip_uploaded", "cash_on_pickup"].includes(o.state)) {
        button(
          row,
          o.state === "slip_uploaded" ? "ยืนยันสลิป" : "รับเงินสดแล้ว",
          async () => {
            if (confirm("ยืนยันรับ " + thb(o.total) + " แล้ว?"))
              await change("paid");
          },
        );
        if (o.state === "slip_uploaded")
          button(row, "ปฏิเสธสลิป", () => change("failed"));
      }
      const next = active[active.indexOf(o.status) + 1];
      if (next)
        button(row, states[next], () => {
          const tracking =
            next === "sent" && o.source === "table"
              ? prompt("เลขพัสดุจริงจากขนส่ง")
              : "";
          if (tracking !== null)
            return change("advance", {
              tracking: tracking.trim().toUpperCase(),
            });
        }).className = "active";
      if (o.status === "sent" && o.source === "table")
        button(row, "อัปเดตการติดตาม", () => {
          const progress = prompt("สถานะจากขนส่ง");
          if (progress) return change("progress", { progress });
        });
      for (const size of ["A6", "100 × 150"])
        button(row, "ใบรับงาน " + size, () => print(o, size));
      if (o.state === "paid")
        button(row, "ใบเสร็จ PDF", () => print(o, "receipt"));
    }
    button(row, "ตั้งส่วนลดสมาชิก", async () => {
      const discount = prompt("ส่วนลดประจำ (สตางค์)");
      if (discount)
        await api("staff/config", { action: "member", uid: o.uid, discount });
    });
    button(row, "ประวัติ", async (btn) => {
      const logs = await api("staff/log" + url);
      btn.remove();
      for (const l of logs) el("p", l.at + " " + l.event, card);
    });
  }
}
$("login").onsubmit = async (e) => {
  e.preventDefault();
  auth($("password").value);
  $("password").value = "";
  await reload();
};
$("logout").onclick = () => location.reload();
$("daily").onclick = () => report(false);
$("monthly").onclick = () => report(true);
$("day").onchange = $("status").onchange = $("reload").onclick = reload;
