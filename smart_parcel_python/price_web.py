"""Local SHIPPOP price comparison. The web interface has no shipment operations."""

import argparse
import json
import os
import sys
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
