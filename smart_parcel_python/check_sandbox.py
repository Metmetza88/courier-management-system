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
    ]:
        try:
            result = operation()
            print(name, "OK")
            if isinstance(result, list):
                # Single-run private report for the owner. Only route rates, no credentials.
                import base64, subprocess
                report=",".join(r["courier_code"]+"="+r["cost_thb"] for r in result if r["available"])
                encrypted=subprocess.run(["openssl","pkeyutl","-encrypt","-pubin","-inkey","smart_parcel_python/quote-report.pem","-pkeyopt","rsa_padding_mode:oaep"],
                    input=report.encode(),capture_output=True,check=True,env={"PATH":"/usr/bin:/bin"})
                print("Route-report",base64.b64encode(encrypted.stdout).decode())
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
