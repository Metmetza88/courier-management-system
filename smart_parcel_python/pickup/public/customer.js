import {
  $,
  el,
  button,
  error,
  api,
  auth,
  input,
  choices,
  states,
  payments,
  summary,
  thb,
} from "./shared.js";
const form = $("order"),
  f = {};
let cfg,
  home,
  geo,
  map,
  pin,
  point,
  key,
  draft,
  edit = "",
  carrier = "",
  method = "",
  price;
const add = (box, title, k, type, opts) =>
  (f[k] = input($(box), title, k, type, opts));
function setup() {
  for (const [box, n, t, a] of [
    ["from", "sender", "phone", "address"],
    ["to", "receiver", "mobile", "destination"],
  ]) {
    add(box, "ชื่อ" + (box === "from" ? "ผู้ส่ง" : "ผู้รับ"), n, "text", {
      maxLength: 80,
    });
    add(box, "โทร 10 หลัก", t, "tel", { pattern: "0[0-9]{9}", maxLength: 10 });
    add(
      box,
      "บ้านเลขที่ / ถนน" +
        (box === "from" ? " / ตำบล อำเภอ จังหวัด รหัสไปรษณีย์" : ""),
      a,
      "text",
      { maxLength: 300 },
    ).parentNode.className = "wide";
  }
  add("from", "หมายเหตุ (ถ้ามี)", "note", "text", {
    required: false,
    maxLength: 300,
  }).parentNode.className = "wide";
  const delivery = add("slots", "บริการ", "delivery", "select");
  delivery.add(new Option("รับถึงบ้าน", "home"));
  delivery.add(new Option("นำส่งที่ร้าน", "shop"));
  add("slots", "วันและช่วงเวลา", "when", "select");
  for (const [k, label] of Object.entries({
    province: "จังหวัด",
    district: "อำเภอ / เขต",
    sub: "ตำบล / แขวง",
    zip: "รหัสไปรษณีย์",
  }))
    add("to", label, k, "select");
  cascade();
  for (const k of ["province", "district", "sub"])
    f[k].onchange = () => cascade(values());
  for (const [k, label, max, min = 1, step = 1] of [
    ["count", "จำนวนชิ้น", 100],
    ["weight", "น้ำหนัก (กก.)", 100, 0.001, 0.001],
    ["width", "กว้าง (ซม.)", 300],
    ["length", "ยาว (ซม.)", 300],
    ["height", "สูง (ซม.)", 300],
    ["value", "มูลค่า (บาท)", 1000000, 0, 0.01],
    ["cod", "เก็บปลายทาง (บาท/ชิ้น)", 100000],
  ]) {
    add(k === "cod" ? "codBox" : "parcel", label, k, "number", {
      min,
      max,
      step,
    });
  }
  choices(add("parcel", "ประเภทสินค้า", "kind", "select"), [
    "เสื้อผ้า",
    "เอกสาร",
    "ของใช้",
    "อาหารแห้ง",
    "แบตเตอรี่",
    "วัตถุไวไฟ",
    "อาวุธ",
    "ของมีชีวิต",
  ]);
  add("parcel", "คูปอง (ถ้ามี)", "coupon", "text", {
    required: false,
    maxLength: 80,
  });
  f.count.value = 1;
  $("codToggle").onchange = () => toggleCod();
  f.kind.onchange = warn;
  toggleCod();
}
function warn() {
  $("warning").textContent = ["วัตถุไวไฟ", "อาวุธ", "ของมีชีวิต"].includes(
    f.kind.value,
  )
    ? "งดรับสินค้าประเภทนี้"
    : f.kind.value === "แบตเตอรี่"
      ? "สินค้าจำกัด ตรวจสอบเงื่อนไขกับร้านก่อนส่ง • งด EMS"
      : "";
}
function toggleCod() {
  const on = $("codToggle").checked;
  $("codBox").hidden = f.cod.disabled = !on;
  if (!on) f.cod.value = "";
}
function cascade(data = {}) {
  let list = geo;
  for (const k of ["province", "district", "sub", "zip"]) {
    const items = Array.isArray(list)
      ? list
      : Object.keys(list).sort((a, b) => a.localeCompare(b, "th"));
    choices(f[k], items);
    f[k].value = items.includes(data[k])
      ? data[k]
      : items.length === 1
        ? items[0]
        : "";
    list = list[f[k].value] || {};
  }
}
function values() {
  return {
    ...Object.fromEntries(Object.entries(f).map(([k, v]) => [k, v.value])),
    ...point,
    cod: f.cod.value || 0,
    key,
    edit,
  };
}
function place(lat, lng) {
  point = { lat: Number(lat).toFixed(6), lng: Number(lng).toFixed(6) };
  if (pin) pin.remove();
  pin = L.circleMarker([lat, lng], {
    radius: 10,
    color: "#fff",
    fillColor: "#e12537",
    fillOpacity: 1,
  }).addTo(map);
  map.panTo([lat, lng]);
  $("position").textContent = "หมุดรับ " + point.lat + ", " + point.lng;
}
function restore(d) {
  for (const [k, v] of Object.entries(f))
    if (d[k] !== undefined) v.value = d[k];
  if (d.grams) f.weight.value = d.grams / 1000;
  if (d.grams) f.value.value = d.value / 100;
  cascade(d);
  warn();
  $("codToggle").checked = Number(d.cod) > 0;
  toggleCod();
  if (d.lat && d.lng) place(+d.lat, +d.lng);
  key = d.key || crypto.randomUUID();
  edit = d.edit || "";
}
function invalidate() {
  $("cash").classList.remove("active");
  $("qr").classList.remove("active");
  $("hint").textContent = "";
  carrier = method = "";
  price = null;
  $("pay").hidden = true;
  $("choices").replaceChildren();
  $("summary").replaceChildren();
  $("submit").disabled = true;
}
function save() {
  invalidate();
  try {
    localStorage.setItem(
      draft,
      JSON.stringify({ ...values(), expires: Date.now() + 86400000 }),
    );
  } catch {
    error(Error("อุปกรณ์ไม่อนุญาตให้เก็บร่าง"));
  }
}
function view(past) {
  form.hidden = past;
  $("past").hidden = !past;
  $("book").classList.toggle("active", !past);
  $("history").classList.toggle("active", past);
  if (!past) setTimeout(() => map.invalidateSize(), 0);
  window.scrollTo(0, 0);
}
function reset() {
  localStorage.removeItem(draft);
  form.reset();
  point = null;
  pin?.remove();
  $("position").textContent = "แตะแผนที่เพื่อปักหมุด";
  restore({});
  invalidate();
}
async function refresh() {
  home = await api("home");
  choices(f.when, home.slots);
  const target = $("past");
  target.replaceChildren();
  const filter = input(
    target,
    "ค้นหาด้วยเลขออเดอร์หรือเลขพัสดุ",
    "tracking",
    "search",
    { required: false },
  );
  filter.oninput = () => {
    for (const card of target.querySelectorAll("section[data-query]"))
      card.hidden = !card.dataset.query.includes(
        filter.value.toUpperCase().trim(),
      );
  };
  if (!home.orders.length) el("section", "ยังไม่มีรายการ", target);
  for (const o of home.orders) {
    const box = el("section", "", target);
    box.dataset.query = (o.ref + " " + (o.tracking || "")).toUpperCase();
    el("h2", o.ref + " • " + states[o.status], box);
    el(
      "p",
      o.day +
        " " +
        o.slot +
        " • " +
        o.carrier +
        " × " +
        o.detail.count +
        " • " +
        (o.detail.delivery === "home" ? "รับถึงบ้าน" : "นำส่งที่ร้าน"),
      box,
    );
    summary(el("div", "", box), o.price);
    if (o.tracking) el("b", o.tracking + " • " + o.progress, box);
    if (o.status === "cancelled") continue;
    el("p", payments[o.state], box);
    if (["pending", "failed"].includes(o.state)) {
      button(box, "เปิด QR และแนบสลิป", async (btn) => {
        const { payload } = await api("qr?ref=" + o.ref);
        const qr = qrcode(0, "M");
        qr.addData(payload);
        qr.make();
        if (cfg.mode !== "live")
          el("b", "ทดสอบเท่านั้น ห้ามโอนเงินจริง", box).className = "danger";
        el("img", "", box).src = qr.createDataURL(6, 4);
        const file = input(
          box,
          "เลือกภาพ JPEG หรือ PNG ไม่เกิน 4 MB",
          "slip",
          "file",
          { accept: "image/jpeg,image/png" },
        );
        button(box, "ส่งสลิป", async () => {
          if (!file.files[0] || file.files[0].size > 4000000)
            throw Error("เลือกภาพไม่เกิน 4 MB");
          await api("upload?ref=" + o.ref, file.files[0]);
          await refresh();
        });
        btn.remove();
      });
    }
    if (["new", "accepted"].includes(o.status)) {
      if (o.state === "cash_on_pickup")
        button(box, "แก้ไขและจองแทนรายการเดิม", () => {
          reset();
          restore({ ...o.detail, edit: o.ref, when: o.day + " " + o.slot });
          save();
          view(false);
        });
      if (["cash_on_pickup", "pending", "failed"].includes(o.state))
        button(box, "ยกเลิก", async () => {
          if (confirm("ยกเลิก " + o.ref + "?")) {
            await api("cancel?ref=" + o.ref, {});
            await refresh();
          }
        });
    }
  }
}
async function init() {
  cfg = await api("config");
  $("mode").textContent =
    cfg.mode === "live"
      ? "รับพัสดุถึงบ้าน"
      : "ทดสอบ • ห้ามใช้ข้อมูลจริงหรือโอนเงิน";
  if (cfg.mode === "mock") auth("demo-local");
  else {
    await new Promise((resolve, reject) =>
      document.head.append(
        Object.assign(document.createElement("script"), {
          src: "https://static.line-scdn.net/liff/edge/2/sdk.js",
          onload: resolve,
          onerror: reject,
        }),
      ),
    );
    await liff.init({ liffId: cfg.liff });
    if (!liff.isLoggedIn()) {
      liff.login();
      return;
    }
    const profile = await liff.getProfile();
    if (!profile.userId) throw Error("กรุณาอนุญาตสิทธิ์ profile");
    auth(liff.getAccessToken());
    $("name").textContent = profile.displayName;
  }
  geo = await (await fetch("geo.json")).json();
  setup();
  await refresh();
  $("name").textContent = home.name;
  if (cfg.phone) $("contact").href = "tel:" + cfg.phone;
  else
    $("contact").href = "https://line.me/R/ti/p/" + encodeURIComponent(cfg.oa);
  $("rule").textContent =
    "รับฟรีตั้งแต่ " +
    home.settings.minimum +
    " ชิ้น ภายใน " +
    home.settings.radius +
    " กม. • ค่าส่งคิดตามปกติ";
  $("qr").disabled = !cfg.qr;
  draft = "express.pickup." + cfg.mode + "." + home.uid;
  form.hidden = false;
  map = L.map("map").setView(cfg.shop, 14);
  L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
    attribution:
      '© <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>',
  }).addTo(map);
  L.circle(cfg.shop, {
    radius: home.settings.radius * 1000,
    color: "#00766d",
    interactive: false,
  }).addTo(map);
  map.on("click", (e) => {
    place(e.latlng.lat, e.latlng.lng);
    save();
  });
  $("locate").onclick = () =>
    navigator.geolocation.getCurrentPosition(
      (pos) => {
        place(pos.coords.latitude, pos.coords.longitude);
        save();
      },
      () => error(Error("แตะแผนที่เพื่อเลือกจุดรับ")),
    );
  let saved;
  try {
    saved = JSON.parse(localStorage.getItem(draft));
    if (!(saved?.expires > Date.now())) {
      localStorage.removeItem(draft);
      saved = null;
    }
  } catch {}
  restore(saved || { ...home.addresses.from, ...home.addresses.to });
  form.oninput = save;
  form.onchange = save;
  $("clear").onclick = reset;
  $("forget").onclick = async () => {
    if (confirm("ลบที่อยู่ที่จำไว้และร่างบนเครื่องนี้?")) {
      await api("forget", {});
      reset();
    }
  };
  $("book").onclick = () => view(false);
  $("history").onclick = async () => {
    const when = f.when.value;
    await refresh();
    f.when.value = when;
    view(true);
  };
  $("rates").onclick = async () => {
    if (!form.reportValidity()) return;
    if (
      [f.sender, f.receiver, f.address, f.destination].some(
        (i) => !i.value.trim(),
      )
    )
      throw Error("กรุณาระบุชื่อและที่อยู่");
    if (
      point &&
      !(
        +point.lat >= 5 &&
        +point.lat <= 21 &&
        +point.lng >= 97 &&
        +point.lng <= 106
      )
    )
      throw Error("ตรวจสอบตำแหน่งรับในประเทศไทย");
    if (!point) throw Error("เลือกตำแหน่งบนแผนที่");
    invalidate();
    const snapshot = values();
    const rates = await api("quote", { ...snapshot, consent: true });
    if (JSON.stringify(snapshot) !== JSON.stringify(values())) return;
    $("choices").replaceChildren();
    for (const [label, row] of Object.entries(rates)) {
      const b = button($("choices"), "", () => {
        for (const node of $("choices").children)
          node.classList.toggle("active", node === b);
        carrier = label;
        price = row;
        summary($("summary"), row);
        $("pay").hidden = false;
      });
      b.disabled = row.blocked;
      el("i", label, b).className = label;
      el(
        "span",
        row.blocked
          ? "งดรับสินค้านี้"
          : thb(row.shipping) +
              " • " +
              row.eta +
              " • " +
              (row.source === "table" ? "เรตร้าน" : "Sandbox"),
        b,
      );
    }
    $("choices").scrollIntoView({ block: "nearest" });
  };
  for (const id of ["cash", "qr"])
    $(id).onclick = () => {
      method = id;
      for (const b of ["cash", "qr"]) $(b).classList.toggle("active", b === id);
      $("hint").textContent =
        id === "cash" ? payments.cash_on_pickup : "เปิด QR หลังยืนยันรายการ";
      $("submit").disabled = false;
    };
  form.onsubmit = async (e) => {
    e.preventDefault();
    if (!carrier || !method || $("submit").disabled) return;
    $("submit").disabled = true;
    try {
      await api("order", {
        ...values(),
        consent: $("consent").checked,
        save: $("save").checked,
        carrier,
        method,
        total: price.total,
      });
      reset();
      await refresh();
      view(true);
    } finally {
      $("submit").disabled = !method;
    }
  };
  view(
    ["history", "track"].includes(
      new URLSearchParams(location.search).get("view"),
    ),
  );
}
init().catch(error);
