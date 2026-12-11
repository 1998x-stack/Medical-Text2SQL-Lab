CREATE TABLE care_prog(prog_id TEXT NOT NULL PRIMARY KEY, prog_name TEXT NOT NULL, diag_code TEXT NOT NULL);
CREATE TABLE fu_plan(plan_id INTEGER NOT NULL PRIMARY KEY, pid TEXT NOT NULL, prog_id TEXT NOT NULL REFERENCES care_prog(prog_id), start_dt TEXT NOT NULL, planned_end_dt TEXT NOT NULL);
CREATE INDEX idx_fu_plan_0 ON fu_plan(pid);
CREATE TABLE fu_event(event_id INTEGER NOT NULL PRIMARY KEY, plan_id INTEGER NOT NULL REFERENCES fu_plan(plan_id), event_dt TEXT NOT NULL, channel TEXT NOT NULL, status TEXT NOT NULL);
CREATE TABLE fu_adherence(check_id INTEGER NOT NULL PRIMARY KEY, plan_id INTEGER NOT NULL REFERENCES fu_plan(plan_id), period TEXT NOT NULL, score REAL NOT NULL, CHECK(score BETWEEN 0 AND 1));
