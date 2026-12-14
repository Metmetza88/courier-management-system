-- Apply after royal_express_db.sql. Sandbox only. No changes to legacy rows.
CREATE TABLE IF NOT EXISTS shippop_quotes (
  ref CHAR(32) PRIMARY KEY,
  employee_id INT NOT NULL,
  branch_id INT NOT NULL,
  parcel_hash CHAR(64) NOT NULL,
  rates TEXT NOT NULL,
  expires_at DATETIME NOT NULL,
  INDEX (expires_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS shippop_orders (
  ref CHAR(32) PRIMARY KEY,
  employee_id INT NOT NULL,
  branch_id INT NOT NULL,
  courier_code VARCHAR(100) NOT NULL,
  purchase_id VARCHAR(20) UNIQUE,
  tracking_code VARCHAR(100) UNIQUE,
  courier_tracking_code VARCHAR(100),
  phase VARCHAR(24) NOT NULL,
  order_status VARCHAR(100),
  quoted_cost DECIMAL(11,2) NOT NULL,
  cost DECIMAL(11,2),
  sale DECIMAL(11,2) NOT NULL,
  service_fee DECIMAL(11,2) NOT NULL,
  discount DECIMAL(11,2) NOT NULL,
  revenue DECIMAL(12,2) AS (sale + service_fee - discount) STORED,
  profit DECIMAL(12,2) AS (sale + service_fee - discount - cost) STORED,
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  INDEX (branch_id,phase),
  INDEX (created_at),
  CHECK (sale >= 0 AND service_fee >= 0 AND discount BETWEEN 0 AND sale + service_fee),
  CHECK (quoted_cost >= 0 AND (cost IS NULL OR cost >= 0))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
