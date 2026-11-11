"""Writes the static GitHub Pages data bundle (docs/data/site_data.js) and reports/summary.json."""
from __future__ import annotations

import json
import shutil
import sqlite3

from . import DOCS, REPORTS, WAREHOUSE_DB
from .erd import svg_erd


def headline_kpis(warehouse=WAREHOUSE_DB) -> dict:
    con = sqlite3.connect(warehouse)
    q = lambda sql: con.execute(sql).fetchone()
    k = {}
    k["patients"] = q("SELECT COUNT(DISTINCT patient_id) FROM dim_patient WHERE patient_key > 0")[0]
    k["patients_with_history"] = q("SELECT COUNT(*) FROM (SELECT patient_id FROM dim_patient WHERE patient_key > 0 GROUP BY patient_id HAVING COUNT(*) > 1)")[0]
    k["encounters"] = q("SELECT COUNT(*) FROM fact_encounter")[0]
    k["appointments"] = q("SELECT COUNT(*) FROM fact_appointment")[0]
    k["billing_txns"] = q("SELECT COUNT(*) FROM fact_billing_txn")[0]
    k["encounters_by_type"] = dict(con.execute("SELECT encounter_type, COUNT(*) FROM fact_encounter GROUP BY 1 ORDER BY 2 DESC").fetchall())
    k["dq_exceptions"] = [dict(zip(("source_table", "rule_name", "action_taken", "rows"), r)) for r in con.execute(
        "SELECT source_table, rule_name, action_taken, COUNT(*) FROM etl_dq_exception GROUP BY 1, 2, 3 ORDER BY 1, 2")]
    k["no_show_in_person_pct"], k["no_show_virtual_pct"] = q(
        "SELECT ROUND(100.0*SUM(is_no_show*(care_modality='in_person'))/SUM((is_completed+is_no_show)*(care_modality='in_person')),1),"
        " ROUND(100.0*SUM(is_no_show*(care_modality<>'in_person'))/SUM((is_completed+is_no_show)*(care_modality<>'in_person')),1)"
        " FROM fact_appointment")
    k["ed_median_admitted_h"], k["ed_median_discharged_h"] = [
        q(f"""SELECT ROUND(los_hours,1) FROM (SELECT los_hours, ROW_NUMBER() OVER (ORDER BY los_hours) rn, COUNT(*) OVER () n
               FROM fact_encounter WHERE encounter_type='Emergency' AND disposition {op}) WHERE rn = (n+1)/2""")[0]
        for op in ("= 'Admitted'", "= 'Discharged'")]
    con.close()
    return k


def report_kpis(reports: list[dict]) -> dict:
    r = {x["id"]: x for x in reports}
    rows = lambda rid: [dict(zip(r[rid]["columns"], row)) for row in r[rid]["rows"]]
    out = {}
    ra = rows("r01_readmissions_30d")
    idx = sum(x["index_discharges"] for x in ra); readm = sum(x["readmissions"] for x in ra)
    hf = sum(x["hf_index_discharges"] for x in ra)
    hf_readm = sum(x["hf_readmissions"] for x in ra)
    out["readmit_rate_pct"] = round(100 * readm / idx, 1)
    out["readmit_index_discharges"] = idx
    out["readmit_hf_pct"] = round(100 * hf_readm / hf, 1)
    out["readmit_non_hf_pct"] = round(100 * (readm - hf_readm) / (idx - hf), 1)
    acc = rows("r02_access_third_next_available")
    by_clinic: dict[str, list] = {}
    for x in acc:
        by_clinic.setdefault(x["department_name"], []).append(x["tna_proxy_days"])
    out["tna_proxy_avg_days"] = {k: round(sum(v) / len(v), 1) for k, v in by_clinic.items()}
    ns = rows("r03_no_show_rate")
    clinic_ns: dict[str, list[int]] = {}
    for x in ns:
        a = clinic_ns.setdefault(x["department_name"], [0, 0]); a[0] += x["no_shows"]; a[1] += x["kept_or_missed"]
    out["no_show_rate_by_clinic_pct"] = {k: round(100 * a / b, 1) for k, (a, b) in clinic_ns.items()}
    den = rows("r06_denials_by_payer_reason")
    out["denial_rate_by_payer_pct"] = {x["payer_name"]: x["payer_denial_rate_pct"] for x in den}
    out["top_denial_reason_by_payer"] = {}
    for x in den:
        out["top_denial_reason_by_payer"].setdefault(x["payer_name"], x["denial_reason"])
    out["denied_charges_total"] = round(sum(x["denied_charges"] for x in den))
    cen = rows("r05_daily_census")
    units: dict[str, list] = {}
    for x in cen:
        units.setdefault(x["unit_name"], []).append(x)
    out["occupancy_pct_by_unit"] = {k: round(sum(y["occupancy_pct"] for y in v) / len(v), 1) for k, v in units.items()}
    out["nights_over_capacity_by_unit"] = {k: sum(y["nights_over_capacity"] for y in v) for k, v in units.items()}
    mix = rows("r09_virtual_mix")
    out["virtual_pct_2025H2"] = {x["department_name"]: x["virtual_pct"] for x in mix if x["half_year"] == "2025-H2"}
    ar = rows("r10_ar_aging")
    total = sum(x["open_balance"] for x in ar)
    out["ar_open_balance"] = round(total)
    out["ar_over_120_pct"] = round(100 * sum(x["open_balance"] for x in ar if x["aging_bucket"] == "120+") / total, 1)
    out["ar_self_pay_over_120_pct"] = next(x["pct_of_class"] for x in ar if x["financial_class"] == "Self-Pay" and x["aging_bucket"] == "120+")
    prod = rows("r08_provider_productivity")
    pc = [x["pct_of_specialty_median"] for x in prod if x["specialty"] == "Primary Care"]
    out["primary_care_wrvu_spread_pct"] = [min(pc), max(pc)]
    dx = rows("r07_top_diagnoses")
    out["top_dx"] = f'{dx[0]["dx_code"]} {dx[0]["dx_name"]} ({dx[0]["total_encounters"]:,} encounters)'
    return out


def write_site(dictionary: dict, reports: list[dict], audit: list[dict], checks) -> dict:
    data_dir = DOCS / "data"
    (data_dir / "reports").mkdir(parents=True, exist_ok=True)
    for r in reports:
        shutil.copy(REPORTS / f"{r['id']}.csv", data_dir / "reports" / f"{r['id']}.csv")
    (DOCS / "assets" / "erd.svg").write_text(svg_erd(dictionary))
    summary = {"warehouse": headline_kpis(), "reports": report_kpis(reports),
               "validations": [{"check": c.name, "file": c.file, "passed": c.passed, "failures": len(c.failures)} for c in checks],
               "load_audit": [{k: a[k] for k in ("step_name", "target_table", "source_table", "source_rows", "rows_loaded", "rows_rejected", "status")} for a in audit]}
    (REPORTS / "summary.json").write_text(json.dumps(summary, indent=2))
    bundle = {"dictionary": dictionary, "summary": summary,
              "reports": [{k: r.get(k) for k in ("id", "title", "question", "grain", "definitions", "chart", "sql", "columns", "rows", "file")} for r in reports]}
    (data_dir / "site_data.js").write_text("// Generated by run_all.py. Do not edit by hand.\nwindow.HRW = " + json.dumps(bundle, separators=(",", ":")) + ";\n")
    return summary
