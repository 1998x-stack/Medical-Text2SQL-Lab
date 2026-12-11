"""Build immutable, audited, fully fictional hospital snapshots."""
import argparse
from contextlib import ExitStack, closing
from datetime import date, timedelta
import os
from pathlib import Path
import shutil
import sqlite3
import tempfile
from medsql.config import GenerationConfig
from medsql.provenance import write_json, digest
from .schema import DOMAINS, TABLES, REGISTRY, ddl
from .audit import audit

CITIES = [("上海","上海","华东"),("杭州","浙江","华东"),("南京","江苏","华东"),("苏州","江苏","华东"),("北京","北京","华北"),("广州","广东","华南")]
DEPTS = [("ENDO","内分泌科"),("CARD","心内科"),("GEN","全科"),("RESP","呼吸科"),("OBG","妇产科")]
DIAG = [("E11","2型糖尿病","DM",1,0),("E10","1型糖尿病","DM",1,0),("O24","妊娠糖尿病","PREG",1,1),("I10","高血压","CVD",0,0),("J06","上呼吸道感染","RESP",0,0),("E78","血脂异常","CVD",0,0)]
DRUGS = [("MET","二甲双胍","DM",0.4),("INS","胰岛素","DM",7.6),("ARB","氯沙坦","CVD",1.2),("STA","阿托伐他汀","CVD",1.7),("AMX","阿莫西林","ABX",0.6)]
LABS = [("HBA1C","糖化血红蛋白","%",4.0,6.5),("GLU","空腹血糖","mmol/L",3.9,6.1),("LDL","低密度脂蛋白","mmol/L",0,3.4),("CRP","C反应蛋白","mg/L",0,10)]
DAY0 = date(2024,1,1)

def day(rng):
    return DAY0 + timedelta(days=rng.randrange(731))

