"""Private stdin/stdout bridge from the authenticated PHP controller, Sandbox only."""
import base64
import io
import json
import os
import re
import sys

import shippop
from check_sandbox import sample


def require(ok, reason="invalid_input"):
    if not ok:
        raise shippop.SandboxError(reason)


def parcel(data):
    # Only test contacts leave this process. Never relay arbitrary JSON or customer details.
    value = sample()
    for side in ("from", "to"):
        for field in ("district", "state", "province", "postcode"):
            part = data[side][field]
            require(isinstance(part, str))
            part = part.strip()
            pattern = r"[1-9][0-9]{4}" if field == "postcode" else r"[ก-๙A-Za-z0-9 .-]{1,80}"
            require(re.fullmatch(pattern, part))
            value[side][field] = part
    for field in ("weight", "width", "height", "length", "cod_amount"):
        n = data[field]
        maximum = {"weight": 100000, "cod_amount": 100000}.get(field, 300)
        require(type(n) is int and (0 if field == "cod_amount" else 1) <= n <= maximum)
        if field == "cod_amount":
            value[field] = n
        else:
            value["parcel"][field] = n
    return value


def satang(thb):
    return int(shippop._amount(thb) * 100)


def label_pdf(order):
    # Rebuild the page, discarding annotations and active document actions.
    from pypdf import PdfReader, PdfWriter, Transformation
    try:
        source = base64.b64decode(shippop.label(order)["pdf"], validate=True)
        doc = PdfReader(io.BytesIO(source), strict=True)
        require(not doc.is_encrypted and len(doc.pages) == 1, "invalid_pdf")
        # pypdf 7 disallows editing content on a reader-owned page.
        working = PdfWriter()
        page = working.add_page(doc.pages[0], excluded_keys=["/AA", "/Annots"])
        if page.rotation:
            page.transfer_rotation_to_content()
        box = page.cropbox
        width, height = float(box.width), float(box.height)
        require(1 <= width <= 2000 and 1 <= height <= 2000, "invalid_pdf")
        scale = min(288 / width, 420 / height)
        writer = PdfWriter()
        new = writer.add_blank_page(width=288, height=432)
        transform = (Transformation().translate(-float(box.left), -float(box.bottom))
                     .scale(scale).translate((288 - width * scale) / 2, 0))
        new.merge_transformed_page(page, transform)
        # Keep the Sandbox warning outside the carrier barcode area.
        from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject
        fonts = new["/Resources"].setdefault(NameObject("/Font"), DictionaryObject()).get_object()
        fonts[NameObject("/SandboxWarning")] = DictionaryObject({
            NameObject("/Type"): NameObject("/Font"), NameObject("/Subtype"): NameObject("/Type1"),
            NameObject("/BaseFont"): NameObject("/Helvetica-Bold")})
        stream = DecodedStreamObject()
        stream.set_data(new.get_contents().get_data() +
                        b"\nBT /SandboxWarning 9 Tf 1 0 0 rg 53 422 Td (SANDBOX - TEST ONLY - DO NOT SHIP) Tj ET")
        new.replace_contents(stream)
        result = io.BytesIO()
        writer.write(result)
        require(result.tell() <= 10 * 1024 * 1024, "invalid_pdf")
        return {"pdf": base64.b64encode(result.getvalue()).decode("ascii")}
    except shippop.SandboxError:
        raise
    except Exception:
        raise shippop.SandboxError("invalid_pdf") from None


def dispatch(data):
    action = data["action"]
    require(shippop.status()["secrets_configured"], "missing_secrets")
    require(os.environ.get("SHIPPOP_ENABLE_READONLY") == "1", "reads_disabled")
    if action == "member":
        return {"verified": shippop.member()}
    if action in ("quote", "book"):
        item = parcel(data["parcel"])
        if action == "book":
            require(os.environ.get("SHIPPOP_ENABLE_WRITES") == "1", "writes_disabled")
            require(re.fullmatch("[a-f0-9]{32}", data["id"]))
            require(data["courier_code"] in shippop.TARGETS, "unsupported")
        # A fresh price and a verified member are required before a write.
        shippop.member()
        rows = shippop.services(item)
        if action == "quote":
            return {"rates": [
                {"code": row["courier_code"], "available": row["available"],
                 "supported": row["courier_code"] in shippop.TARGETS,
                 "cost": satang(row["cost_thb"]) if row["available"] else None}
                for row in rows
            ]}
        require(any(row["available"] and row["courier_code"] == data["courier_code"]
                    and satang(row["cost_thb"]) == data["cost"] for row in rows), "price_changed")
        result = shippop.book(item, data["courier_code"], data["id"])
        result["cost"] = satang(result.pop("cost_thb"))
        return result
    order = data["order"]  # Only server-selected fields from a branch-scoped query.
    require(order["courier_code"] in shippop.TARGETS, "unsupported")
    require(re.fullmatch(r"[1-9][0-9]{0,19}", order["purchase_id"]))
    shippop._identifier(order["tracking_code"])
    if action == "confirm":
        require(os.environ.get("SHIPPOP_ENABLE_WRITES") == "1", "writes_disabled")
        shippop.member()
        return shippop.confirm(order)
    if action == "label":
        return label_pdf(order)
    if action == "track":
        result = shippop.track(order)
        number = result.get("courier_tracking_code")
        require(not number or not order["courier_tracking_code"] or
                number == order["courier_tracking_code"], "tracking_mismatch")
        return {"order_status": result["order_status"]}
    if action == "purchase":
        return shippop.purchase(order)
    raise shippop.SandboxError("unsupported")


def main():
    try:
        data = json.loads(sys.stdin.buffer.read(16385))
        result = {"ok": True, "data": dispatch(data)}
    except shippop.SandboxError as exc:
        result = {"ok": False, "error": str(exc)}
    except (TypeError, ValueError, KeyError):
        result = {"ok": False, "error": "invalid_input"}
    except Exception:
        result = {"ok": False, "error": "service_unavailable"}
    print(json.dumps(result, ensure_ascii=True))


if __name__ == "__main__":
    main()
