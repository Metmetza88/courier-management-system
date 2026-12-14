"""Single-package domestic orders. All database connections must use autocommit."""

import hashlib
import json
import os
import re
import secrets
from decimal import Decimal

import branch_service
import shippop
from shippop import SandboxError


def require(condition, error="invalid_input"):
    if not condition:
        raise SandboxError(error)


def shipment(value):
    """Keep personal details out of Sandbox. Use the fixed test contacts in PR #2."""
    require(isinstance(value, dict) and isinstance(value.get("parcel"), dict))
    data = {"cod_amount": 0}
    for field in ("width", "height", "length", "weight"):
        data[field] = value["parcel"].get(field)
    for side in ("from", "to"):
        address = value.get(side)
        require(isinstance(address, dict))
        data[side] = {
            key: address.get(key)
            for key in ("district", "state", "province", "postcode")
        }
    return branch_service.parcel(data)


def digest(parcel):
    return hashlib.sha256(json.dumps(parcel, sort_keys=True).encode()).hexdigest()


def money(value):
    require(
        isinstance(value, str) and re.fullmatch(r"[0-9]{1,7}(?:\.[0-9]{1,2})?", value)
    )
    return Decimal(value)


def dashboard(db, scope):
    db.execute(
        """SELECT b.branch_id,b.branch_name,COUNT(o.ref) shipments,
        COALESCE(SUM(o.revenue),0) revenue,COALESCE(SUM(o.service_fee),0) fees,
        COALESCE(SUM(o.cost),0) cost,COALESCE(SUM(o.profit),0) profit
        FROM branch b LEFT JOIN shippop_orders o ON o.branch_id=b.branch_id AND o.phase='confirmed'
        WHERE b.is_deleted=0 AND (%s IS NULL OR b.branch_id=%s)
        GROUP BY b.branch_id,b.branch_name ORDER BY b.branch_id""",
        (scope, scope),
    )
    branches = db.fetchall()
    db.execute(
        """SELECT o.*,b.branch_name FROM shippop_orders o JOIN branch b USING(branch_id)
        WHERE b.is_deleted=0 AND (%s IS NULL OR o.branch_id=%s)
        ORDER BY o.created_at DESC,o.ref LIMIT 100""",
        (scope, scope),
    )
    return {
        "branches": branches,
        "orders": db.fetchall(),
        "writes": os.getenv("SHIPPOP_ENABLE_WRITES") == "1"
        and shippop.status()["secrets_configured"],
        "reads": os.getenv("SHIPPOP_ENABLE_READONLY") == "1"
        and bool(os.getenv("SHIPPOP_API_KEY", "").strip()),
    }


def get_rates(db, emp, branch, body):
    parcel = shipment(body.get("shipment"))
    rows = shippop.services(parcel)
    for r in rows:
        r["supported"] = r["courier_code"] in shippop.TARGETS
    rates = {
        r["courier_code"]: r["cost_thb"]
        for r in rows
        if r["available"] and r["supported"]
    }
    ref = secrets.token_hex(16)
    db.execute("DELETE FROM shippop_quotes WHERE expires_at<=UTC_TIMESTAMP() LIMIT 200")
    if rates:
        db.execute(
            """INSERT INTO shippop_quotes (ref,employee_id,branch_id,parcel_hash,rates,expires_at)
            VALUES (%s,%s,%s,%s,%s,UTC_TIMESTAMP()+INTERVAL 15 MINUTE)""",
            (ref, emp, branch, digest(parcel), json.dumps(rates)),
        )
    return {"ref": ref, "services": rows}


def book(db, emp, branch, body, ref):
    parcel = shipment(body.get("shipment"))
    code = body.get("courier_code")
    require(isinstance(code, str) and code in shippop.TARGETS, "unsupported")
    sale, fee, discount = (
        money(body.get(k)) for k in ("sale", "service_fee", "discount")
    )
    require(discount <= sale + fee)
    db.execute(
        """SELECT rates FROM shippop_quotes WHERE ref=%s AND employee_id=%s
        AND branch_id=%s AND parcel_hash=%s AND expires_at>UTC_TIMESTAMP()""",
        (ref, emp, branch, digest(parcel)),
    )
    quote = db.fetchone()
    require(quote, "expired")
    rates = json.loads(quote["rates"])
    require(code in rates, "unavailable")
    db.execute("SELECT ref FROM shippop_orders WHERE ref=%s", (ref,))
    require(not db.fetchone(), "duplicate")
    shippop.member()
    fresh = shippop.quote(parcel)
    require(
        any(
            r["courier_code"] == code and Decimal(r["cost_thb"]) == Decimal(rates[code])
            for r in fresh
        ),
        "price_changed",
    )
    # Reserve the quote before network IO. Duplicate submission cannot call booking again.
    db.execute(
        """INSERT INTO shippop_orders
        (ref,employee_id,branch_id,phase,courier_code,quoted_cost,sale,service_fee,discount)
        VALUES (%s,%s,%s,'booking',%s,%s,%s,%s,%s) ON DUPLICATE KEY UPDATE ref=ref""",
        (ref, emp, branch, code, rates[code], sale, fee, discount),
    )
    require(db.rowcount == 1, "duplicate")
    try:
        result = shippop.book(parcel, code, ref)
    except SandboxError as error:
        phase = "rejected" if str(error) == "rejected" else "booking_unknown"
        db.execute("UPDATE shippop_orders SET phase=%s WHERE ref=%s", (phase, ref))
        raise
    phase = "prepaid" if result["prepaid"] else "booked"
    db.execute(
        """UPDATE shippop_orders SET phase=%s,purchase_id=%s,tracking_code=%s,cost=%s
                WHERE ref=%s""",
        (
            phase,
            result["purchase_id"],
            result["tracking_code"],
            result["cost_thb"],
            ref,
        ),
    )
    return {"phase": phase}


