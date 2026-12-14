"""Local offline POS preview. Never uses live credentials or network APIs."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
from skill_ops import tracking, pricing, address, analytics

def dispatch(action, data):
    if action == "tracking":
        return tracking(data["number"], lambda n: {"status":"demo_in_transit"} if n=="DEMO123" else {}, True)
    if action == "pricing":
        return pricing({}, lambda p: [{"courier":"Flash (demo)","cost_thb":"35"},{"courier":"J&T (demo)","cost_thb":"39"},{"courier":"ไปรษณีย์ไทย (demo)","cost_thb":"45"}])
    if action == "address":
        return address(data["text"])
    if action == "analytics":
        return analytics([{"id":"DEMO123","status":"overdue","cod_due":"100","revenue":"50","cost":"35"}],True)
    raise ValueError("Unknown action")

class Handler(BaseHTTPRequestHandler):
    def send(self, code, body, mime):
        self.send_response(code)
        self.send_header("Content-Type",mime)
        self.send_header("Content-Length",str(len(body)))
        self.send_header("Cache-Control","no-store")
        self.end_headers()
        self.wfile.write(body)
    def do_GET(self):
        if self.path != "/":
            return self.send(404,b"Not found","text/plain")
        self.send(200,Path(__file__).with_name("pos.html").read_bytes(),"text/html; charset=utf-8")
    def do_POST(self):
        try:
            size=int(self.headers.get("Content-Length","0"))
            if not 0<size<=65536 or not self.path.startswith("/api/"):
                raise ValueError()
            result=dispatch(self.path[5:],json.loads(self.rfile.read(size)))
            self.send(200,json.dumps({"mode":"OFFLINE DEMO","result":result},ensure_ascii=False).encode(),"application/json; charset=utf-8")
        except (ValueError,KeyError,TypeError):
            self.send(400,b'{"error":"Invalid demo request"}',"application/json")
    def log_message(self,*args):
        pass

if __name__=="__main__":
    ThreadingHTTPServer(("127.0.0.1",8765),Handler).serve_forever()
