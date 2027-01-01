"""One command: synthetic source -> SQL ETL -> validations -> reports -> data dictionary -> site data.

    python run_all.py

Exits non-zero if any validation check fails.
"""
from __future__ import annotations

import sys
import time

from hrw import dictionary, etl, generate, reports, site


def main() -> int:
    t0 = time.perf_counter()
    counts = generate.generate()
    print(f"[1/5] source layer: {sum(counts.values()):,} rows in {len(counts)} tables -> data/source.db")

    audit = etl.build_warehouse()
    print("[2/5] ETL -> data/warehouse.db")
    for a in audit[1:]:
        src = f"{a['source_rows']:>7,}" if a["source_rows"] is not None else "      -"
        print(f"      {a['target_table']:18s} source {src}  loaded {a['rows_loaded']:>7,}  rejected {a['rows_rejected']:>3}  {a['status']}")

    checks = etl.run_validations()
    print("[3/5] validations")
    for c in checks:
        print(f"      {'PASS' if c.passed else 'FAIL'}  {c.name}")
        for row in c.failures[:5]:
            print(f"            {dict(zip(c.columns, row))}")

    results = reports.run_reports()
    print(f"[4/5] reports: {len(results)} CSVs -> reports/")
    for r in results:
        print(f"      {r['id']:36s} {len(r['rows']):>4} rows")

    d = dictionary.write_dictionary()
    summary = site.write_site(d, results, audit, checks)
    print(f"[5/5] data dictionary ({len(d['tables'])} tables) + site data -> docs/")
    k = summary["reports"]
    print(f"      30-day readmissions {k['readmit_rate_pct']}% (heart failure {k['readmit_hf_pct']}%), "
          f"A/R over 120 days {k['ar_over_120_pct']}%")
    print(f"done in {time.perf_counter() - t0:.1f}s")
    return 0 if all(c.passed for c in checks) else 1


if __name__ == "__main__":
    sys.exit(main())
