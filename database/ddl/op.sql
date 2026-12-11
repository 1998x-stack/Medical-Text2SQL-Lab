CREATE TABLE mz_jz(visit_id INTEGER NOT NULL PRIMARY KEY, pid TEXT NOT NULL, visit_dt TEXT NOT NULL, dept_code TEXT NOT NULL REFERENCES dept_dim(dept_code), doctor_id TEXT NOT NULL REFERENCES doc_dim(doctor_id), chief_complaint TEXT);
CREATE INDEX idx_mz_jz_0 ON mz_jz(pid, visit_dt);
CREATE TABLE mz_zd(diag_id INTEGER NOT NULL PRIMARY KEY, visit_id INTEGER NOT NULL REFERENCES mz_jz(visit_id), pid TEXT NOT NULL, diag_code TEXT NOT NULL, diag_dt TEXT NOT NULL, primary_flag INTEGER NOT NULL, CHECK(primary_flag IN (0,1)));
CREATE INDEX idx_mz_zd_0 ON mz_zd(diag_code, diag_dt);
CREATE INDEX idx_mz_zd_1 ON mz_zd(pid, diag_dt);
CREATE TABLE mz_vitals(vital_id INTEGER NOT NULL PRIMARY KEY, visit_id INTEGER NOT NULL REFERENCES mz_jz(visit_id), bmi REAL, sbp INTEGER, dbp INTEGER);
CREATE TABLE dept_dim(dept_code TEXT NOT NULL PRIMARY KEY, dept_name TEXT NOT NULL);
CREATE TABLE doc_dim(doctor_id TEXT NOT NULL PRIMARY KEY, dept_code TEXT NOT NULL REFERENCES dept_dim(dept_code), professional_title TEXT NOT NULL);