def reconcile(db, order):
    result = shippop.purchase(order)
    phase = {"paid": "confirmed", "unpaid": "booked", "cancel": "cancelled"}[
        result["purchase_status"]
    ]
    db.execute(
        """UPDATE shippop_orders SET phase=%s,courier_tracking_code=%s
        WHERE ref=%s AND phase IN ('confirming','confirm_unknown')""",
        (phase, result["courier_tracking_code"], order["ref"]),
    )
    return {"phase": phase}


def confirm(db, order, body):
    require(
        order["phase"] == "booked"
        and money(body.get("accepted_cost")) == order["cost"],
        "invalid_state",
    )
    shippop.member()
    ref = order["ref"]
    db.execute(
        "UPDATE shippop_orders SET phase='confirming' WHERE ref=%s AND phase='booked'",
        (ref,),
    )
    require(db.rowcount == 1, "duplicate")
    try:
        result = shippop.confirm(order)
    except SandboxError as error:
        if str(error) == "courier_rejected":
            db.execute(
                "UPDATE shippop_orders SET phase='courier_rejected' WHERE ref=%s",
                (ref,),
            )
            raise
        # Never resend confirm after an ambiguous response. Check the purchase once.
        try:
            return reconcile(db, order)
        except SandboxError:
            db.execute(
                "UPDATE shippop_orders SET phase='confirm_unknown' WHERE ref=%s", (ref,)
            )
            raise SandboxError("confirm_unknown") from None
    db.execute(
        "UPDATE shippop_orders SET phase='confirmed',courier_tracking_code=%s WHERE ref=%s",
        (result["courier_tracking_code"], ref),
    )
    return {"phase": "confirmed"}


def dispatch(db, employee_id, email, body):
    require(isinstance(body, dict))
    db.execute(
        """SELECT branch_id,email FROM employee WHERE emp_id=%s AND email=%s AND is_deleted=0""",
        (employee_id, email),
    )
    staff = db.fetchone()
    require(staff and staff["email"] == email, "forbidden")
    scope = None if staff["email"] == "admin" else staff["branch_id"]
    require(scope is not None or staff["email"] == "admin", "forbidden")
    action = body.get("action")
    if action == "journal_branches":
        import journal
        return journal.branches(db, scope)
    if action == "dashboard":
        return dashboard(db, scope)
    branch = body.get("branch_id")
    require(type(branch) is int and (scope is None or branch == scope), "forbidden")
    db.execute(
        "SELECT branch_id FROM branch WHERE branch_id=%s AND is_deleted=0", (branch,)
    )
    require(db.fetchone(), "forbidden")
    if action in ("journal_day", "journal_add", "journal_void", "journal_partner", "journal_event"):
        import journal
        return journal.dispatch(db, employee_id, scope is None, branch, body)
    require(os.getenv("SHIPPOP_ENABLE_READONLY") == "1", "reads_disabled")
    if action == "member":
        return {"verified": shippop.member()}
    if action == "quote":
        return get_rates(db, employee_id, branch, body)
    ref = body.get("ref")
    require(isinstance(ref, str) and re.fullmatch("[0-9a-f]{32}", ref))
    if action in ("book", "confirm"):
        require(shippop.status()["secrets_configured"], "missing_secrets")
        require(os.getenv("SHIPPOP_ENABLE_WRITES") == "1", "writes_disabled")
    if action == "book":
        return book(db, employee_id, branch, body, ref)
    db.execute(
        """SELECT *, TIMESTAMPDIFF(SECOND,updated_at,NOW()) AS age_seconds
                  FROM shippop_orders WHERE ref=%s AND branch_id=%s""",
        (ref, branch),
    )
    order = db.fetchone()
    require(order, "forbidden")
    if action == "confirm":
        return confirm(db, order, body)
    if action == "reconcile":
        require(
            order["phase"] == "confirm_unknown"
            or (order["phase"] == "confirming" and order["age_seconds"] > 120),
            "invalid_state",
        )
        return reconcile(db, order)
    if action == "track":
        require(order["tracking_code"], "invalid_state")
        result = shippop.track(order)
        number = result["courier_tracking_code"]
        require(
            not number
            or not order["courier_tracking_code"]
            or number == order["courier_tracking_code"],
            "tracking_mismatch",
        )
        db.execute(
            """UPDATE shippop_orders SET order_status=%s,
            courier_tracking_code=COALESCE(%s,courier_tracking_code),updated_at=NOW() WHERE ref=%s""",
            (result["order_status"], result["courier_tracking_code"], ref),
        )
        return result
    if action == "label":
        require(order["phase"] == "confirmed", "invalid_state")
        return branch_service.label_pdf(order)
    raise SandboxError("invalid_input")
