"""Sandbox price check only. No order creation, prices, credentials, PII or raw bodies in logs."""

import os
import re
import sys
import shippop


def sample():
    common = {
        "name": "ทดสอบระบบ ไม่ต้องเข้ารับ",
        "tel": "0800000000",
        "address": "1/1",
        "province": "กรุงเทพมหานคร",
    }
    return {
        "from": dict(common, district="ถนนพญาไท", state="ราชเทวี", postcode="10400"),
        "to": dict(common, district="สีลม", state="บางรัก", postcode="10500"),
        "parcel": {
            "name": "ทดสอบ",
            "weight": 1000,
            "width": 15,
            "length": 20,
            "height": 10,
        },
    }


def main():
    os.environ["SHIPPOP_ENABLE_READONLY"] = "1"
    os.environ["SHIPPOP_ENABLE_WRITES"] = "0"
    try:
        available = shippop.check_pricelist(sample())
    except shippop.SandboxError as exc:
        # Only print known local categories, never provider text or configuration.
        reason = str(exc)
        if reason not in {
            "missing_secrets",
            "invalid_sandbox_url",
            "invalid_key",
            "rejected",
            "transport",
            "invalid_response",
        } and not re.fullmatch(r"http_[1-5][0-9]{2}_(json|html|other)", reason):
            reason = "request_failed"
        print("pricelist FAIL", reason)
        return 1
    except Exception:
        print("pricelist FAIL unexpected_error")
        return 1
    for code, name in shippop.PRICE_CHECK.items():
        print(name, code, "available" if available[code] else "unavailable")
    return int(not all(available.values()))


if __name__ == "__main__":
    sys.exit(main())
