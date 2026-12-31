# CHAYLUEKLAB Smart Parcel Pro · Thailand Sandbox B-3703

The [domestic API](https://documenter.getpostman.com/view/10021496/Tzz8qwkE) is fixed to
`https://mkpservice.shippop.dev/`. B-3703 is the requested market label. The API verifies the key
and member email and does not independently attest to this market number. There is no production switch.

## Installation on an isolated Linux test host

1. Use a disposable copy of the legacy database. Apply `Database/shippop_sandbox.sql` once after the
   original schema. Do not reimport the legacy dump on a working database. Existing requests, prices
   and branches stay in place. A partner or franchise schema was not present in the supplied dump.
2. Use Python 3.10+ and install `python3 -m pip install -r smart_parcel_python/requirements.txt` in a
   virtual environment. The worker needs SELECT on employee and branch, SELECT/INSERT/DELETE on
   shippop_quotes and SELECT/INSERT/UPDATE on shippop_orders. Set PARCEL_DB_USER, PARCEL_DB_PASSWORD,
   PARCEL_DB_HOST or PARCEL_DB_SOCKET and, if needed, PARCEL_DB_NAME (default royal_express_db).
   Use the same database as the existing PHP site.
3. Inject SHIPPOP_SANDBOX_API_KEY and SHIPPOP_EMAIL into the Python worker via the host's secrets manager.
   Existing installations can keep SHIPPOP_API_KEY for their Sandbox key. If both exist, the
   Sandbox-specific key takes precedence. A rejection never triggers a second key attempt.
   Leave SHIPPOP_BASE_URL unset or use only the pinned Sandbox URL above with or without a trailing slash.
   Key presence enables price configuration checks only. It does not verify the account.
   GitHub Actions secrets are scoped to Actions. Never copy them to a file in this repository, PHP,
   command arguments, browser code or logs. Set SHIPPOP_ENABLE_READONLY=1. Keep SHIPPOP_ENABLE_WRITES
   unset until booking tests are intended. Setting it to 1 allows Sandbox booking and confirmation.
4. Create /run/smart-parcel owned by the worker, group shared only with the trusted PHP service,
   mode 2750. Start `python3 smart_parcel_python/backend.py` under that worker account. The Unix socket
   is the trusted boundary for PHP sessions, with no public TCP listener. Use the same PARCEL_SOCKET path
   on both services to override /run/smart-parcel/backend.sock. On service shutdown stop the worker
   before removing a stale socket. Allow at least 120 seconds upstream for confirmation and readback.
5. Re-login as an active employee in PHP with mysqli/mysqlnd. Open **Admin → Smart Parcel Pro**.
   Staff see their assigned active branch, and the legacy admin account can choose any active branch.
   Use test data only. Keep the legacy application off public networks. Its sample credentials, legacy
   password storage and unrelated SQL handlers require independent hardening before real deployment.
   Deny web access to Database, smart_parcel_python, .git and non-public config files.

## Read-only Sandbox price check

With Sandbox secrets supplied to the process, `python3 smart_parcel_python/check_sandbox.py --prices-only`
makes one POST to `/pricelist/` for a synthetic 1 kg parcel from 10400 to 10500.
The check reports availability only for JNTP, JNTD, FLE, EMST and SPX and succeeds when at least
one returns an available, validated rate. `no_validated_rate` means an entry was absent or unusable.
It cannot establish carrier permissions on other routes. This mode never requests membership,
uses an email address, creates an order or authorizes a charge.

The manual GitHub Actions input `prices_only` defaults to true. Clearing it runs the existing
member and direct J&T checks as well. Manual dispatch requires this workflow on the default branch.
Pushing changes to the branch for PR #3 does not trigger a carrier request.

## Operating rules

- One domestic box, grams and cm, test contacts only. No COD, payment, pickup or crossborder calls
  from this page. Show all returned carrier codes. Offer booking only for supported services with
  available=true. Missing J&T rates on one route do not establish account-wide exclusion.
- Quotes expire after 15 minutes. A digest binds the package and route to the staff member and branch.
  The server checks the account and rate again before reserving a unique reference. A booking timeout
  leaves booking_unknown. Reconcile by reference with SHIPPOP support before making another booking.
- Confirmation requires explicit approval of the booked cost. A timeout or missing carrier number
  triggers one tracking_purchase check. A paid purchase can await its carrier number. Unpaid returns
  to manual confirmation. An unknown result requires a readback. Never replay a write automatically.
  Tracking uses the saved SHIPPOP code. PDF labels are confined to confirmed orders with a Sandbox
  mark on a 288 × 432 point page. Re-fetch PDFs on demand, never store them in the public directory.
- THB amounts use DECIMAL. Net revenue equals shipping sale plus service fee less discount.
  Profit subtracts booked cost. The dashboard covers confirmed Sandbox orders across active branches,
  including those awaiting a carrier number. It excludes legacy records and does not reconcile later
  carrier adjustments, refunds or tax. The list shows the latest 100 orders.
- Rollback by disabling writes, stopping the worker and reverting the interface changes.
  Retain the separate tables for reconciliation.

## Tests

Run `python3 -m unittest discover -s smart_parcel_python -v` for fixtures. For all integration tests,
import the two SQL files into a disposable database named parcel_integration_test and set
PARCEL_DB_NAME to that exact name along with the connection variables above. The database tests clear
the two Sandbox tables in that test database. The offline CI job needs no SHIPPOP credentials.

Run `python3 smart_parcel_python/check_sandbox.py` only with the two injected Sandbox secrets for
read-only membership and price checks. The existing read-only workflow also runs these checks on
its designated branch. The permanent CI workflows do not submit bookings, confirmations,
pickup requests or payments. See [verified Sandbox results](../TEST-REPORT.md) for the two
one-time Dev orders and limits of those tests.

Use the **ตรวจสอบบัญชี Sandbox** button to verify membership. It is separate from the local
configuration indicator. **ใช้ตัวอย่าง 10400 → 10500 · 1 กก.** fills a domestic test route.
It does not send a request until you check prices. Confirm the booked cost before confirmation.
Only use the returned tracking numbers in Sandbox.

The browser test in `tests/branch_browser.py` additionally uses a temporary web root with a
mocked SHIPPOP transport, a real worker socket and an empty database named `sandboxtest`.
See the isolated runner setup in `.github/workflows/parcel-ledger.yml`. Never use the shop
database for that workflow or serve the fixture to customers.

## เรียกรับพัสดุผ่าน LINE OA

[วิธีรัน Python 3.11, SQLite, LIFF และหลังบ้าน](pickup/README.md)
