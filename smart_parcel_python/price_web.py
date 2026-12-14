"""Local SHIPPOP price comparison. The web interface has no shipment operations."""

import argparse
import json
import os
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import shippop
from check_sandbox import sample

UI = Path(__file__).with_name("pricelist_ui")
POSTCODES = json.loads((UI / "postcodes.json").read_text(encoding="utf8"))
SAMPLES = [
    dict(
        origin="10400",
        destination=postcode,
        start=0,
        end=0,
        grams=grams,
        width=width,
        length=length,
        height=height,
    )
    for postcode, grams, width, length, height in (
        ("10500", 1000, 15, 20, 10),
        ("50200", 500, 12, 17, 9),
        ("40000", 2000, 20, 30, 15),
        ("10500", 5000, 30, 40, 20),
    )
]


def parcel_for(fields):
    """Only accept indexes into the local address data and whole parcel units."""
    if not isinstance(fields, dict) or fields.keys() != SAMPLES[0].keys():
        raise ValueError
    parcel = sample()
    for side, field, area in [
        ("from", "origin", "start"),
        ("to", "destination", "end"),
    ]:
        postcode, index = fields[field], fields[area]
        if not isinstance(postcode, str) or postcode not in POSTCODES:
            raise ValueError
        if type(index) is not int or not 0 <= index < len(POSTCODES[postcode]):
            raise ValueError
        district, state, province = POSTCODES[postcode][index]
        parcel[side].update(
            district=district, state=state, province=province, postcode=postcode
        )
    for name in ("grams", "width", "length", "height"):
        value = fields[name]
        if type(value) is not int or not 1 <= value <= (
            50000 if name == "grams" else 200
        ):
            raise ValueError
        parcel["parcel"]["weight" if name == "grams" else name] = value
    return parcel


def configured():
    return all(os.environ.get(key, "").strip() for key in shippop.PRICE_SETTINGS)


def render(live, snapshots=None):
    """Bundle the same UI for localhost and for a standalone offline file."""

    def read(name):
        return (UI / name).read_text(encoding="utf8")

    config = json.dumps(
        dict(live=live, locations=POSTCODES, samples=SAMPLES, snapshots=snapshots),
        ensure_ascii=False,
        separators=(",", ":"),
    ).replace("<", "\\u003c")
    return (
        read("index.html")
        .replace("/* styles */", read("style.css"))
        .replace("/* application */", read("app.js"))
        .replace("/* config */", config)
        .replace("<!-- license -->", "<!--\n" + read("LICENSE-postcodes.txt") + "\n-->")
    ).encode("utf8")


class PriceHandler(BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass

    def reply(self, status, data=b"{}", content_type="application/json"):
        self.send_response(status)
        self.send_header("Content-Type", content_type + "; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header(
            "Content-Security-Policy",
            "default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; "
            "connect-src 'self'; img-src data:; base-uri 'none'; frame-ancestors 'none'; form-action 'none'",
        )
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def local_host(self):
        port = self.server.server_port
        return self.headers.get("Host") in (f"127.0.0.1:{port}", f"localhost:{port}")

    def do_GET(self):
        if not self.local_host() or self.path != "/":
            return self.reply(404)
        self.reply(200, self.server.page, "text/html")

    def do_POST(self):
        if not self.local_host() or self.path != "/api/pricelist":
            return self.reply(404)
        if self.headers.get("Origin") != "http://" + self.headers["Host"]:
            return self.reply(403)
        if self.headers.get_content_type() != "application/json":
            return self.reply(415)
        try:
            size = int(self.headers.get("Content-Length", "0"))
            if not 0 < size <= 2048:
                return self.reply(413)
            parcel = parcel_for(json.loads(self.rfile.read(size)))
        except (ValueError, RecursionError):
            return self.reply(400)
        if not configured():
            return self.reply(503)
        try:
            prices = shippop.sandbox_prices([parcel])[0]
        except Exception:
            return self.reply(502)
        self.reply(200, json.dumps(prices).encode())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=3000)
    parser.add_argument(
        "--refresh-samples",
        action="store_true",
        help="Fetch just the four example parcels from Sandbox and save locally",
    )
    parser.add_argument("--export", type=Path, help="Save the offline HTML preview")
    args = parser.parse_args()
    saved = UI.parent / "local-samples.json"
    os.environ["SHIPPOP_ENABLE_WRITES"] = "0"
    os.environ["SHIPPOP_ENABLE_READONLY"] = "1"
    if args.refresh_samples:
        try:
            prices = shippop.sandbox_prices([parcel_for(row) for row in SAMPLES])
        except Exception:
            raise SystemExit(
                "Sandbox samples unavailable. Check server configuration."
            ) from None
        snapshots = {
            "date": datetime.now(timezone(timedelta(hours=7))).date().isoformat(),
            "rows": [
                {"fields": fields, "rates": rates}
                for fields, rates in zip(SAMPLES, prices)
            ],
        }
        saved.write_text(json.dumps(snapshots), encoding="utf8")
    snapshots = (
        json.loads(saved.read_text(encoding="utf8")) if saved.is_file() else None
    )
    if args.export:
        args.export.write_bytes(render(False, snapshots))
        return
    with ThreadingHTTPServer(("127.0.0.1", args.port), PriceHandler) as server:
        server.page = render(True) if configured() else render(False, snapshots)
        print(f"Smart Parcel http://127.0.0.1:{server.server_port}", flush=True)
        server.serve_forever()


if __name__ == "__main__":
    main()
