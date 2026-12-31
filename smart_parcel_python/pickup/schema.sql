PRAGMA journal_mode=WAL;
BEGIN IMMEDIATE;
CREATE TABLE IF NOT EXISTS settings(id INTEGER PRIMARY KEY CHECK(id=1),radius REAL,minimum INTEGER,per_km INTEGER,capacity INTEGER,opens TEXT,closes TEXT,holidays TEXT);
INSERT OR IGNORE INTO settings VALUES(1,3,1,1000,10,'08:30','17:30','');
CREATE TABLE IF NOT EXISTS rates(carrier TEXT PRIMARY KEY,base INTEGER,extra INTEGER,eta TEXT,blocked TEXT);
INSERT OR IGNORE INTO rates VALUES
('J&T',3500,1000,'1–3 วัน','วัตถุไวไฟ,อาวุธ,ของมีชีวิต'),
('Flash',3200,1200,'1–3 วัน','วัตถุไวไฟ,อาวุธ,ของมีชีวิต'),
('EMS',5000,1500,'1–2 วัน','วัตถุไวไฟ,อาวุธ,ของมีชีวิต,แบตเตอรี่');
CREATE TABLE IF NOT EXISTS partner_stores(name TEXT PRIMARY KEY,lat REAL,lng REAL,commission INTEGER,notify TEXT);
CREATE TABLE IF NOT EXISTS customers(uid TEXT PRIMARY KEY,display TEXT,discount INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS coupons(code TEXT PRIMARY KEY,discount INTEGER,expires TEXT);
CREATE TABLE IF NOT EXISTS addresses(uid TEXT REFERENCES customers,side TEXT,data TEXT,PRIMARY KEY(uid,side));
CREATE TABLE IF NOT EXISTS pickup_orders(
 ref TEXT PRIMARY KEY,uid TEXT REFERENCES customers,idem TEXT,digest TEXT,created TEXT,day TEXT,slot TEXT,
 store TEXT,carrier TEXT,status TEXT,detail TEXT,price TEXT,total INTEGER,commission INTEGER,UNIQUE(uid,idem));
CREATE INDEX IF NOT EXISTS schedule ON pickup_orders(store,day,slot,status);
CREATE TABLE IF NOT EXISTS payments(ref TEXT PRIMARY KEY REFERENCES pickup_orders,method TEXT,state TEXT,slip BLOB,mime TEXT,slip_hash TEXT UNIQUE,paid_at TEXT);
CREATE TABLE IF NOT EXISTS shipments(ref TEXT PRIMARY KEY REFERENCES pickup_orders,source TEXT,code TEXT,tracking TEXT,purchase TEXT,progress TEXT,UNIQUE(code,tracking));
CREATE TABLE IF NOT EXISTS status_logs(id INTEGER PRIMARY KEY,ref TEXT REFERENCES pickup_orders,at TEXT,actor TEXT,event TEXT);
CREATE TABLE IF NOT EXISTS outbox(id INTEGER PRIMARY KEY,recipient TEXT,body TEXT,retry TEXT UNIQUE,tries INTEGER DEFAULT 0,next INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS received(event TEXT PRIMARY KEY);
PRAGMA user_version=1;
COMMIT;
