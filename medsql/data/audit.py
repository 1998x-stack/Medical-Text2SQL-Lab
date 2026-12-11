"""Read-only schema, FK, cross-database, temporal and canonical-content audits."""
import argparse
from contextlib import closing
import hashlib
from pathlib import Path
import sqlite3
from medsql.provenance import canonical_json, file_hash, write_json
from .schema import DOMAINS, TABLES, LINKS

CHECKS = {
"city_province":"SELECT COUNT(*) FROM reg.pat_mst p JOIN reg.geo_dim g USING(city) WHERE p.province<>g.province",
"patient_birth":"SELECT COUNT(*) FROM reg.pat_mst WHERE birth_date>=signup_date",
"doctor_department":"SELECT COUNT(*) FROM op.mz_jz v JOIN op.doc_dim d USING(doctor_id) WHERE v.dept_code<>d.dept_code",
"diagnosis_identity_date":"SELECT COUNT(*) FROM op.mz_zd d JOIN op.mz_jz v USING(visit_id) WHERE d.pid<>v.pid OR d.diag_dt<>v.visit_dt",
"primary_diagnosis":"SELECT COUNT(*) FROM (SELECT v.visit_id FROM op.mz_jz v LEFT JOIN op.mz_zd d USING(visit_id) GROUP BY v.visit_id HAVING COALESCE(SUM(d.primary_flag),0)<>1)",
"vitals":"SELECT COUNT(*) FROM op.mz_vitals WHERE sbp<dbp",
"inpatient_identity":"SELECT COUNT(*) FROM ip.zy_zd d JOIN ip.zy_ry a USING(admission_id) WHERE d.pid<>a.pid",
"admission_dates":"SELECT COUNT(*) FROM ip.zy_ry WHERE discharge_dt<admit_dt OR (discharge_status='DISCHARGED' AND discharge_dt IS NULL)",
"bed_capacity":"SELECT COUNT(*) FROM ip.zy_bed b JOIN ip.ward_dim w USING(ward_code) JOIN ip.zy_ry a USING(admission_id) WHERE b.bed_no<1 OR b.bed_no>w.bed_count OR a.dept_code<>w.dept_code",
"procedure_dates":"SELECT COUNT(*) FROM ip.zy_proc p JOIN ip.zy_ry a USING(admission_id) WHERE p.performed_dt<a.admit_dt OR p.performed_dt>a.discharge_dt",
"rx_identity":"SELECT COUNT(*) FROM rx.rp_rx r JOIN op.mz_jz v USING(visit_id) WHERE r.pid<>v.pid OR r.rx_date<v.visit_dt",
"dispense_date":"SELECT COUNT(*) FROM rx.rp_disp d JOIN rx.rp_item i USING(item_id) JOIN rx.rp_rx r USING(rx_id) WHERE d.dispense_date<r.rx_date",
"lab_identity":"SELECT COUNT(*) FROM lab.lab_ord l JOIN op.mz_jz v USING(visit_id) WHERE l.pid<>v.pid OR l.order_dt<v.visit_dt",
"lab_dates":"SELECT COUNT(*) FROM lab.lab_res r JOIN lab.lab_ord o USING(order_id) WHERE r.result_dt<o.order_dt",
"lab_flag":"SELECT COUNT(*) FROM lab.lab_res r JOIN lab.lab_dim d USING(test_code) WHERE r.flag<>CASE WHEN r.result_num>d.upper_bound THEN 'H' WHEN r.result_num<d.lower_bound THEN 'L' ELSE 'N' END",
"fee_source":"SELECT COUNT(*) FROM fin.fee_order WHERE NOT ((category='OP' AND visit_id IS NOT NULL AND admission_id IS NULL) OR (category='IP' AND admission_id IS NOT NULL AND visit_id IS NULL))",
"fee_op_identity":"SELECT COUNT(*) FROM fin.fee_order f JOIN op.mz_jz v USING(visit_id) WHERE f.pid<>v.pid OR f.bill_dt<v.visit_dt",
"fee_ip_identity":"SELECT COUNT(*) FROM fin.fee_order f JOIN ip.zy_ry a USING(admission_id) WHERE f.pid<>a.pid OR f.bill_dt<a.admit_dt",
"payment_bounds":"SELECT COUNT(*) FROM fin.fee_pay p JOIN fin.fee_order f USING(fee_id) WHERE p.amount<0 OR p.amount>f.total_amount OR p.pay_dt<f.bill_dt",
"payment_sum":"SELECT COUNT(*) FROM (SELECT f.fee_id FROM fin.fee_order f JOIN fin.fee_pay p USING(fee_id) GROUP BY f.fee_id HAVING SUM(p.amount)>MAX(f.total_amount)+0.005)",
"claim_bounds":"SELECT COUNT(*) FROM fin.claim c JOIN fin.fee_order f USING(fee_id) WHERE c.covered_amount<0 OR c.covered_amount>f.total_amount",
"followup_window":"SELECT COUNT(*) FROM fu.fu_event e JOIN fu.fu_plan p USING(plan_id) WHERE e.event_dt<p.start_dt OR e.event_dt>p.planned_end_dt",
"followup_plan":"SELECT COUNT(*) FROM fu.fu_plan WHERE planned_end_dt<start_dt",
"adherence_range":"SELECT COUNT(*) FROM fu.fu_adherence WHERE score<0 OR score>1",
"positive_qty":"SELECT COUNT(*) FROM rx.rp_item WHERE qty<=0 OR days_supply<=0",
}

