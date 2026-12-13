"""One isolated SHIPPOP Dev order. No retry, raw output, saved PDF, payment or pickup."""
import base64
import io
import os
import sys
from decimal import Decimal

import shippop
import orders
from backend import connect
from check_sandbox import sample
from pypdf import PdfReader


def check(ok, reason):
    if not ok:
        raise shippop.SandboxError(reason)


def exercise(db):
    db.execute("SELECT COUNT(*) AS n FROM shippop_orders")
    check(db.fetchone()["n"] == 0, "not_empty")
    db.execute("SELECT emp_id,email,branch_id FROM employee WHERE is_deleted=0 AND branch_id>0 ORDER BY emp_id LIMIT 1")
    actor = db.fetchone()

    def request(action, **kwargs):
        return orders.dispatch(db, actor["emp_id"], actor["email"],
                               {"action": action, "branch_id": actor["branch_id"], **kwargs})

    check(shippop.member(), "unverified_member")
    print("PASS member")
    parcel = sample()
    quote = request("quote", shipment=parcel)
    available = {r["courier_code"]: r for r in quote["services"] if r["available"] and r["supported"]}
    code = next((c for c in ("EMST", "FLE") if c in available), None)
    check(code, "no_test_service")
    rate = Decimal(available[code]["cost_thb"])
    check(0 < rate <= 150, "outside_test_limit")
    print("PASS price", code)
    ref = quote["ref"]
    price = str(rate + Decimal("10.00"))
    booked = request("book", shipment=parcel, courier_code=code, ref=ref,
                     sale=price, service_fee="5.00", discount="2.00")
    check(booked["phase"] == "booked", "booking_requires_review")
    print("PASS booking")
    row = request("dashboard")["orders"][0]
    check(row["cost"] == rate and row["tracking_code"], "cost_or_reference_changed")
    success = True
    try:
        confirmation = request("confirm", ref=ref, accepted_cost=str(rate))
        check(confirmation["phase"] == "confirmed", "confirm_not_verified")
        print("PASS confirmed state")
    except shippop.SandboxError as error:
        print("FAIL confirm", error)
        success = False
    for action in ("track", "label"):
        try:
            result = request(action, ref=ref)
            if action == "track":
                check(result["order_status"], "no_status")
            else:
                pdf = PdfReader(io.BytesIO(base64.b64decode(result["pdf"], validate=True)))
                page = pdf.pages[0]
                check(len(pdf.pages) == 1 and (page.mediabox.width, page.mediabox.height) == (288, 432),
                      "invalid_pdf_dimensions")
            print("PASS", action)
        except shippop.SandboxError as error:
            print("FAIL", action, error)
            success = False
    dashboard = request("dashboard")
    summary = dashboard["branches"][0]
    check(summary["shipments"] == 1 and summary["cost"] == rate and summary["profit"] == Decimal("13")
          and summary["fees"] == 5 and summary["revenue"] == rate + 13, "summary_not_verified")
    check(dashboard["orders"][0]["courier_tracking_code"], "awaiting_carrier_number")
    print("PASS carrier number and branch financial totals in disposable MySQL")
    return success


def main():
    # The push trigger additionally binds this to a single predecessor SHA.
    check(os.getenv("GITHUB_REPOSITORY") == "Metmetza88/courier-management-system"
          and os.getenv("GITHUB_REF") == "refs/heads/codex/shippop-branch-ledger"
          and os.getenv("GITHUB_EVENT_NAME") == "push" and os.getenv("GITHUB_RUN_ATTEMPT") == "1"
          and os.getenv("PARCEL_DB_NAME") == "parcel_sandbox_once"
          and os.getenv("PARCEL_DB_HOST") == "127.0.0.1" and not os.getenv("PARCEL_DB_SOCKET")
          and shippop.BASE_URL == "https://mkpservice.shippop.dev/", "disabled")
    with connect() as conn, conn.cursor() as db:
        return exercise(db)


if __name__ == "__main__":
    try:
        sys.exit(0 if main() else 1)
    except shippop.SandboxError as error:
        print("STOP", error)
    except Exception as error:
        print("STOP", type(error).__name__)
    sys.exit(1)
