"""Fails if any committed text file mentions banned terms.

Two groups: (1) employer systems and tools that must not appear in this portfolio, and
(2) real vendor reporting-database table names. This project uses its own invented names.
"""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TEXT_SUFFIXES = {".py", ".sql", ".md", ".yml", ".yaml", ".txt", ".html", ".js", ".css", ".json", ".csv", ".svg", ".cfg", ".toml", ""}
SKIP_DIRS = {".git", "__pycache__", ".pytest_cache", ".venv"}
SKIP_TOP = {"data", "images"}  # SQLite files and PNG screenshots
THIS_FILE = Path(__file__).resolve()

BANNED_ANY_CASE = ["Northwell", "Soarian", "Sunrise", "Touchworks", "Teladoc", r"Power\s*BI", "Snowflake", "Azure", "Databricks", "SSRS", "Tableau Server"]
BANNED_EXACT = [r"\bSAS\b", r"\bAWS\b", r"\bHL7\b", r"\bDAX\b"]
VENDOR_TABLE_NAMES = [r"PAT_ENC", r"CLARITY_", r"HSP_", r"F_SCHED_APPT", r"\bZC_", r"\bPATIENT\b", r"ORDER_PROC", r"IDENTITY_ID",
                      r"DurableKey", r"PatientDim", r"EncounterFact", r"VisitFact", r"ProviderDim", r"DepartmentDim", r"DateDim",
                      r"BillingTransactionFact", r"BillingAccountFact"]

PATTERNS = [re.compile(p, re.IGNORECASE) for p in BANNED_ANY_CASE] + [re.compile(p) for p in BANNED_EXACT + VENDOR_TABLE_NAMES]


def text_files():
    for path in ROOT.rglob("*"):
        if path.is_dir() or path.resolve() == THIS_FILE:
            continue
        parts = path.relative_to(ROOT).parts
        if parts[0] in SKIP_TOP or any(part in SKIP_DIRS for part in parts):
            continue
        if path.suffix.lower() in TEXT_SUFFIXES:
            yield path


def test_scan_covers_the_repo():
    names = {p.relative_to(ROOT).as_posix() for p in text_files()}
    for must in ("README.md", "docs/index.html", "docs/data/site_data.js", "sql/etl/07_fact_encounter.sql", "metadata/warehouse.yml"):
        assert must in names


def test_no_banned_terms():
    hits = []
    for path in text_files():
        text = path.read_text(errors="ignore")
        for pat in PATTERNS:
            for m in pat.finditer(text):
                line = text.count("\n", 0, m.start()) + 1
                hits.append(f"{path.relative_to(ROOT)}:{line}: {m.group(0)!r}")
    assert not hits, "banned terms found:\n" + "\n".join(hits[:50])
