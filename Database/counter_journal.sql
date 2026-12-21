-- Optional add-on. Apply once to isolated staging only. No partner or legacy tables changed.
CREATE TABLE counter_journal (
  branch_id INT NOT NULL,
  ref VARCHAR(32) CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
  employee_id INT NOT NULL,
  kind VARCHAR(16) CHARACTER SET ascii NOT NULL,
  amount INT UNSIGNED NOT NULL,
  fee INT UNSIGNED NOT NULL,
  cost INT UNSIGNED NOT NULL,
  discount INT UNSIGNED NOT NULL,
  entered_at DATETIME NOT NULL,
  void_at DATETIME,
  void_by INT,
  PRIMARY KEY(branch_id, ref),
  INDEX by_day(branch_id, entered_at, ref),
  CHECK (amount BETWEEN 1 AND 999999999 AND fee <= 999999999 AND cost <= 999999999),
  CHECK (discount <= fee + IF(kind IN ('FLE','JNTP','SPX','EMST'), amount, 0)),
  CHECK ((void_at IS NULL) = (void_by IS NULL))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
