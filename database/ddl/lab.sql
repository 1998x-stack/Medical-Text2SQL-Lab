CREATE TABLE lab_ord(order_id INTEGER NOT NULL PRIMARY KEY, pid TEXT NOT NULL, visit_id INTEGER, order_dt TEXT NOT NULL);
CREATE INDEX idx_lab_ord_0 ON lab_ord(pid, order_dt);
CREATE TABLE lab_res(result_id INTEGER NOT NULL PRIMARY KEY, order_id INTEGER NOT NULL REFERENCES lab_ord(order_id), test_code TEXT NOT NULL REFERENCES lab_dim(test_code), result_num REAL NOT NULL, result_dt TEXT NOT NULL, flag TEXT NOT NULL);
CREATE TABLE lab_dim(test_code TEXT NOT NULL PRIMARY KEY, test_name TEXT NOT NULL, unit TEXT NOT NULL, lower_bound REAL NOT NULL, upper_bound REAL NOT NULL, CHECK(lower_bound <= upper_bound));
CREATE TABLE lab_qc(qc_id INTEGER NOT NULL PRIMARY KEY, result_id INTEGER NOT NULL REFERENCES lab_res(result_id), reviewed_flag INTEGER NOT NULL, CHECK(reviewed_flag IN (0,1)));
