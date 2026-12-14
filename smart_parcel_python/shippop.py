"""Sandbox-only read-only quote client; no booking or production calls."""
import os, json, urllib.request, urllib.error
from decimal import Decimal, InvalidOperation

BASE_URL = "https://mkpservice.shippop.dev/"
class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None

def status():
    configured = all(os.environ.get(k, "").strip() for k in ("SHIPPOP_API_KEY", "SHIPPOP_EMAIL"))
    return {"environment":"sandbox","base_url":BASE_URL,"secrets_configured":configured,
            "ready":False,"operations_enabled":[],"live_rates":False}

def quote(parcel, *, opener=None):
    if os.environ.get("SHIPPOP_ENABLE_READONLY") != "1":
        raise RuntimeError("Sandbox quote disabled")
    key = os.environ.get("SHIPPOP_API_KEY","").strip()
    if not key:
        raise RuntimeError("Missing sandbox credential")
    if not isinstance(parcel,dict):
        raise ValueError("Invalid parcel")
    req = urllib.request.Request(BASE_URL+"pricelist/", data=json.dumps(
        {"api_key":key,"data":{"0":{**parcel,"showall":1}}}).encode(),
        headers={"Content-Type":"application/json"}, method="POST")
    try:
        with (opener or urllib.request.build_opener(NoRedirect())).open(req, timeout=20) as response:
            raw = response.read(1048577)
        if len(raw)>1048576 or key.encode() in raw:
            raise ValueError()
        result=json.loads(raw)
        if result.get("status") is not True:
            raise ValueError()
        rows=result["data"][0] if isinstance(result["data"],list) else result["data"]["0"]
        rates=[]
        for code,row in rows.items():
            if row.get("available") is not True or row.get("courier_code") != code:
                continue
            cost=sum(Decimal(str(row.get(field,0))) for field in ("price","price_cod","price_cod_vat"))
            if not cost.is_finite() or cost<0:
                raise ValueError()
            rates.append({"courier_code":code,"cost_thb":str(cost),"source":"sandbox"})
        return rates
    except (OSError, ValueError, KeyError, TypeError, InvalidOperation, AttributeError):
        raise RuntimeError("Sandbox quote failed") from None
