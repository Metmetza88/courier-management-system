"""Read-only probes. No order creation, prices, credentials, PII or raw bodies in logs."""

import os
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
    failed = False
    for name, operation in [
        ("member", shippop.member),
        ("pricelist 10400-10500 1kg", lambda: shippop.services(sample())),
        ("J&T direct check", lambda: shippop.services(dict(sample(), courier_code="JNTP"))),
        ("J&T dropoff check", lambda: shippop.services(dict(sample(), courier_code="JNTD"))),
    ]:
        try:
            result = operation()
            print(name, "OK")
            if isinstance(result, list):
                if not result:
                    print("No validated service for this inquiry")
                for row in result:
                    print(
                        row["courier_code"],
                        "available" if row["available"] else "unavailable",
                    )
        except shippop.SandboxError as exc:
            print(
                name,
                "SKIP missing secrets"
                if str(exc) == "missing_secrets"
                else "FAIL " + str(exc),
            )
            failed = True
    return int(failed)


if __name__ == "__main__":
    os.environ["SHIPPOP_ENABLE_READONLY"] = "1"
    sys.exit(main())
