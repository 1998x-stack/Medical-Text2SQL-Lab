"""SQLite authorizer is the enforcement boundary for this lab, not regex."""
import re
import sqlite3
from medsql.data.schema import TABLES

FUNCTIONS=frozenset("count sum avg total min max round abs coalesce ifnull nullif substr substring length lower upper trim ltrim rtrim replace instr like glob date datetime strftime julianday unixepoch cast typeof row_number rank dense_rank lag lead first_value last_value ntile percent_rank cume_dist nth_value group_concat concat concat_ws".split())
# Optional context may restrict tables/columns. None means entire synthetic catalog.
def authorize_factory(allowed=None):
    catalog={table:{f["name"] for f in fields} for table,fields in TABLES.items()}
    if allowed is not None:
        if not set(allowed)<=set(catalog) or any(not set(cols)<=catalog[t] for t,cols in allowed.items()):
            raise ValueError("invalid authorization scope")
        catalog={t:set(cols) for t,cols in allowed.items()}
    reads=set()
    denied=[]
    def authorizer(action,a,b,db,source):
        if action in (sqlite3.SQLITE_SELECT,sqlite3.SQLITE_RECURSIVE):
            return sqlite3.SQLITE_OK
        if action==sqlite3.SQLITE_READ:
            table=f"{db}.{a}"
            if table in catalog and (b in catalog[table] or (b=="" and catalog[table])):
                reads.add(table)
                return sqlite3.SQLITE_OK
        if action==sqlite3.SQLITE_FUNCTION and (b or "").lower() in FUNCTIONS:
            return sqlite3.SQLITE_OK
        denied.append(action)
        return sqlite3.SQLITE_DENY
    return authorizer,reads,denied

def precheck(sql):
    if not isinstance(sql,str) or not sql.strip() or len(sql.encode("utf-8"))>24000 or "\x00" in sql:
        return False
    # SQLite execute enforces single statement; authorizer sees actual resolved operations.
    return bool(re.match(r"\s*(SELECT|WITH)\b",sql,re.I))
