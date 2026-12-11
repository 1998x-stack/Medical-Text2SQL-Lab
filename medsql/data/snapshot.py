"""Trusted snapshot resolution. Local files must be protected from concurrent writes."""
import json
from pathlib import Path
from contextlib import contextmanager, closing
import sqlite3
from medsql.data.schema import DOMAINS, REGISTRY
from medsql.provenance import file_hash, digest

def verify_snapshot(path):
    root=Path(path).resolve()
    m=json.loads((root/"manifest.json").read_text(encoding="utf-8"))
    if m.get("synthetic") is not True or m.get("audit_passed") is not True or m.get("schema_sha256")!=digest(REGISTRY):
        raise ValueError("untrusted snapshot manifest")
    expected={d+".sqlite" for d in DOMAINS}
    if set(m["files"])!=expected:
        raise ValueError("invalid snapshot files")
    for name,sha in m["files"].items():
        p=root/name
        if p.is_symlink() or not p.is_file() or file_hash(p)!=sha:
            raise ValueError("snapshot file missing or digest mismatch")
    sid=digest({"schema":m["schema_sha256"],"config":m["config"],"data":m["canonical_sha256"]})
    if m["snapshot_id"]!=sid:
        raise ValueError("snapshot ID mismatch")
    return root,m

@contextmanager
def connection(root):
    root=Path(root)
    with closing(sqlite3.connect(":memory:",uri=True)) as con:
        con.enable_load_extension(False)
        for d in DOMAINS:
            con.execute(f"ATTACH DATABASE ? AS {d}",((root/(d+".sqlite")).as_uri()+"?mode=ro",))
        con.execute("PRAGMA query_only=ON")
        con.execute("PRAGMA trusted_schema=OFF")
        yield con
