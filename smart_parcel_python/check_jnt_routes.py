"""Additional J&T-only price samples for the isolated trial."""
import os
import sys

import shippop
from check_sandbox import sample


def main():
    os.environ["SHIPPOP_ENABLE_READONLY"] = "1"
    os.environ["SHIPPOP_ENABLE_WRITES"] = "0"
    routes = [
        ("สีลม", "บางรัก", "กรุงเทพมหานคร", "10500", 1000),
        ("สีลม", "บางรัก", "กรุงเทพมหานคร", "10500", 500),
        ("สุเทพ", "เมืองเชียงใหม่", "เชียงใหม่", "50200", 1000),
        ("ในเมือง", "เมืองขอนแก่น", "ขอนแก่น", "40000", 1000),
    ]
    data = {}
    for district, state, province, postcode, grams in routes:
        item = sample()
        item["to"].update(
            district=district, state=state, province=province, postcode=postcode
        )
        item["parcel"]["weight"] = grams
        for code in ("JNTP", "JNTD"):
            data[str(len(data))] = {**item, "courier_code": code, "showall": 0}
    response = shippop._post("pricelist", {"data": data})
    rows = response.get("data")
    if isinstance(rows, list):
        rows = {str(i): row for i, row in enumerate(rows)}
    if not isinstance(rows, dict) or rows.keys() != data.keys():
        print("Trial missing rows")
        return 1
    found = False
    for index, item in data.items():
        row = rows[index]
        code = item["courier_code"]
        if row != [] and not isinstance(row, dict):
            print("Trial invalid row")
            return 1
        valid = code in row and any(
            rate["available"] for rate in shippop._rates({code: row[code]})
        )
        found |= valid
        print(
            "Trial", item["to"]["postcode"], item["parcel"]["weight"],
            code, "available" if valid else "unavailable",
        )
    return int(not found)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception:
        print("Trial unable to verify response")
        sys.exit(1)
