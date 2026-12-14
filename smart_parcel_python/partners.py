"""Branch-scoped manual franchise accounts. No payment provider, credentials or transfers."""
from contextlib import contextmanager
import os

import pymysql

from shippop import SandboxError


def enabled():
    return os.getenv("PARCEL_ENABLE_PARTNERS") == "1"


def require(ok, error="invalid_input"):
    if not ok:
        raise SandboxError(error)


def rate(value):
    require(type(value) is int and 0 <= value <= 10000)
    return value


def share(amount, bp):
    """The supplied Express rule rounds half up, per positive item, in satang."""
    return (max(amount, 0) * rate(bp) + 5000) // 10000


@contextmanager
def locked(db, branch, referrer=None):
    # Same lock order for activation, settlement, rate changes and journal updates.
    conn = db.connection
    conn.begin()
    try:
        for key in sorted({branch, referrer} - {None}):
            db.execute("""SELECT branch_id FROM branch
                          WHERE branch_id=%s AND is_deleted=0 FOR UPDATE""", (key,))
            require(db.fetchone(), "forbidden")
        yield
        conn.commit()
    except Exception:
        conn.rollback()
        raise


def current_rate(db, branch):
    db.execute("""SELECT system_bp FROM counter_partner_events
                  WHERE branch_id=%s AND system_bp IS NOT NULL ORDER BY event_id DESC LIMIT 1""",
               (branch,))
    result = db.fetchone()
    return result["system_bp"] if result else 0


def snapshot(db, branch, item, accepted_bp):
    bp = current_rate(db, branch)
    require(rate(accepted_bp) == bp, "rate_changed")
    profit = item["amount"] + item["fee"] - item["discount"] - item["cost"]
    db.execute("""INSERT INTO counter_parcel_shares(branch_id,ref,system_bp,system_fee)
                  VALUES (%s,%s,%s,%s)""", (branch, item["ref"], bp, share(profit, bp)))


def account(db, branch, admin):
    db.execute("""SELECT package_name,amount FROM counter_partner_events
                  WHERE activated_branch=%s""", (branch,))
    package = db.fetchone()
    db.execute("""SELECT COALESCE(SUM(s.system_fee),0) AS accrued FROM counter_parcel_shares s
                  JOIN counter_journal j USING(branch_id,ref)
                  WHERE s.branch_id=%s AND j.void_at IS NULL""", (branch,))
    accrued = int(db.fetchone()["accrued"])
    db.execute("""SELECT COALESCE(SUM(referral_fee),0) AS earned FROM counter_partner_events
                  WHERE referrer_id=%s AND event_type='activate'""", (branch,))
    earned = int(db.fetchone()["earned"])
    db.execute("""SELECT event_type,SUM(amount) AS total FROM counter_partner_events
                  WHERE branch_id=%s AND event_type IN ('collection','payout')
                  GROUP BY event_type""", (branch,))
    totals = {r["event_type"]: int(r["total"]) for r in db.fetchall()}
    result = dict(package=package, system_bp=current_rate(db, branch), accrued=accrued,
                  earned=earned, due=accrued-totals.get("collection", 0),
                  payable=earned-totals.get("payout", 0), admin=admin)
    if admin:
        db.execute("""SELECT ref,event_type,amount,system_bp,referral_fee,referrer_id,
                             referral_bp,entered_at,employee_id
                      FROM counter_partner_events WHERE branch_id=%s
                      ORDER BY event_id DESC LIMIT 30""", (branch,))
        result["history"] = db.fetchall()
    return result


def dispatch(db, employee, admin, branch, body, reference):
    require(enabled(), "journal_disabled")
    if body["action"] == "journal_partner":
        with locked(db, branch):
            return account(db, branch, admin)
    require(admin, "forbidden")
    event = body.get("event")
    require(isinstance(event, dict))
    ref = reference(event.get("ref"))
    kind = event.get("type")
    fields = {"activate": {"amount", "package", "referrer_id", "referral_bp", "system_bp"},
              "rate": {"system_bp"}, "collection": {"amount"}, "payout": {"amount"}}
    require(isinstance(kind, str) and kind in fields and set(event) == fields[kind] | {"ref", "type"})
    referrer = event.get("referrer_id")
    require(referrer is None or (type(referrer) is int and referrer > 0 and referrer != branch))
    amount = event.get("amount", 0)
    require(type(amount) is int and 0 <= amount < 1_000_000_000)
    bp = rate(event["system_bp"]) if "system_bp" in event else None
    reward, referral_bp = 0, None
    with locked(db, branch, referrer):
        state = account(db, branch, True)
        if kind == "activate":
            require(not state["package"], "already_active")
            require(event["package"] in ("software", "franchise") and amount > 0)
            referral_bp = rate(event["referral_bp"])
            if referrer is not None:
                db.execute("SELECT event_id FROM counter_partner_events WHERE activated_branch=%s",
                           (referrer,))
                require(db.fetchone(), "inactive_referrer")
                reward = share(amount, referral_bp)
            else:
                require(referral_bp == 0)
        else:
            require(state["package"], "not_active")
            if kind == "rate":
                require(bp != state["system_bp"], "unchanged")
            else:
                limit = state["due" if kind == "collection" else "payable"]
                require(0 < amount <= limit, "over_balance")
        try:
            db.execute("""INSERT INTO counter_partner_events
                (branch_id,employee_id,ref,event_type,package_name,amount,system_bp,referrer_id,
                 referral_bp,referral_fee,entered_at)
                VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,UTC_TIMESTAMP()+INTERVAL 7 HOUR)""",
                (branch, employee, ref, kind, event.get("package"), amount, bp, referrer,
                 referral_bp, reward))
        except pymysql.err.IntegrityError as exc:
            if exc.args[0] == 1062:
                raise SandboxError("duplicate") from None
            raise
        return {"recorded": True}
