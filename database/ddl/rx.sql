CREATE TABLE rp_rx(rx_id INTEGER NOT NULL PRIMARY KEY, pid TEXT NOT NULL, visit_id INTEGER, rx_date TEXT NOT NULL, source TEXT NOT NULL);
CREATE INDEX idx_rp_rx_0 ON rp_rx(pid, rx_date);
CREATE TABLE rp_item(item_id INTEGER NOT NULL PRIMARY KEY, rx_id INTEGER NOT NULL REFERENCES rp_rx(rx_id), drug_code TEXT NOT NULL REFERENCES yp_dim(drug_code), dose_mg REAL, days_supply INTEGER, qty INTEGER);
CREATE INDEX idx_rp_item_0 ON rp_item(rx_id);
CREATE INDEX idx_rp_item_1 ON rp_item(drug_code);
CREATE TABLE rp_disp(dispense_id INTEGER NOT NULL PRIMARY KEY, item_id INTEGER NOT NULL REFERENCES rp_item(item_id), dispense_date TEXT NOT NULL, status TEXT NOT NULL);
CREATE TABLE yp_dim(drug_code TEXT NOT NULL PRIMARY KEY, generic_name TEXT NOT NULL, drug_class TEXT NOT NULL, unit_price REAL NOT NULL, CHECK(unit_price >= 0));
CREATE TABLE yp_inv(lot_id INTEGER NOT NULL PRIMARY KEY, drug_code TEXT NOT NULL REFERENCES yp_dim(drug_code), stock_qty INTEGER NOT NULL, expiry_date TEXT NOT NULL, warehouse TEXT NOT NULL, CHECK(stock_qty >= 0));
