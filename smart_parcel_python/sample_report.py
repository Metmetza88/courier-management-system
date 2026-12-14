"""Export only validated numerical prices to the private offline preview."""
import base64
import json
import os
import subprocess
from pathlib import Path

import price_web
import shippop

os.environ["SHIPPOP_ENABLE_READONLY"] = "1"
os.environ["SHIPPOP_ENABLE_WRITES"] = "0"
try:
    batches = shippop.sandbox_prices([price_web.parcel_for(row) for row in price_web.SAMPLES])
    amounts = [[row[code] for code in shippop.PRICE_CHECK] for row in batches]
    encrypted = subprocess.run(
        ["openssl", "pkeyutl", "-encrypt", "-pubin", "-inkey",
         str(Path(__file__).with_name("sample-report.pem")),
         "-pkeyopt", "rsa_padding_mode:oaep", "-pkeyopt", "rsa_oaep_md:sha256"],
        input=json.dumps(amounts).encode(), capture_output=True, check=True,
    )
    print("PriceSamples", base64.b64encode(encrypted.stdout).decode("ascii"))
except Exception:
    raise SystemExit("Could not retrieve complete samples")
