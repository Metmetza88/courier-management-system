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


def check_prices():
    """Report only the known carrier codes. A missing rate is not an entitlement decision."""
    rows = shippop.services(sample())
    returned = {row["courier_code"]: row["available"] for row in rows}
    available = False
    for code in ("JNTP", "JNTD", "FLE", "EMST", "SPX"):
        if code not in returned:
            state = "no_validated_rate"
        else:
            state = "available" if returned[code] else "unavailable"
            available |= returned[code]
        print(code, state)
    return available


def main(prices_only=False):
    os.environ["SHIPPOP_ENABLE_READONLY"] = "1"
    os.environ["SHIPPOP_ENABLE_WRITES"] = "0"
    failed = False
    probes = [("pricelist 10400-10500 1kg", check_prices)]
    if not prices_only:
        probes.insert(0, ("member", shippop.member))
        probes.extend([
            ("JNTP", lambda: shippop.services(dict(sample(), courier_code="JNTP"))),
            ("JNTD", lambda: shippop.services(dict(sample(), courier_code="JNTD"))),
        ])
    for name, operation in probes:
        try:
            result = operation()
            if isinstance(result, list):
                found = any(row["courier_code"] == name and row["available"] for row in result)
                print(name, "direct query", "available" if found else "no_available_rate")
            elif not result:
                print(name, "FAIL no available target rate")
                failed = True
            elif name == "member":
                print("member OK")
        except shippop.SandboxError as exc:
            print(
                name,
                "SKIP missing secrets"
                if str(exc) == "missing_secrets"
                else "FAIL " + str(exc),
            )
            return 1
    return int(failed)


if __name__ == "__main__":
    if sys.argv[1:] not in ([], ["--prices-only"]):
        sys.exit("Unsupported check")
    sys.exit(main(prices_only=bool(sys.argv[1:])))