def populate(root, cfg):
    rng = {db:cfg.stream(db) for db in DOMAINS}
    with ExitStack() as stack:
        dbs = {}
        for db in DOMAINS:
            con = stack.enter_context(closing(sqlite3.connect(root / f"{db}.sqlite")))
            con.execute("PRAGMA foreign_keys=ON")
            con.executescript(ddl(db))
            dbs[db] = con

        def add(qtable, *values):
            db, table = qtable.split(".")
            assert len(values) == len(TABLES[qtable]), qtable
            args = tuple(v.isoformat() if isinstance(v, date) else v for v in values)
            return dbs[db].execute(f"INSERT INTO {table} VALUES ({','.join('?' for _ in args)})",args).lastrowid

        for row in CITIES: add("reg.geo_dim",*row)
        for k,(dept,name) in enumerate(DEPTS):
            add("op.dept_dim",dept,name)
            add("op.doc_dim",f"D{k}",dept,"模拟医师")
            add("ip.ward_dim",f"W{k}",dept,30)
        for group,name in [("DM","糖尿病"),("PREG","妊娠相关"),("CVD","心血管"),("RESP","呼吸")]:
            add("dicts.diag_group_dim",group,name)
        for row in DIAG: add("dicts.diag_dim",*row)
        for code,name,group,price in DRUGS:
            add("rx.yp_dim",code,name,group,price)
            add("dicts.drug_synonym",None,code,name)
            for lot in range(3):
                add("rx.yp_inv",None,code,rng["rx"].randint(0,650),date(2026,1,1)+timedelta(days=lot*180),f"WH{lot}")
        add("dicts.drug_synonym",None,"MET","metformin")
        for row in LABS: add("lab.lab_dim",*row)
        for code,name in [("PUBLIC","医保"),("COMM","商保"),("SELF","自付")]: add("fin.payer_dim",code,name)
        add("fu.care_prog","DM","糖尿病随访","E11")
        add("fu.care_prog","HTN","高血压随访","I10")
        add("dicts.metric_def","OP_COUNT","门诊人次","按 visit_id 统计","visit")
        add("dicts.metric_def","PAT_COUNT","患者人数","按 pid 去重","patient")
        add("dicts.metric_def","FIRST_DM","首次观察门诊诊断","先取完整历史非妊娠糖尿病诊断 MIN 再过滤时间","patient")

        def bill(pid, visit, adm, d, amount, category, split=False):
            fid = add("fin.fee_order",None,pid,visit,adm,d,amount,category)
            if split:
                add("fin.fee_pay",None,fid,d,round(amount*.3,2),"CARD")
                add("fin.fee_pay",None,fid,d+timedelta(days=1),round(amount*.4,2),"APP")
                add("fin.claim",None,fid,"PUBLIC","APPROVED",round(amount*.2,2))
                add("fin.claim",None,fid,"COMM","REJECTED",0)
            else:
                add("fin.fee_pay",None,fid,d,round(amount*.7,2),"CARD")
                add("fin.claim",None,fid,"PUBLIC",rng["fin"].choice(["APPROVED","PENDING","REJECTED"]),round(amount*.2,2))

        def rx(pid, visit, d, code, status):
            rid=add("rx.rp_rx",None,pid,visit,d,"OP" if visit is not None else "OTHER")
            item=add("rx.rp_item",None,rid,code,500,14,28)
            if status:
                add("rx.rp_disp",None,item,d,status)

        for i in range(1,cfg.patients+1):
            p=f"P{i:07}"
            rr=rng["reg"]
            city,province,_=rr.choices(CITIES,weights=[35,16,15,13,10,11])[0] if i!=1 else CITIES[0]
            sex=rr.choice(["F","M"])
            add("reg.pat_mst",p,sex,date(rr.randint(1945,2010),rr.randint(1,12),rr.randint(1,28)),province,city,date(2023,1,1),rr.choice(["已婚","未婚",None]))
            add("reg.pat_ins",p,rr.choice(["职工医保","居民医保","商业保险","自费"]),date(2024,1,1))
            for src in ("HIS","EMR"):
                add("reg.pat_id_map",None,p,src,f"{src}-{i:07}")
            ro=rng["op"]
            chronic=i in (1,2) or ro.random()<.36
            visits=sorted(day(ro) for _ in range(ro.randint(2,7)))
            if i==1: visits=[date(2024,12,31),date(2025,1,1),date(2025,1,29),date(2025,1,30)]
            if i==2: visits=[date(2025,1,1),date(2025,1,31)]
            conditions=["I10","J06","E78"]+(["O24"] if sex=="F" else [])
            first_dm=None
            for j,d in enumerate(visits):
                k=ro.randrange(len(DEPTS))
                vid=add("op.mz_jz",None,p,d,DEPTS[k][0],f"D{k}",ro.choice(["复诊","体检",None]))
                add("op.mz_zd",None,vid,p,ro.choice(conditions),d,1)
                if chronic and (first_dm is None or ro.random()<.75 or i==1):
                    add("op.mz_zd",None,vid,p,"E11",d,0)
                    if first_dm is None: first_dm=d
                if i!=1 or j==0:
                    add("op.mz_vitals",None,vid,round(ro.uniform(18,34),1),ro.randint(105,158),ro.randint(65,102))
                rr=rng["rx"]
                if i==1:
                    # day 0, 1, 29, 30: final boundary plus cancellation/missing dispensing.
                    rx(p,vid,d,"MET",["COMPLETED","CANCELLED",None,"COMPLETED"][j])
                elif i==2:
                    if j==1: rx(p,vid,d,"MET","COMPLETED")
                elif rr.random()<.48 or (chronic and rr.random()<.65):
                    rx(p,vid,d,"MET" if chronic and rr.random()<.7 else rr.choice(["ARB","STA","AMX"]),rr.choices(["COMPLETED","CANCELLED",None],[.86,.04,.10])[0])
                rl=rng["lab"]
                if (i==1 and j==0) or rl.random()<.72:
                    oid=add("lab.lab_ord",None,p,vid,d)
                    codes=["HBA1C","GLU"] if chronic else [rl.choice(["GLU","LDL","CRP"])]
                    for code in codes:
                        _,_,_,lo,hi=next(row for row in LABS if row[0]==code)
                        val=round(rl.uniform(max(0,lo-1),hi+3),2)
                        result=add("lab.lab_res",None,oid,code,val,d+timedelta(days=1),"H" if val>hi else "L" if val<lo else "N")
                        add("lab.lab_qc",None,result,int(rl.random()<.95))
                rf=rng["fin"]
                if (i==1 and j==0) or rf.random()<.66:
                    bill(p,vid,None,d,round(rf.uniform(60,1600),2),"OP",split=i==1 and j==0)
            ri=rng["ip"]
            if i==1 or ri.random()<.28:
                start=day(ri); end=start+timedelta(days=ri.randint(2,16)); k=ri.randrange(len(DEPTS))
                aid=add("ip.zy_ry",None,p,start,end,DEPTS[k][0],"DISCHARGED")
                add("ip.zy_zd",None,aid,p,"E11" if chronic else "I10",1)
                add("ip.zy_bed",aid,f"W{k}",ri.randint(1,30))
                if i==1 or ri.random()<.32: add("ip.zy_proc",None,aid,"PROC-A",start+timedelta(days=1))
                bill(p,None,aid,end,round(rng["fin"].uniform(1800,18000),2),"IP")
                if i==1:
                    second=end+timedelta(days=5)
                    a2=add("ip.zy_ry",None,p,second,second+timedelta(days=2),DEPTS[k][0],"DISCHARGED")
                    add("ip.zy_zd",None,a2,p,"E11",1)
                    add("ip.zy_bed",a2,f"W{k}",1)
            # Enrollment follows an observed qualifying diagnosis, not a random unrelated condition.
            if chronic:
                start=first_dm
                plan=add("fu.fu_plan",None,p,"DM",start,start+timedelta(days=365))
                ru=rng["fu"]
                for k in range(1,ru.randint(1,4)+1):
                    add("fu.fu_event",None,plan,start+timedelta(days=k*60),ru.choice(["PHONE","APP","IN_PERSON"]),ru.choice(["COMPLETED","MISSED"]))
                add("fu.fu_adherence",None,plan,start.strftime("%Y-%m"),round(ru.random(),2))
        for con in dbs.values(): con.commit()

