import re
from decimal import Decimal
from datetime import datetime, timezone
import subprocess
import shippop

def tracking(number, lookup, authorized=False):
    if not authorized:
        raise PermissionError("Ownership required")
    if not isinstance(number, str) or not re.fullmatch(r"[A-Za-z0-9-]{5,64}", number):
        raise ValueError("Invalid tracking number")
    row = lookup(number)
    if not isinstance(row, dict) or not row.get("status"):
        raise ValueError("No verified status")
    return {"tracking": number, "status": row["status"], "updated_at": row.get("updated_at")}

def pricing(parcel, quote=shippop.quote):
    return sorted(quote(parcel), key=lambda r: money(r["cost_thb"]))

def address(text):
    if not isinstance(text, str) or len(text) > 100000:
        raise ValueError("Invalid OCR text")
    text = text.translate(str.maketrans("๐๑๒๓๔๕๖๗๘๙", "0123456789"))
    phones = re.findall(r"(?<!\d)0\d{9}(?!\d)", text)
    zips = re.findall(r"(?<!\d)\d{5}(?!\d)", text)
    name = re.search(r"(?m)^(?:ชื่อ|ผู้รับ)\s*[:：]?\s*(.+)$", text)
    return {"name": name.group(1).strip() if name else None, "phone": phones[0] if len(phones)==1 else None, "postal_code": zips[0] if len(zips)==1 else None, "raw_text": text, "requires_review": True}

def ocr(path):
    result = subprocess.run(["tesseract", str(path), "stdout", "-l", "tha+eng"], capture_output=True, timeout=30, check=True)
    return address(result.stdout.decode("utf-8"))

def money(value):
    try:
        n = Decimal(str(value))
    except (ArithmeticError, ValueError, TypeError):
        raise ValueError("Invalid amount") from None
    if not n.is_finite() or n < 0:
        raise ValueError("Invalid amount")
    return n

def analytics(rows, authorized=False):
    if not authorized:
        raise PermissionError("Admin required")
    seen = set()
    outstanding = Decimal(0)
    profit = Decimal(0)
    unknown = 0
    alerts = []
    for row in rows:
        ident = row["id"]
        if ident in seen:
            raise ValueError("Duplicate order")
        seen.add(ident)
        if row.get("status") in ("returned", "overdue"):
            alerts.append({"id": ident, "type": row["status"]})
        if row.get("cod_due") is None or row.get("revenue") is None or row.get("cost") is None:
            unknown += 1
        if row.get("cod_due") is not None:
            outstanding += money(row["cod_due"])
        if row.get("revenue") is not None and row.get("cost") is not None:
            profit += money(row["revenue"]) - money(row["cost"])
    return {"known_cod_due": str(outstanding), "known_profit": str(profit), "incomplete_orders": unknown, "alerts": alerts}
