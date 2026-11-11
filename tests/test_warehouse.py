import sqlite3

import pytest

from hrw import etl, generate


def test_all_validation_checks_pass(built):
    failed = {c.name: c.failures[:3] for c in built["checks"] if not c.passed}
    assert not failed, failed
    assert len(built["checks"]) == 6


def test_load_audit_balances_every_step(built):
    for step in built["audit"]:
        assert step["status"] == "OK", step
    con = sqlite3.connect(built["warehouse"])
    assert con.execute("SELECT COUNT(*) FROM etl_load_audit WHERE status <> 'OK'").fetchone()[0] == 0


def test_planted_defects_are_caught_exactly(built):
    con = sqlite3.connect(built["warehouse"])
    got = dict(((t, r), n) for t, r, n in con.execute(
        "SELECT source_table, rule_name, COUNT(*) FROM etl_dq_exception GROUP BY 1, 2"))
    assert got == {
        ("src_encounter", "duplicate_row"): 6,
        ("src_encounter", "end_before_start"): 4,
        ("src_appointment", "orphan_provider"): 5,
        ("src_billing_txn", "null_amount"): 7,
        ("src_patient_history", "duplicate_row"): 2,
    }
    # orphaned appointments are kept, pointed at the unknown member
    assert con.execute("SELECT COUNT(*) FROM fact_appointment WHERE provider_key = -1").fetchone()[0] == 5


def test_scd2_history_is_used_by_facts(built):
    con = sqlite3.connect(built["warehouse"])
    multi = con.execute("SELECT COUNT(*) FROM (SELECT patient_id FROM dim_patient GROUP BY patient_id HAVING COUNT(*) > 1)").fetchone()[0]
    assert multi > 100
    # some patients have encounters attached to more than one version of themselves
    split = con.execute("""SELECT COUNT(*) FROM (
        SELECT d.patient_id FROM fact_encounter f JOIN dim_patient d ON d.patient_key = f.patient_key
        GROUP BY d.patient_id HAVING COUNT(DISTINCT f.patient_key) > 1)""").fetchone()[0]
    assert split > 50


def test_every_dimension_has_unknown_member(built):
    con = sqlite3.connect(built["warehouse"])
    for table, key in [("dim_patient", "patient_key"), ("dim_provider", "provider_key"), ("dim_department", "department_key"),
                       ("dim_payer", "payer_key"), ("dim_diagnosis", "diagnosis_key")]:
        assert con.execute(f"SELECT COUNT(*) FROM {table} WHERE {key} = -1").fetchone()[0] == 1, table


@pytest.mark.parametrize("corruption, check_file", [
    ("DELETE FROM fact_encounter WHERE encounter_key = (SELECT MAX(encounter_key) FROM fact_encounter)", "v01_rowcount_reconciliation.sql"),
    ("UPDATE fact_appointment SET provider_key = 99999 WHERE appointment_key = 1", "v02_orphan_keys.sql"),
    ("UPDATE dim_patient SET is_current = 1 WHERE patient_key = (SELECT MIN(patient_key) FROM dim_patient d WHERE is_current = 0)", "v04_scd2_integrity.sql"),
    ("UPDATE fact_billing_txn SET amount = amount + 1 WHERE billing_txn_key = 1", "v05_amount_reconciliation.sql"),
])
def test_validations_catch_corruption(built, broken_copy, corruption, check_file):
    con = sqlite3.connect(broken_copy)
    con.execute(corruption)
    con.commit()
    con.close()
    results = {c.file: c for c in etl.run_validations(broken_copy, built["source"])}
    assert not results[check_file].passed, f"{check_file} should fail after: {corruption}"


def test_generator_is_deterministic(tmp_path, built):
    again = generate.generate(tmp_path / "again.db")
    assert again == built["counts"]
    a = sqlite3.connect(built["source"]).execute("SELECT SUM(amount) FROM src_billing_txn").fetchone()[0]
    b = sqlite3.connect(tmp_path / "again.db").execute("SELECT SUM(amount) FROM src_billing_txn").fetchone()[0]
    assert a == b


def test_synthetic_data_has_no_direct_identifiers(built):
    con = sqlite3.connect(built["source"])
    cols = {r[1].lower() for (t,) in con.execute("SELECT name FROM sqlite_master WHERE type='table'") for r in con.execute(f"PRAGMA table_info({t})")}
    for banned in ("ssn", "first_name", "last_name", "patient_name", "address", "phone", "email", "mrn"):
        assert not any(banned in c for c in cols), banned
