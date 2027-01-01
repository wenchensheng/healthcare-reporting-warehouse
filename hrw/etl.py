"""Runs the SQL ETL scripts in order, writes the load audit, and runs the validation checks."""
from __future__ import annotations

import re
import sqlite3
import time
import uuid
from dataclasses import dataclass
from datetime import datetime

from . import SOURCE_DB, SQL, WAREHOUSE_DB


def connect(warehouse=WAREHOUSE_DB, source=SOURCE_DB) -> sqlite3.Connection:
    con = sqlite3.connect(warehouse)
    con.execute("ATTACH DATABASE ? AS src", (str(source),))
    return con


def header(sql: str, tag: str) -> str | None:
    m = re.search(rf"^--\s*{tag}:\s*(.+)$", sql, re.MULTILINE)
    return m.group(1).strip() if m else None


def count(con, table: str) -> int | None:
    try:
        return con.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
    except sqlite3.OperationalError:
        return None


def build_warehouse(warehouse=WAREHOUSE_DB, source=SOURCE_DB) -> list[dict]:
    if warehouse.exists():
        warehouse.unlink()
    con = connect(warehouse, source)
    run_id = datetime.now().strftime("%Y%m%dT%H%M%S-") + uuid.uuid4().hex[:6]
    audit = []
    for order, path in enumerate(sorted((SQL / "etl").glob("*.sql"))):
        sql = path.read_text()
        target, src_table, step = header(sql, "target"), header(sql, "source"), header(sql, "step")
        started, t0 = datetime.now(), time.perf_counter()
        con.executescript(sql)
        ms = int((time.perf_counter() - t0) * 1000)
        src_rows = count(con, f"src.{src_table}") if src_table and not src_table.startswith("(") else None
        loaded = count(con, target)
        if target.startswith("dim_") and target != "dim_date":
            loaded -= 1  # do not count the -1 unknown member as a loaded row
        rejected = con.execute(
            "SELECT COUNT(*) FROM etl_dq_exception WHERE source_table = ? AND action_taken = 'Rejected'", (src_table,)
        ).fetchone()[0] if src_rows is not None else 0
        status = "OK" if src_rows is None or src_rows == loaded + rejected else "MISMATCH"
        row = {"run_id": run_id, "step_order": order, "step_name": step, "target_table": target, "source_table": src_table,
               "source_rows": src_rows, "rows_loaded": loaded, "rows_rejected": rejected,
               "started_at": started.isoformat(timespec="seconds"), "finished_at": datetime.now().isoformat(timespec="seconds"),
               "duration_ms": ms, "status": status}
        con.execute(f"INSERT INTO etl_load_audit ({','.join(row)}) VALUES ({','.join('?' * len(row))})", tuple(row.values()))
        con.commit()
        audit.append(row)
    con.close()
    return audit


@dataclass
class CheckResult:
    name: str
    file: str
    failures: list[tuple]
    columns: list[str]

    @property
    def passed(self) -> bool:
        return not self.failures


def run_validations(warehouse=WAREHOUSE_DB, source=SOURCE_DB) -> list[CheckResult]:
    con = connect(warehouse, source)
    results = []
    for path in sorted((SQL / "validation").glob("*.sql")):
        sql = path.read_text()
        cur = con.execute(sql)
        rows = cur.fetchall()
        results.append(CheckResult(header(sql, "check") or path.stem, path.name, rows, [d[0] for d in cur.description]))
    con.close()
    return results
