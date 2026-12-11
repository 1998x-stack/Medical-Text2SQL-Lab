CREATE TABLE pat_mst(pid TEXT NOT NULL PRIMARY KEY, sex TEXT NOT NULL, birth_date TEXT NOT NULL, province TEXT NOT NULL, city TEXT NOT NULL REFERENCES geo_dim(city), signup_date TEXT NOT NULL, marital_status TEXT);
CREATE INDEX idx_pat_mst_0 ON pat_mst(city);
CREATE TABLE pat_id_map(map_id INTEGER NOT NULL PRIMARY KEY, pid TEXT NOT NULL REFERENCES pat_mst(pid), source_system TEXT NOT NULL, source_pid TEXT NOT NULL, UNIQUE(source_system, source_pid));
CREATE TABLE pat_ins(pid TEXT NOT NULL PRIMARY KEY REFERENCES pat_mst(pid), insurance_type TEXT NOT NULL, effective_from TEXT NOT NULL);
CREATE TABLE geo_dim(city TEXT NOT NULL PRIMARY KEY, province TEXT NOT NULL, region_group TEXT NOT NULL);
