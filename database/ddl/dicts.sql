CREATE TABLE diag_group_dim(diag_group TEXT NOT NULL PRIMARY KEY, display_name TEXT NOT NULL);
CREATE TABLE diag_dim(diag_code TEXT NOT NULL PRIMARY KEY, diag_name TEXT NOT NULL, diag_group TEXT NOT NULL REFERENCES diag_group_dim(diag_group), is_diabetes INTEGER NOT NULL, is_gdm INTEGER NOT NULL, CHECK(is_diabetes IN (0,1)), CHECK(is_gdm IN (0,1)), CHECK(is_gdm <= is_diabetes));
CREATE TABLE drug_synonym(syn_id INTEGER NOT NULL PRIMARY KEY, drug_code TEXT NOT NULL, term TEXT NOT NULL);
CREATE TABLE metric_def(metric_id TEXT NOT NULL PRIMARY KEY, metric_name TEXT NOT NULL, definition TEXT NOT NULL, grain TEXT NOT NULL);
