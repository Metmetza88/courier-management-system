"""Private PHP-to-Python bridge. Bind only in a trusted runtime directory."""

import json
import os
import socketserver
import sys

import pymysql
from orders import dispatch
from shippop import SandboxError


def connect():
    return pymysql.connect(
        host=os.getenv("PARCEL_DB_HOST", "localhost"),
        unix_socket=os.getenv("PARCEL_DB_SOCKET"),
        user=os.environ["PARCEL_DB_USER"],
        password=os.getenv("PARCEL_DB_PASSWORD", ""),
        database=os.getenv("PARCEL_DB_NAME", "royal_express_db"),
        charset="utf8mb4",
        cursorclass=pymysql.cursors.DictCursor,
        autocommit=True,
        connect_timeout=5,
        read_timeout=10,
        write_timeout=10,
        init_command="SET time_zone='+07:00'",
    )


class Handler(socketserver.StreamRequestHandler):
    timeout = 10

    def handle(self):
        try:
            line = self.rfile.readline(32769)
            if not line.endswith(b"\n") or len(line) > 32768:
                raise SandboxError("invalid_input")
            req = json.loads(line)
            with connect() as conn, conn.cursor() as cursor:
                result = dispatch(cursor, req["employee_id"], req["email"], req["body"])
            response = {"ok": True, "data": result}
        except SandboxError as err:
            response = {"ok": False, "error": str(err)}
        except Exception as err:
            # Never log provider responses, SQL text or request data.
            print(type(err).__name__, file=sys.stderr)
            response = {"ok": False, "error": "internal"}
        self.wfile.write(json.dumps(response, default=str).encode() + b"\n")


if __name__ == "__main__":
    path = os.getenv("PARCEL_SOCKET", "/run/smart-parcel/backend.sock")
    os.umask(0o117)
    with socketserver.ThreadingUnixStreamServer(path, Handler) as server:
        try:
            server.serve_forever()
        finally:
            os.unlink(path)