def audit(root):
    root=Path(root).resolve()
    checks=[]; files={}; counts={}; hashes={}
    def record(name,n): checks.append({"check":name,"violations":int(n)})
    with closing(sqlite3.connect(":memory:",uri=True)) as con:
        for db in DOMAINS:
            path=root/f"{db}.sqlite"
            if not path.is_file() or path.is_symlink(): raise FileNotFoundError(path)
            con.execute(f"ATTACH DATABASE ? AS {db}",(path.as_uri()+"?mode=ro",))
            files[path.name]=file_hash(path)
            actual={row[0] for row in con.execute(f"SELECT name FROM {db}.sqlite_master WHERE type='table'")}
            expected={q.split(".")[1] for q in TABLES if q.startswith(db+".")}
            record(db+".table_set",len(actual^expected))
            if actual!=expected: raise ValueError("unexpected schema tables: "+db)
            record(db+".physical_fk",len(con.execute(f"PRAGMA {db}.foreign_key_check").fetchall()))
        for q,fields in TABLES.items():
            db,t=q.split(".")
            actual=[(row[1],row[2],bool(row[5]),not bool(row[3]) and not bool(row[5])) for row in con.execute(f"PRAGMA {db}.table_info({t})")]
            expected=[(f["name"],f["type"],f["pk"],f["nullable"]) for f in fields]
            record(q+".schema",actual!=expected)
            if actual!=expected: raise ValueError("unexpected schema columns: "+q)
            pk=next(f["name"] for f in fields if f["pk"])
            h=hashlib.sha256(); n=0
            for row in con.execute(f"SELECT * FROM {q} ORDER BY {pk}"):
                h.update((canonical_json(row)+"\n").encode("utf-8")); n+=1
            counts[q]=n; hashes[q]=h.hexdigest()
        for edge in LINKS:
            pt,pk=edge["parent"].rsplit(".",1); ct,ck=edge["child"].rsplit(".",1)
            record(edge["child"]+" -> "+edge["parent"],con.execute(f"SELECT COUNT(*) FROM {ct} c LEFT JOIN {pt} p ON c.{ck}=p.{pk} WHERE c.{ck} IS NOT NULL AND p.{pk} IS NULL").fetchone()[0])
        for name,sql in CHECKS.items(): record(name,con.execute(sql).fetchone()[0])
    failures=[c for c in checks if c["violations"]]
    return {"passed":not failures,"check_count":len(checks),"checks":checks,"failures":failures,"table_count":len(counts),"row_count":sum(counts.values()),"table_counts":counts,"canonical_sha256":hashes,"files":files}

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db",required=True); parser.add_argument("--output")
    args=parser.parse_args(); result=audit(args.db)
    if args.output: write_json(args.output,result)
    print({k:result[k] for k in ("passed","check_count","table_count","row_count")})
    raise SystemExit(0 if result["passed"] else 1)

if __name__=="__main__": main()
