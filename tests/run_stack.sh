#!/bin/sh
# A disposable fixture only. Require an empty test database and bind locally by default.
set -eu
: "${PARCEL_DB_HOST:?}" "${PARCEL_DB_PASSWORD:?}" "${PARCEL_DB_USER:?}"
export PARCEL_DB_NAME=sandboxtest PARCEL_ENABLE_JOURNAL=1 PARCEL_ENABLE_PARTNERS=1
unset PARCEL_DB_SOCKET
root=$(python3 tests/stack_fixture.py)
cd "$root"
php init.php
export PARCEL_SOCKET="$root/test.sock"
SHIPPOP_API_KEY="$(python3 -c 'import secrets;print(secrets.token_hex(16))')" \
  SHIPPOP_EMAIL=unit@example.invalid SHIPPOP_ENABLE_READONLY=1 SHIPPOP_ENABLE_WRITES=1 \
  python3 smart_parcel_python/backend.py &
worker=$!
trap 'kill "$worker" 2>/dev/null || true' EXIT
for i in 1 2 3 4 5; do [ ! -S "$PARCEL_SOCKET" ] || break; sleep 1; done
test -S "$PARCEL_SOCKET"
php -S "${TEST_BIND:-127.0.0.1:55237}"
