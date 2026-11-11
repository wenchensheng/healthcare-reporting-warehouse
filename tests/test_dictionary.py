import json
from pathlib import Path

from hrw import dictionary

ROOT = Path(__file__).resolve().parents[1]


def test_metadata_matches_real_tables(built):
    meta = dictionary.load_metadata()
    real = dictionary.db_columns(built["source"], built["warehouse"])
    documented = {t["name"]: [c["name"] for c in t["columns"]] for t in meta["tables"]}
    assert set(documented) == set(real), f"undocumented: {set(real) - set(documented)}, missing: {set(documented) - set(real)}"
    for name, cols in documented.items():
        assert cols == [c for c, _ in real[name]], f"{name}: metadata columns differ from the table"


def test_every_column_has_a_description_and_fks_resolve():
    meta = dictionary.load_metadata()
    names = {t["name"] for t in meta["tables"]}
    for t in meta["tables"]:
        assert t.get("grain") and t.get("description"), t["name"]
        for c in t["columns"]:
            assert c.get("description"), f"{t['name']}.{c['name']}"
            if c.get("role") == "FK":
                assert c.get("references") in names, f"{t['name']}.{c['name']}"


def test_published_dictionary_is_current(built):
    fresh = dictionary.build_dictionary(built["source"], built["warehouse"])
    published = json.loads((ROOT / "docs" / "data" / "dictionary.json").read_text())
    assert published == fresh, "docs/data/dictionary.json is stale; run python run_all.py"


def test_readme_erd_matches_metadata(built):
    erd = dictionary.mermaid_erd(dictionary.build_dictionary(built["source"], built["warehouse"]))
    assert erd in (ROOT / "README.md").read_text(), "README Mermaid ERD is out of date with metadata/warehouse.yml"
