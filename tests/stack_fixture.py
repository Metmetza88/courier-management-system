"""Build a disposable web root from the existing PHP code. No partner network calls."""
from pathlib import Path
import re
import shutil
import tempfile

src = Path.cwd()
root = Path(tempfile.mkdtemp(prefix="counter-"))
for d in ("Admin/assets/css", "Admin/assets/js", "server/inc", "smart_parcel_python"):
    (root / d).mkdir(parents=True,exist_ok=True)
for pattern in ("server/inc/*.php", "server/*.php", "Admin/smart_parcel.php", "Admin/assets/js/parcel.js", "Admin/assets/css/parcel.css", "smart_parcel_python/*.py"):
    for file in src.glob(pattern):
        shutil.copy(file, root / file.relative_to(src))

shutil.copytree(src / "parcel/public", root / "parcel/public")
shutil.copy(src / "Admin/journal.php", root / "Admin")

# Only load DDL for a new disposable database. Refuse an existing schema.
ddl = (src / "Database/royal_express_db.sql").read_text()
statements = re.findall(r"(?ms)^(?:CREATE TABLE|ALTER TABLE) .*?;", ddl)
assert len([s for s in statements if s.startswith("CREATE TABLE")]) == 9
assert all("INSERT INTO" not in s for s in statements)
(root / "schema.sql").write_text("\n".join(statements) + "\n" +
    (src / "Database/shippop_sandbox.sql").read_text() +
    (src / "Database/counter_journal.sql").read_text() +
    (src / "Database/counter_partners.sql").read_text() + """
INSERT INTO branch VALUES(101,'North',0),(202,'South',0),(303,'Inactive',1);
INSERT INTO employee (emp_id,name,email,phone,nic,address,gender,password,is_deleted,branch_id)
VALUES (101,'A','north@test.invalid','','','',1,'test-login',0,101),
       (202,'B','south@test.invalid','','','',1,'test-login',0,202),
       (303,'C','admin','','','',1,'test-login',0,0),
       (505,'E','team@test.invalid','','','',1,'test-login',0,101),
       (404,'D','off@test.invalid','','','',1,'test-login',1,101);
INSERT INTO customer (customer_id,name,email,phone,nic,address,gender,password,is_deleted)
VALUES (1,'Customer','customer@test.invalid','','','',1,'test-login',0);
""")
(root / "server/inc/connection.php").write_text("""<?php
$con = new mysqli(getenv('PARCEL_DB_HOST'), getenv('PARCEL_DB_USER'), getenv('PARCEL_DB_PASSWORD'), 'sandboxtest');
""")
(root / "init.php").write_text("""<?php
mysqli_report(MYSQLI_REPORT_ERROR | MYSQLI_REPORT_STRICT);
require 'server/inc/connection.php';
if ($con->query('SHOW TABLES')->num_rows !== 0) exit(2);
$con->multi_query(file_get_contents('schema.sql'));
while ($con->more_results()) $con->next_result();
""")
# Replace the transport in the temporary copy only. Any unhandled operation fails.
client = root / "smart_parcel_python/shippop.py"
with client.open("a") as f:
    f.write('''

def _send(req, sensitive, *args):
    require_url = req.full_url.startswith("https://mkpservice.shippop.dev/")
    assert require_url
    operation = req.full_url.split("/")[-2]
    if operation == "member":
        return {"status":True,"data":{"information":{"email":os.environ["SHIPPOP_EMAIL"]}}}
    if operation == "pricelist":
        return {"status":True,"data":[{"FLE":{"courier_code":"FLE","available":True,"price":40.50}}]}
    row = {"status":True, "courier_code":"FLE","tracking_code":"FIXTURE_ONLY","courier_tracking_code":"TEST_ONLY"}
    if operation == "booking":
        if json.loads(req.data)["data"][0]["parcel"]["weight"] == 999:
            raise SandboxError("transport")
        return {"status":True,"data":[row],"purchase_id":123,"total_price":"40.50"}
    if operation == "confirm":
        return {"status":True,"result":[row]}
    if operation == "tracking":
        return dict(row,order_status="shipping")
    if operation == "label":
        import io
        from pypdf import PdfWriter
        pdf = PdfWriter()
        pdf.add_blank_page(width=288, height=432)
        out = io.BytesIO()
        pdf.write(out)
        return {"status":True, "pdf":base64.b64encode(out.getvalue()).decode()}
    raise AssertionError()
''')
print(root)
