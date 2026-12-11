CREATE TABLE fee_order(fee_id INTEGER NOT NULL PRIMARY KEY, pid TEXT NOT NULL, visit_id INTEGER, admission_id INTEGER, bill_dt TEXT NOT NULL, total_amount REAL NOT NULL, category TEXT NOT NULL, CHECK(total_amount >= 0));
CREATE INDEX idx_fee_order_0 ON fee_order(pid, bill_dt);
CREATE TABLE fee_pay(pay_id INTEGER NOT NULL PRIMARY KEY, fee_id INTEGER NOT NULL REFERENCES fee_order(fee_id), pay_dt TEXT NOT NULL, amount REAL NOT NULL, pay_method TEXT NOT NULL, CHECK(amount >= 0));
CREATE TABLE claim(claim_id INTEGER NOT NULL PRIMARY KEY, fee_id INTEGER NOT NULL REFERENCES fee_order(fee_id), payer_code TEXT NOT NULL REFERENCES payer_dim(payer_code), status TEXT NOT NULL, covered_amount REAL NOT NULL, CHECK(covered_amount >= 0));
CREATE TABLE payer_dim(payer_code TEXT NOT NULL PRIMARY KEY, payer_name TEXT NOT NULL);