def generate(output, cfg):
    output=Path(output).absolute()
    if output.exists() or output.is_symlink():
        raise FileExistsError(f"Snapshot already exists: {output}")
    output.parent.mkdir(parents=True,exist_ok=True)
    work=Path(tempfile.mkdtemp(prefix=".snapshot-",dir=output.parent))
    try:
        populate(work,cfg)
        report=audit(work)
        if not report["passed"]: raise RuntimeError("Synthetic snapshot failed audit: "+str(report["failures"]))
        manifest={"synthetic":True,"schema_version":cfg.schema_version,"generator_version":"0.3.0","config":cfg.as_dict(),"schema_sha256":digest(REGISTRY),"snapshot_id":digest({"schema":digest(REGISTRY),"config":cfg.as_dict(),"data":report["canonical_sha256"]}),"sqlite_version":sqlite3.sqlite_version,"row_count":report["row_count"],"table_count":report["table_count"],"files":report["files"],"canonical_sha256":report["canonical_sha256"],"audit_passed":True}
        write_json(work/"manifest.json",manifest)
        write_json(work/"catalog.json",REGISTRY)
        write_json(work/"audit.json",report)
        # No overwrite; publish only a fully audited snapshot.
        os.rename(work,output)
        return manifest
    finally:
        if work.exists(): shutil.rmtree(work)

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config",required=True)
    parser.add_argument("--output",required=True)
    args=parser.parse_args()
    print(generate(args.output,GenerationConfig.load(args.config)))

if __name__=="__main__": main()
