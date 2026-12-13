# v1.0.0 draft
Run python3 -m unittest discover -s smart_parcel_python -p 'test_*.py' -v.
Existing sandbox quote client is opt-in. No live credentials or booking calls in tests.
Tracking requires an authorized lookup adapter; analytics requires verified order records. OCR requires local Tesseract with Thai language data. PHP session authorization and database mapping are not yet integrated. No notification delivery or release publication yet.

## SHIPPOP Sandbox price check

The manual `shippop-pricelist.yml` workflow replaces the push-triggered account check.
GitHub requires the workflow file on the default branch before it can be dispatched.
The job uses the existing repository Secrets `SHIPPOP_SANDBOX_API_KEY`,
`SHIPPOP_BASE_URL`, `SHIPPOP_MARKET_ID` and `SHIPPOP_EMAIL`. It stops before
network access if any is blank or the URL differs from the fixed Sandbox origin
(optional trailing slash). The Python client still accepts `SHIPPOP_API_KEY`
for legacy callers. The manual check requires the sandbox-specific key.

Following [section 2.1](parcel/endpoints.md), only the key and three synthetic
parcels are sent in one POST to `/pricelist/`. Market ID and email are checked
locally for presence only. Each parcel uses the same 1 kg route from 10400 to
10500 with one courier code (JNTP, FLE or EMST). The check succeeds only when
all three have a valid available rate. Logs contain availability or a fixed
error category. No membership check, booking or confirmation is performed.

### Trial branch runs

- [Three-carrier sandbox price check](https://github.com/Metmetza88/courier-management-system/actions/runs/49172920801) — choose **Re-run all jobs** with GitHub write access to repeat the same scoped check while GitHub allows reruns. This uses the original trial commit. Flash and Thailand Post EMS returned rates on the first run. J&T did not, so the all-three requirement failed.
- [J&T-only follow-up](https://github.com/Metmetza88/courier-management-system/actions/runs/49173045305) — neither JNTP nor JNTD returned available rates from 10400 to 10500 (500 g and 1 kg), 50200 or 40000 (1 kg). These samples cannot establish account eligibility or service coverage elsewhere.

The temporary push trigger has been removed. Neither check requests a shipment.
