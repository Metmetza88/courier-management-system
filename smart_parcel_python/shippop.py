"""SHIPPOP domestic Sandbox. Only return validated fields, never provider errors."""

import base64
import http.client
import json
import os
import re
import secrets
import urllib.error
import urllib.request
from decimal import Decimal

BASE_URL = "https://mkpservice.shippop.dev/"
PRICE_CHECK = {"JNTP": "J&T", "FLE": "Flash", "EMST": "Thailand Post EMS"}
TARGETS = {"JNTP", "JNTD", "JNT", "FLE", "FLEDS", "EMST", "THP"}


class SandboxError(RuntimeError):
    """Fixed, non-sensitive error codes safe for the PHP bridge."""


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def status():
    try:
        _api_key()
        _sandbox_url()
        _secret("SHIPPOP_EMAIL")
        configured = True
    except SandboxError:
        configured = False
    return {
        "environment": "sandbox",
        "secrets_configured": configured,
        "ready": False,
        "operations_enabled": [],
        "live_rates": False,
    }


def _secret(name):
    value = os.environ.get(name, "").strip()
    if not value:
        raise SandboxError("missing_secrets")
    return value


def _api_key():
    return os.environ.get("SHIPPOP_SANDBOX_API_KEY", "").strip() or _secret(
        "SHIPPOP_API_KEY"
    )


def _sandbox_url():
    url = os.environ.get("SHIPPOP_BASE_URL", BASE_URL).strip()
    if url not in (BASE_URL, BASE_URL.rstrip("/")):
        raise SandboxError("invalid_sandbox_url")
    return BASE_URL


def _check(condition):
    if not condition:
        raise SandboxError("invalid_response")


def _identifier(value):
    _check(isinstance(value, str) and re.fullmatch(r"[A-Za-z0-9_-]{1,100}", value))
    return value


def _amount(value):
    _check(re.fullmatch(r"[0-9]{1,7}(?:\.[0-9]{1,2})?", str(value)))
    return Decimal(str(value))


def _single(rows):
    _check(isinstance(rows, (list, dict)) and len(rows) == 1)
    item = rows[0] if isinstance(rows, list) else rows.get("0")
    _check(isinstance(item, dict))
    return item


def _send(req, sensitive, opener=None, limit=1048576):
    try:
        with (opener or urllib.request.build_opener(NoRedirect())).open(
            req, timeout=60 if req.full_url == BASE_URL + "confirm/" else 20
        ) as response:
            raw = response.read(limit + 1)
        _check(len(raw) <= limit)
        result = json.loads(raw, parse_float=Decimal)
        _check(isinstance(result, dict))
        # Also check escaped JSON strings after decoding.
        decoded = json.dumps(result, ensure_ascii=False, default=str)
        _check(all(s not in decoded for s in sensitive))
        return result
    except urllib.error.HTTPError as exc:
        kind = (
            {"application/json": "json", "text/html": "html"}.get(
                exc.headers.get_content_type(), "other"
            )
            if exc.headers
            else "other"
        )
        exc.close()
        raise SandboxError(f"http_{exc.code}_{kind}") from None
    except (OSError, http.client.HTTPException):
        raise SandboxError("transport") from None
    except (ValueError, RecursionError, ArithmeticError):
        raise SandboxError("invalid_response") from None


def _post(path, fields, opener=None):
    if path in ("booking", "confirm"):
        if os.environ.get("SHIPPOP_ENABLE_WRITES") != "1":
            raise SandboxError("writes_disabled")
    elif os.environ.get("SHIPPOP_ENABLE_READONLY") != "1":
        raise SandboxError("reads_disabled")
    key = _api_key()
    if path != "tracking":
        fields = {**fields, "api_key": key}
    if path in ("confirm", "tracking_purchase"):
        boundary = secrets.token_hex(24)
        content_type = "multipart/form-data; boundary=" + boundary
        body = (
            "".join(
                f'--{boundary}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'
                for k, v in fields.items()
            )
            + f"--{boundary}--\r\n"
        ).encode()
    else:
        content_type = "application/json"
        body = json.dumps(fields).encode()
    req = urllib.request.Request(
        _sandbox_url() + path + "/",
        data=body,
        headers={
            "Content-Type": content_type,
            "Accept": "application/json",
            "User-Agent": "CHAYLUEKLAB-Smart-Parcel-Pro/1.0 (Sandbox)",
        },
    )
    result = _send(req, [key], opener, 12 * 1024 * 1024 if path == "label" else 1048576)
    if result.get("status") is False:
        if "invalid api key" in str(result.get("message", "")).lower():
            raise SandboxError("invalid_key")
        raise SandboxError("rejected")
    _check(result.get("status") is True)
    return result


def member():
    email = _secret("SHIPPOP_EMAIL")
    result = _post("member", {"email": email})
    data = result.get("data")
    _check(isinstance(data, dict) and isinstance(data.get("information"), dict))
    _check(data["information"].get("email") == email)
    return True


def services(parcel, *, opener=None):
    if not isinstance(parcel, dict):
        raise ValueError("Invalid parcel")
    result = _post("pricelist", {"data": {"0": {**parcel, "showall": 1}}}, opener)
    if result.get("data") in ([[]], {"0": []}):
        return []
    return _rates(_single(result.get("data")))


