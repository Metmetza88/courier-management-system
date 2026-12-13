"""Read-only check of the synthetic EMS order from run 49172055267. No identifiers in logs."""
import base64
import io
import os
from datetime import datetime
from pypdf import PdfReader
import shippop
import branch_service
from check_sandbox import sample


def main():
    if os.getenv("SHIPPOP_ENABLE_WRITES") == "1":
        raise shippop.SandboxError("writes_must_be_disabled")
    shippop.member()
    print("PASS member")
    day = "2026-12-14"  # 22:23 UTC on Dec 13 is 05:23 in Bangkok.
    data = shippop._post("report-shipment", {
        "email":shippop._secret("SHIPPOP_EMAIL"), "start_date":day, "end_date":day, "page":1,
    }).get("data")
    if isinstance(data,dict):
        data = data.get("orders", data)
    if isinstance(data,dict):
        data = list(data.values())
    matches = []
    for row in data if isinstance(data,list) else []:
        if not isinstance(row,dict) or row.get("courier_code") != "EMST":
            continue
        if not all(isinstance(row.get(side),dict) and
                   row[side].get("name") == sample()[side]["name"] and
                   str(row[side].get("postcode")) == sample()[side]["postcode"]
                   for side in ("from","to")):
            continue
        try:
            dt = datetime.fromisoformat(row["datetime_order"])
        except (ValueError,KeyError,TypeError):
            continue
        if dt.strftime("%Y-%m-%d %H:%M") == "2026-12-14 05:23":
            matches.append(row)
    if len(matches) != 1:
        raise shippop.SandboxError("no_unique_test_row")
    print("PASS unique test row")
    order = {"tracking_code":matches[0]["tracking_code"],"courier_code":"EMST"}
    row = shippop.track(order)
    if not row["courier_tracking_code"] or row["courier_tracking_code"] != matches[0]["courier_tracking_code"]:
        raise shippop.SandboxError("tracking_mismatch")
    data = branch_service.label_pdf(order)
    doc = PdfReader(io.BytesIO(base64.b64decode(data["pdf"], validate=True)))
    page = doc.pages[0]
    if len(doc.pages) != 1 or (page.mediabox.width,page.mediabox.height) != (288,432):
        raise shippop.SandboxError("dimensions")
    print("PASS existing EMS Sandbox label 4x6")


if __name__ == "__main__":
    try:
        main()
    except shippop.SandboxError as exc:
        print("STOP", exc)
        raise SystemExit(1)
    except Exception as exc:
        print("STOP",type(exc).__name__)
        raise SystemExit(1)
