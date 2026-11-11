import csv
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_ten_reports_each_return_rows(built):
    assert len(built["reports"]) == 10
    for r in built["reports"]:
        assert r["rows"], f"{r['id']} returned no rows"


def test_every_report_is_documented(built):
    for r in built["reports"]:
        for key in ("title", "question", "grain"):
            assert r.get(key), f"{r['id']} is missing '{key}' in its header comment"
        assert r["definitions"], f"{r['id']} has no definitions"
        chart = r["chart"]
        cols = set(r["columns"])
        ys = chart["y"] if isinstance(chart["y"], list) else [chart["y"]]
        assert chart["x"] in cols and set(ys) <= cols and chart.get("series", chart["x"]) in cols, r["id"]


def test_committed_csvs_match_a_fresh_run(built):
    for r in built["reports"]:
        with open(ROOT / "reports" / f"{r['id']}.csv", newline="") as fh:
            committed = list(csv.reader(fh))
        with open(built["dir"] / "reports" / f"{r['id']}.csv", newline="") as fh:
            fresh = list(csv.reader(fh))
        assert committed == fresh, f"reports/{r['id']}.csv is stale; run python run_all.py"


def test_headline_numbers_are_plausible(built):
    by_id = {r["id"]: r for r in built["reports"]}
    r = by_id["r01_readmissions_30d"]
    idx = sum(row[r["columns"].index("index_discharges")] for row in r["rows"])
    readm = sum(row[r["columns"].index("readmissions")] for row in r["rows"])
    assert 0.08 < readm / idx < 0.25
    ns = by_id["r03_no_show_rate"]
    rates = [row[ns["columns"].index("no_show_rate_pct")] for row in ns["rows"]]
    assert all(0 <= x < 40 for x in rates)
    ar = by_id["r10_ar_aging"]
    pct = ar["columns"].index("pct_of_class")
    by_class = {}
    for row in ar["rows"]:
        by_class[row[0]] = by_class.get(row[0], 0) + row[pct]
    assert all(abs(v - 100) < 0.6 for v in by_class.values()), by_class
