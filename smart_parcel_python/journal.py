"""Branch ledger for manually entered amounts. No provider calls or payment status."""
from datetime import date, timedelta
import os
import re

import pymysql
import partners
from shippop import SandboxError


CARRIERS = ("FLE", "JNTP", "SPX", "EMST")
SERVICES = ("power", "water", "phone", "wifi", "airtime", "tv")
LIMIT = 500


def check(condition, error="invalid_input"):
    if not condition:
        raise SandboxError(error)


def enabled():
    check(os.getenv("PARCEL_ENABLE_JOURNAL") == "1", "journal_disabled")


def branches(db, scope):
    enabled()
    db.execute("""SELECT branch_id,branch_name FROM branch WHERE is_deleted=0
                  AND (%s IS NULL OR branch_id=%s) ORDER BY branch_id""", (scope, scope))
    return {"branches": db.fetchall(), "partners": partners.enabled()}


def reference(value):
    check(isinstance(value, str) and re.fullmatch("[A-Z][A-Z0-9_-]{2,31}", value))
    return value


def validate(item):
    check(isinstance(item, dict) and set(item) == {
        "ref", "kind", "amount", "fee", "cost", "discount"
    })
    ref = reference(item["ref"])
    kind = item["kind"]
    check(kind in CARRIERS + SERVICES)
    values = [item[k] for k in ("amount", "fee", "cost", "discount")]
    check(all(type(n) is int and 0 <= n < 1_000_000_000 for n in values))
    amount, fee, _, discount = values
    check(amount > 0 and discount <= fee + (amount if kind in CARRIERS else 0))
    return ref, kind, *values


def day_page(db, employee, admin, branch, body):
    try:
        day = date.fromisoformat(body["day"])
        check(day.isoformat() == body["day"])
        end = day + timedelta(days=1)
    except (KeyError, ValueError, OverflowError, TypeError):
        raise SandboxError("invalid_input") from None
    after = reference(body["after"]) if "after" in body else ""
    share_column = """COALESCE((SELECT s.system_bp FROM counter_parcel_shares s
                        WHERE s.branch_id=counter_journal.branch_id AND s.ref=counter_journal.ref),0)""" if partners.enabled() else "0"
    db.execute(
        f"""SELECT {share_column} AS system_bp,ref,kind,amount,fee,cost,discount,
         DATE_FORMAT(entered_at,'%%Y-%%m-%%dT%%H:%%i:%%s+07:00') created,
         DATE_FORMAT(void_at,'%%Y-%%m-%%dT%%H:%%i:%%s+07:00') voided,
         (employee_id=%s OR %s) can_void FROM counter_journal
         WHERE branch_id=%s AND entered_at>=%s AND entered_at<%s AND ref>%s
         ORDER BY ref LIMIT %s""",
        (employee, admin, branch, day, end, after, LIMIT + 1),
    )
    rows = db.fetchall()
    # MariaDB may return the COALESCE expression as Decimal. Keep the JSON contract numeric.
    for row in rows:
        row["system_bp"] = int(row["system_bp"])
    return {"items": rows[:LIMIT], "more": len(rows) > LIMIT}


def dispatch(db, employee, admin, branch, body):
    enabled()
    action = body["action"]
    if action == "journal_day":
        return day_page(db, employee, admin, branch, body)
    if action in ("journal_partner", "journal_event"):
        return partners.dispatch(db, employee, admin, branch, body, reference)
    if partners.enabled():
        with partners.locked(db, branch):
            result = write(db, employee, admin, branch, body)
            if action == "journal_add" and body["item"]["kind"] in CARRIERS:
                partners.snapshot(db, branch, body["item"], body.get("accepted_bp", 0))
            return result
    return write(db, employee, admin, branch, body)


def write(db, employee, admin, branch, body):
    action = body["action"]
    if action == "journal_add":
        values = validate(body.get("item"))
        try:
            db.execute(
                """INSERT INTO counter_journal
                   (branch_id,employee_id,ref,kind,amount,fee,cost,discount,entered_at)
                   VALUES (%s,%s,%s,%s,%s,%s,%s,%s,UTC_TIMESTAMP()+INTERVAL 7 HOUR)""",
                (branch, employee, *values),
            )
        except pymysql.err.IntegrityError as exc:
            if exc.args[0] == 1062:
                raise SandboxError("duplicate") from None
            raise
        return {"recorded": True}
    if action == "journal_void":
        db.execute(
            """UPDATE counter_journal
               SET void_at=UTC_TIMESTAMP()+INTERVAL 7 HOUR,void_by=%s
               WHERE branch_id=%s AND ref=%s AND void_at IS NULL
               AND (employee_id=%s OR %s)""",
            (employee, branch, reference(body.get("ref")), employee, admin),
        )
        check(db.rowcount == 1, "forbidden")
        return {"voided": True}
    raise SandboxError("invalid_input")
