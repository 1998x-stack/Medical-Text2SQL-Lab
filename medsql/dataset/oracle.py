"""Trusted template-only oracle. Never call this with model output."""
import time
from medsql.data.snapshot import connection

def execute(root,sql, timeout=5.0, max_rows=10000):
    with connection(root) as con:
        deadline=time.monotonic()+timeout
        con.set_progress_handler(lambda:int(time.monotonic()>=deadline),1000)
        cursor=con.execute(sql)
        rows=cursor.fetchmany(max_rows+1)
        if len(rows)>max_rows:
            raise ValueError("oracle exceeds row budget")
        return {"columns":len(cursor.description),"rows":[list(row) for row in rows]}