PRICE_SETTINGS = (
    "SHIPPOP_SANDBOX_API_KEY",
    "SHIPPOP_BASE_URL",
    "SHIPPOP_MARKET_ID",
    "SHIPPOP_EMAIL",
)


def check_pricelist(parcel):
    return {
        code: price is not None for code, price in sandbox_prices([parcel])[0].items()
    }


def sandbox_prices(parcels):
    """Quote only the three named carriers. Return decimal strings or None per sample."""
    for name in PRICE_SETTINGS:
        _secret(name)
    data = {}
    for parcel in parcels:
        for code in PRICE_CHECK:
            data[str(len(data))] = {**parcel, "courier_code": code, "showall": 0}
    rows = _post("pricelist", {"data": data}).get("data")
    if isinstance(rows, list):
        rows = {str(i): row for i, row in enumerate(rows)}
    _check(isinstance(rows, dict) and rows.keys() == data.keys())
    prices = [dict.fromkeys(PRICE_CHECK) for _ in parcels]
    for index, item in data.items():
        code = item["courier_code"]
        row = rows[index]
        _check(isinstance(row, dict) or row == [])
        if code not in row:
            continue
        rates = _rates({code: row[code]})
        _check(len(rates) == 1)
        if rates[0]["available"]:
            prices[int(index) // len(PRICE_CHECK)][code] = rates[0]["cost_thb"]
    return prices


def _rates(rows):
    rates = []
    for code, row in rows.items():
        if (
            not isinstance(row, dict)
            or not isinstance(row.get("available"), bool)
            or row.get("courier_code") != code
        ):
            continue
        if not row["available"]:
            rates.append(
                {
                    "courier_code": _identifier(code),
                    "available": False,
                    "courier_name": str(row.get("courier_name") or code)[:100],
                }
            )
            continue
        # price already includes fuel and area surcharges per section 2.1.
        cost = (
            _amount(row.get("price"))
            + _amount(row.get("price_cod", 0))
            + _amount(row.get("price_cod_vat", 0))
        )
        rates.append(
            {
                "courier_code": _identifier(code),
                "cost_thb": str(cost),
                "source": "sandbox",
                "available": True,
                "courier_name": str(row.get("courier_name") or code)[:100],
                "eta": str(row.get("estimate_time") or "")[:100],
            }
        )
    return sorted(rates, key=lambda r: Decimal(r.get("cost_thb", "Infinity")))


def quote(parcel, *, opener=None):
    return [r for r in services(parcel, opener=opener) if r["available"]]


def book(parcel, code, reference):
    if code not in TARGETS:
        raise SandboxError("unsupported")
    item = {**parcel, "courier_code": code, "meta": {"ref_no_1": reference}}
    result = _post(
        "booking",
        {"email": _secret("SHIPPOP_EMAIL"), "data": [item]},
    )
    row = _single(result.get("data"))
    if row.get("status") is False:
        raise SandboxError("rejected")
    purchase = str(result.get("purchase_id"))
    _check(
        row.get("status") is True
        and row.get("courier_code") == code
        and re.fullmatch("[1-9][0-9]{0,19}", purchase)
    )
    cost = (
        _amount(result.get("total_price"))
        + _amount(result.get("total_cod_charge", 0))
        + _amount(result.get("total_cod_charge_vat", 0))
    )
    return {
        "purchase_id": purchase,
        "tracking_code": _identifier(row.get("tracking_code")),
        "cost_thb": str(cost),
        "prepaid": bool(result.get("payment_url")),
    }


def _match(row, order):
    _check(
        row.get("courier_code") == order["courier_code"]
        and row.get("tracking_code") == order["tracking_code"]
    )


def confirm(order):
    result = _post("confirm", {"purchase_id": order["purchase_id"]})
    row = _single(result.get("result"))
    _match(row, order)
    if row.get("status") is False:
        raise SandboxError("courier_rejected")
    _check(row.get("status") is True)
    return {"courier_tracking_code": _identifier(row.get("courier_tracking_code"))}


def track(order):
    result = _post("tracking", {"tracking_code": order["tracking_code"]})
    _match(result, order)
    number = result.get("courier_tracking_code")
    return {
        "order_status": _identifier(result.get("order_status")),
        "courier_tracking_code": _identifier(number) if number else None,
    }


def label(order):
    result = _post(
        "label",
        {
            "purchase_id": order["purchase_id"],
            "tracking_code": order["tracking_code"],
            "size": "sticker4x6",
            "type": "pdf",
            "schema": "https",
        },
    )
    try:
        pdf = base64.b64decode(result.get("pdf", ""), validate=True)
    except (ValueError, TypeError):
        raise SandboxError("invalid_response") from None
    _check(
        pdf.startswith(b"%PDF-")
        and b"%%EOF" in pdf[-1024:]
        and _api_key().encode() not in pdf
    )
    return {"pdf": result["pdf"]}


def purchase(order):
    result = _post(
        "tracking_purchase",
        {"purchase_id": order["purchase_id"], "email": _secret("SHIPPOP_EMAIL")},
    )
    _check(str(result.get("purchase_id")) == order["purchase_id"])
    row = _single(result.get("data"))
    _match(row, order)
    state = result.get("purchase_status")
    _check(state in ("paid", "unpaid", "cancel"))
    number = row.get("courier_tracking_code")
    return {
        "purchase_status": state,
        "courier_tracking_code": _identifier(number) if number else None,
    }
