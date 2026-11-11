import shutil
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from hrw import etl, generate, reports  # noqa: E402


@pytest.fixture(scope="session")
def built(tmp_path_factory):
    """Build the whole pipeline once into a temp folder so tests never touch the committed outputs."""
    d = tmp_path_factory.mktemp("hrw")
    source, warehouse = d / "source.db", d / "warehouse.db"
    counts = generate.generate(source)
    audit = etl.build_warehouse(warehouse, source)
    checks = etl.run_validations(warehouse, source)
    results = reports.run_reports(warehouse, d / "reports")
    return {"dir": d, "source": source, "warehouse": warehouse, "counts": counts,
            "audit": audit, "checks": checks, "reports": results}


@pytest.fixture()
def broken_copy(built, tmp_path):
    """A copy of the warehouse that tests are free to corrupt."""
    wh = tmp_path / "warehouse.db"
    shutil.copy(built["warehouse"], wh)
    return wh
