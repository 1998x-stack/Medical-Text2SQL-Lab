CREATE TABLE zy_ry(admission_id INTEGER NOT NULL PRIMARY KEY, pid TEXT NOT NULL, admit_dt TEXT NOT NULL, discharge_dt TEXT, dept_code TEXT NOT NULL, discharge_status TEXT NOT NULL);
CREATE INDEX idx_zy_ry_0 ON zy_ry(pid, admit_dt);
CREATE TABLE zy_zd(diag_id INTEGER NOT NULL PRIMARY KEY, admission_id INTEGER NOT NULL REFERENCES zy_ry(admission_id), pid TEXT NOT NULL, diag_code TEXT NOT NULL, primary_flag INTEGER NOT NULL, CHECK(primary_flag IN (0,1)));
CREATE TABLE zy_bed(admission_id INTEGER NOT NULL PRIMARY KEY REFERENCES zy_ry(admission_id), ward_code TEXT NOT NULL REFERENCES ward_dim(ward_code), bed_no INTEGER NOT NULL, CHECK(bed_no > 0));
CREATE TABLE zy_proc(proc_id INTEGER NOT NULL PRIMARY KEY, admission_id INTEGER NOT NULL REFERENCES zy_ry(admission_id), proc_code TEXT NOT NULL, performed_dt TEXT NOT NULL);
CREATE TABLE ward_dim(ward_code TEXT NOT NULL PRIMARY KEY, dept_code TEXT NOT NULL, bed_count INTEGER NOT NULL, CHECK(bed_count > 0));
