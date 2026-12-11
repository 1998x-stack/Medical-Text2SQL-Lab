"""Trusted snapshot ID resolver + process-level deadline; synchronous bounded API."""
from dataclasses import dataclass,asdict
import json
import subprocess
import sys
from medsql.data.snapshot import verify_snapshot
from .policy import precheck,authorize_factory

@dataclass(frozen=True)
class Budget:
    soft_seconds: float=1.0
    hard_seconds: float=3.0
    max_rows: int=10000
    max_bytes: int=1000000
    def __post_init__(self):
        if not 0<self.soft_seconds<=4 or not self.soft_seconds<self.hard_seconds<=15:
            raise ValueError("invalid deadlines")
        if type(self.max_rows) is not int or not 1<=self.max_rows<=10000 or type(self.max_bytes) is not int or not 1<=self.max_bytes<=2000000:
            raise ValueError("invalid output caps")

class Verifier:
    def __init__(self,paths,budget=Budget()):
        self.worlds={}
        self.budget=budget
        for path in paths:
            root,m=verify_snapshot(path)
            if m["snapshot_id"] in self.worlds: raise ValueError("duplicate snapshot")
            self.worlds[m["snapshot_id"]]=root

    def healthy(self,snapshot_ids):
        try:
            return all(sid in self.worlds and verify_snapshot(self.worlds[sid])[1]['snapshot_id']==sid for sid in snapshot_ids)
        except Exception:
            return False

    def execute(self,snapshot_id,sql,allowed=None):
        if snapshot_id not in self.worlds: return {"status":"INFRA_ERROR","detail":"unknown_snapshot"}
        if not precheck(sql): return {"status":"POLICY"}
        try:
            root,m=verify_snapshot(self.worlds[snapshot_id])
            if m["snapshot_id"]!=snapshot_id: return {"status":"INFRA_ERROR","detail":"snapshot_changed"}
            authorize_factory(allowed)
            request={"root":str(root),"sql":sql,"allowed":allowed,"budget":asdict(self.budget)}
            p=subprocess.run([sys.executable,"-m","medsql.verifier.worker"],input=json.dumps(request),text=True,encoding="utf-8",capture_output=True,timeout=self.budget.hard_seconds,check=False)
            if p.returncode!=0: return {"status":"INFRA_ERROR","detail":"worker_exit"}
            result=json.loads(p.stdout)
            if not isinstance(result,dict) or result.get("status") not in {"OK","POLICY","SQL_ERROR","QUERY_BUDGET","TRUNCATED","RESULT_TYPE","INFRA_ERROR"}:
                return {"status":"INFRA_ERROR","detail":"worker_protocol"}
            return result
        except subprocess.TimeoutExpired:
            # subprocess.run kills and waits for child; hard timeout cannot distinguish boot/host failure.
            return {"status":"INFRA_ERROR","detail":"hard_timeout"}
        except Exception:
            return {"status":"INFRA_ERROR","detail":"snapshot_or_worker_failure"}
