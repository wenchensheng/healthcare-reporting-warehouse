"""Runs every report in sql/reports against the warehouse and saves one CSV per report."""
from __future__ import annotations

import csv
import json
import re
import sqlite3
from pathlib import Path

from . import REPORTS, SQL, WAREHOUSE_DB


def parse_header(sql: str) -> dict:
    """Read the '-- key: value' comment block at the top of a report file."""
    meta: dict = {"definitions": []}
    key = None
    for line in sql.splitlines():
        if not line.startswith("--"):
            break
        body = line[2:].strip()
        m = re.match(r"^(title|question|grain|definitions|chart):\s*(.*)$", body)
        if m:
            key, value = m.groups()
            if key == "definitions":
                if value:
                    meta["definitions"].append(value)
            elif key == "chart":
                meta["chart"] = json.loads(value)
            else:
                meta[key] = value
        elif key == "definitions" and body:
            meta["definitions"].append(body)
    return meta


def run_reports(warehouse=WAREHOUSE_DB, out_dir: Path = REPORTS) -> list[dict]:
    out_dir.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(warehouse)
    results = []
    for path in sorted((SQL / "reports").glob("r*.sql")):
        sql = path.read_text()
        cur = con.execute(sql)
        rows = cur.fetchall()
        cols = [d[0] for d in cur.description]
        csv_path = out_dir / f"{path.stem}.csv"
        with csv_path.open("w", newline="") as fh:
            w = csv.writer(fh)
            w.writerow(cols)
            w.writerows(rows)
        results.append({"id": path.stem, "file": f"sql/reports/{path.name}", "csv": f"reports/{csv_path.name}",
                        "sql": sql, "columns": cols, "rows": [list(r) for r in rows], **parse_header(sql)})
    con.close()
    return results
