-- Optional, once after counter_journal.sql on private staging. Amounts are satang.
CREATE TABLE counter_partner_events (
  event_id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  branch_id INT NOT NULL,
  employee_id INT NOT NULL,
  ref VARCHAR(32) CHARACTER SET ascii COLLATE ascii_bin NOT NULL UNIQUE,
  event_type ENUM('activate','rate','collection','payout') NOT NULL,
  package_name ENUM('software','franchise'),
  amount INT UNSIGNED NOT NULL DEFAULT 0,
  system_bp SMALLINT UNSIGNED,
  referrer_id INT,
  referral_bp SMALLINT UNSIGNED,
  referral_fee INT UNSIGNED NOT NULL DEFAULT 0,
  entered_at DATETIME NOT NULL,
  activated_branch INT AS (IF(event_type='activate', branch_id, NULL)) STORED UNIQUE,
  INDEX by_branch(branch_id,event_id),
  INDEX by_referrer(referrer_id),
  CHECK (system_bp <= 10000 AND referral_bp <= 10000),
  CHECK (referrer_id IS NULL OR referrer_id <> branch_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE counter_parcel_shares (
  branch_id INT NOT NULL,
  ref VARCHAR(32) CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
  system_bp SMALLINT UNSIGNED NOT NULL,
  system_fee INT UNSIGNED NOT NULL,
  PRIMARY KEY(branch_id, ref),
  FOREIGN KEY(branch_id, ref) REFERENCES counter_journal(branch_id, ref),
  CHECK (system_bp <= 10000)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
