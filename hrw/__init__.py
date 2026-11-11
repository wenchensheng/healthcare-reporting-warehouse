"""Healthcare Reporting Warehouse: synthetic source -> SQL ETL -> star schema -> reports."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
SQL = ROOT / "sql"
REPORTS = ROOT / "reports"
DOCS = ROOT / "docs"
METADATA = ROOT / "metadata"
SOURCE_DB = DATA / "source.db"
WAREHOUSE_DB = DATA / "warehouse.db"
