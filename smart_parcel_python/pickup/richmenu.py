"""ตรวจบัญชีก่อนเพิ่มเมนูสี่ปุ่ม ไม่ลบเมนูเดิม"""

import os
import sys
import urllib.error
import urllib.request

from core import ROOT, need, shippop
from messaging import call
from server import load


def menu(liff, oa):
    base = "https://liff.line.me/" + liff
    links = [
        base,
        base + "?view=track",
        base + "?view=history",
        "https://line.me/R/oaMessage/%40" + oa.lstrip("@") + "/",
    ]
    areas = []
    for i, label in enumerate(["เรียกรับพัสดุ", "ติดตามพัสดุ", "ประวัติของฉัน", "ติดต่อร้าน"]):
        areas.append(
            {
                "bounds": {
                    "x": i % 2 * 1250,
                    "y": i // 2 * 843,
                    "width": 1250,
                    "height": 843,
                },
                "action": {"type": "uri", "label": label, "uri": links[i]},
            }
        )
    return {
        "size": {"width": 2500, "height": 1686},
        "selected": True,
        "name": "EXPRESS pickup",
        "chatBarText": "บริการพัสดุ",
        "areas": areas,
    }


def install(apply):
    mode, _, _ = load()
    need(mode == "live", "ต้องตั้งค่า live ก่อนผูกเมนู")
    token = os.environ["LINE_CHANNEL_ACCESS_TOKEN"]
    base = "https://api.line.me/v2/bot/"
    bot = call(base + "info", token)
    oa = os.getenv("LINE_OA_ID", "@699pewdz")
    need(
        bot["basicId"] == oa and bot["userId"] == os.environ["LINE_BOT_ID"],
        "บัญชีไม่ตรงกับร้าน",
    )

    def current():
        try:
            return call(base + "user/all/richmenu", token)["richMenuId"]
        except urllib.error.HTTPError as exc:
            if exc.code != 404:
                raise

    spec = menu(os.environ["LIFF_ID"], oa)
    call(base + "richmenu/validate", token, spec)
    previous = current()
    print("ตรวจรูปแบบเมนูผ่าน", oa, "เมนูเดิม", previous)
    if not apply:
        return
    need(not previous, "พบเมนูเดิม กรุณาตรวจสอบก่อน")
    image = (ROOT / "richmenu.png").read_bytes()
    mid = call(base + "richmenu", token, spec)["richMenuId"]
    print("รหัสเมนูใหม่", mid)
    req = urllib.request.Request(
        "https://api-data.line.me/v2/bot/richmenu/" + mid + "/content",
        image,
        {"Content-Type": "image/png", "Authorization": "Bearer " + token},
    )
    with urllib.request.build_opener(shippop.NoRedirect).open(
        req, timeout=15
    ) as response:
        need(response.status == 200)
    need(not current(), "เมนูถูกเปลี่ยนแล้ว")
    call(base + "user/all/richmenu/" + mid, token, {})
    need(current() == mid, "ต้องตรวจเมนูที่แสดงจริง")
    print("ติดตั้งเมนูแล้ว")


if __name__ == "__main__":
    install(sys.argv[1:] == ["--apply"])
