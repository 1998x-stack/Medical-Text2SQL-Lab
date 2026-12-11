"""Canonical registry → executable SQLite DDL and catalog."""
from pathlib import Path
import json

REGISTRY = json.loads(Path(__file__).with_name("schema.json").read_text(encoding="utf-8"))
TABLES = REGISTRY["tables"]
DOMAINS = tuple(dict.fromkeys(t.split(".")[0] for t in TABLES))
LINKS = REGISTRY["relationships"]

def ddl(domain):
    statements = []
    for qualified, fields in TABLES.items():
        db, table = qualified.split(".")
        if db != domain:
            continue
        parts = []
        for f in fields:
            col = f["name"]
            definition = f'{col} {f["type"]}'
            if f["pk"]:
                definition += " NOT NULL PRIMARY KEY"
            elif not f["nullable"]:
                definition += " NOT NULL"
            for edge in LINKS:
                if edge["child"] == qualified + "." + col:
                    pdb, pt, pc = edge["parent"].split(".")
                    if pdb == db:
                        definition += f" REFERENCES {pt}({pc})"
            parts.append(definition)
        parts += REGISTRY["constraints"].get(qualified, [])
        statements.append("CREATE TABLE " + table + "(" + ", ".join(parts) + ");")
        for i, cols in enumerate(REGISTRY["indexes"].get(qualified, [])):
            statements.append(f"CREATE INDEX idx_{table}_{i} ON {table}({', '.join(cols)});")
    return "\n".join(statements) + "\n"

def export_ddl(output):
    output = Path(output)
    output.mkdir(parents=True, exist_ok=True)
    for db in DOMAINS:
        (output / f"{db}.sql").write_text(ddl(db), encoding="utf-8")
