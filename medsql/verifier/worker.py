"""One query per disposable process; stdin/stdout JSON only."""
import json
import math
import sqlite3
import sys
import time
from medsql.data.snapshot import connection
from .policy import authorize_factory,precheck

def limits():
    # Linux/macOS only; hard wall clock is enforced by supervisor on all platforms.
    try:
        import resource
        resource.setrlimit(resource.RLIMIT_AS,(512*1024*1024,512*1024*1024))
        resource.setrlimit(resource.RLIMIT_CPU,(5,5))
    except (ImportError,ValueError,OSError):
        pass

def execute(request):
    sql=request["sql"]; budget=request["budget"]
    def result(status,**kw): return {"status":status,**kw}
    if not precheck(sql): return result("POLICY")
    try:
        with connection(request["root"]) as con:
            if hasattr(con,"setlimit"):
                con.setlimit(sqlite3.SQLITE_LIMIT_LENGTH,256000)
                con.setlimit(sqlite3.SQLITE_LIMIT_SQL_LENGTH,24000)
                con.setlimit(sqlite3.SQLITE_LIMIT_EXPR_DEPTH,100)
                con.setlimit(sqlite3.SQLITE_LIMIT_COMPOUND_SELECT,30)
                con.setlimit(sqlite3.SQLITE_LIMIT_COLUMN,128)
            con.execute("PRAGMA temp_store=MEMORY")
            auth,reads,denied=authorize_factory(request.get("allowed"))
            con.set_authorizer(auth)
            start=time.monotonic()
            expired=False
            def progress():
                nonlocal expired
                expired=time.monotonic()-start>=budget["soft_seconds"]
                return int(expired)
            con.set_progress_handler(progress,1000)
            try:
                cursor=con.execute(sql)
                if cursor.description is None: return result("POLICY")
                rows=[]; size=0
                for row in cursor:
                    if len(rows)>=budget["max_rows"]: return result("TRUNCATED")
                    if any(not isinstance(v,(type(None),int,float,str)) or (isinstance(v,float) and not math.isfinite(v)) for v in row):
                        return result("RESULT_TYPE")
                    size+=len(json.dumps(row,ensure_ascii=False,allow_nan=False).encode("utf-8"))
                    if size>budget["max_bytes"]: return result("TRUNCATED")
                    rows.append(list(row))
                if time.monotonic()-start>=budget["soft_seconds"]: return result("QUERY_BUDGET")
                return result("OK",columns=len(cursor.description),rows=rows,tables=sorted(reads),elapsed_ms=round((time.monotonic()-start)*1000,3))
            except sqlite3.Error as e:
                if denied: return result("POLICY")
                code=getattr(e,"sqlite_errorcode",None)
                if expired or code==sqlite3.SQLITE_INTERRUPT: return result("QUERY_BUDGET")
                # SQLite 3.10 Python lacks sqlite_errorcode. Only known candidate errors are penalized.
                msg=str(e).lower()
                if any(x in msg for x in ("syntax error","no such table","no such column","ambiguous column","misuse of","no such function","wrong number of arguments","incomplete input","one statement at a time","circular reference","no such window")):
                    return result("SQL_ERROR")
                if code==sqlite3.SQLITE_TOOBIG or "string or blob too big" in msg: return result("QUERY_BUDGET")
                return result("INFRA_ERROR")
    except Exception:
        return result("INFRA_ERROR")

def main():
    limits()
    try:
        data=json.loads(sys.stdin.buffer.read(512000))
        response=execute(data)
        sys.stdout.write(json.dumps(response,ensure_ascii=False,allow_nan=False))
    except Exception:
        sys.stdout.write('{"status":"INFRA_ERROR"}')

if __name__=="__main__": main()
