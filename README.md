# Healthcare Reporting Warehouse

[![CI](https://github.com/wenchensheng/healthcare-reporting-warehouse/actions/workflows/ci.yml/badge.svg)](https://github.com/wenchensheng/healthcare-reporting-warehouse/actions/workflows/ci.yml)

**A small hospital reporting warehouse built the way clinical reporting teams build them:** a normalized source layer, SQL ETL into a star schema, validation checks that run as tests, and 10 documented reports that health systems request every month.

**Live site:** https://wenchensheng.github.io/healthcare-reporting-warehouse/ (searchable data dictionary, ERD, and report gallery; works on a phone)

![Site screenshots: desktop and phone](images/site_screens.png)

> **Disclaimer.** This is an independent educational model. Every row is synthetic, generated from a fixed random seed, and describes no real patient, provider, or organization. Table and column names are my own generic inventions (`src_encounter`, `dim_patient`, `fact_encounter`, ...). They are **not** Epic's Clarity or Caboodle schema, and this project is not affiliated with or endorsed by Epic Systems Corporation. "Clarity-like" and "Caboodle-like" describe the general idea only: a normalized relational reporting copy, then a dimensional model built from it.

## The business problem

A health system's reporting team gets the same requests every month: readmissions for the quality committee, access and no-shows for ambulatory leaders, ED throughput and census for operations, denials and A/R for revenue cycle, wRVUs for physician leaders. When each request is a one-off query against normalized source tables, the numbers drift between reports and nobody can say which one is right.

This project shows the fix end to end:

1. **Model the data once.** Conformed dimensions (patient, provider, department, payer, date, diagnosis) shared by every fact table, each fact with a stated grain.
2. **Prove the load is right.** Every source row is either loaded or quarantined with a reason, and the dollars reconcile to the cent.
3. **Define every metric in writing.** Each report starts with its business question, grain, and definitions, so a reviewer can check the logic without reading the SQL.

## Architecture

```mermaid
flowchart LR
    G["hrw/generate.py<br/>seeded synthetic data"] --> S[("source.db<br/>Clarity-like source layer<br/>13 normalized src_ tables")]
    S --> E["sql/etl/*.sql<br/>10 ordered ETL scripts<br/>run by hrw/etl.py"]
    E --> Q["etl_dq_exception<br/>quarantine log"]
    E --> A["etl_load_audit"]
    E --> W[("warehouse.db<br/>Caboodle-like dimensional layer<br/>6 dims + 3 facts")]
    W --> V["sql/validation/*.sql<br/>6 checks, run as pytest"]
    W --> R["sql/reports/*.sql<br/>10 reports -> reports/*.csv"]
    M["metadata/warehouse.yml"] --> DD["data dictionary<br/>Markdown + JSON"]
    R --> P["docs/<br/>GitHub Pages site"]
    DD --> P
```

### Star schema

GitHub renders this diagram from `hrw/dictionary.py` output; it is collapsed below to keep this page readable. The site has a larger [SVG version](docs/assets/erd.svg).
<details>
<summary><strong>Full star-schema ERD (Mermaid) — click to expand</strong></summary>

```mermaid
erDiagram
    dim_patient ||--o{ fact_encounter : "patient_key"
    dim_provider ||--o{ fact_encounter : "provider_key"
    dim_department ||--o{ fact_encounter : "department_key"
    dim_payer ||--o{ fact_encounter : "payer_key"
    dim_diagnosis ||--o{ fact_encounter : "primary_diagnosis_key"
    dim_date ||--o{ fact_encounter : "start_date_key"
    dim_date ||--o{ fact_encounter : "end_date_key"
    dim_patient ||--o{ fact_appointment : "patient_key"
    dim_provider ||--o{ fact_appointment : "provider_key"
    dim_department ||--o{ fact_appointment : "department_key"
    dim_payer ||--o{ fact_appointment : "payer_key"
    dim_date ||--o{ fact_appointment : "appt_date_key"
    dim_date ||--o{ fact_appointment : "booked_date_key"
    fact_encounter |o--o{ fact_appointment : "encounter_key"
    fact_encounter |o--o{ fact_billing_txn : "encounter_key"
    dim_patient ||--o{ fact_billing_txn : "patient_key"
    dim_payer ||--o{ fact_billing_txn : "account_payer_key"
    dim_provider ||--o{ fact_billing_txn : "provider_key"
    dim_department ||--o{ fact_billing_txn : "department_key"
    dim_date ||--o{ fact_billing_txn : "service_date_key"
    dim_date ||--o{ fact_billing_txn : "post_date_key"
    dim_date {
        integer date_key PK
    }
    dim_patient {
        integer patient_key PK
        text patient_id UK
        text valid_from
        text valid_to
        integer is_current
    }
    dim_provider {
        integer provider_key PK
        text provider_id UK
    }
    dim_department {
        integer department_key PK
        text department_id UK
    }
    dim_payer {
        integer payer_key PK
        text payer_id UK
    }
    dim_diagnosis {
        integer diagnosis_key PK
        text dx_code UK
    }
    fact_encounter {
        integer encounter_key PK
        text encounter_id
        integer patient_key FK
        integer provider_key FK
        integer department_key FK
        integer payer_key FK
        integer primary_diagnosis_key FK
        integer start_date_key FK
        integer end_date_key FK
        real los_hours
        integer los_days
        integer is_still_in_house
        integer diagnosis_count
        integer order_count
        integer lab_order_count
        integer imaging_order_count
    }
    fact_appointment {
        integer appointment_key PK
        text appointment_id
        integer patient_key FK
        integer provider_key FK
        integer department_key FK
        integer payer_key FK
        integer appt_date_key FK
        integer booked_date_key FK
        integer encounter_key FK
        integer lead_days
        integer is_completed
        integer is_no_show
        integer is_cancelled
    }
    fact_billing_txn {
        integer billing_txn_key PK
        text txn_id
        text account_id
        integer encounter_key FK
        integer patient_key FK
        integer account_payer_key FK
        integer provider_key FK
        integer department_key FK
        integer service_date_key FK
        integer post_date_key FK
        real work_rvu
        real amount
        integer is_patient_payment
    }
```

</details>

| Table | Grain | Notes |
|---|---|---|
| `fact_encounter` | One row per encounter: inpatient stay, ED visit, office visit, or virtual visit | 33,523 rows; LOS, age, order and diagnosis counts |
| `fact_appointment` | One row per scheduled appointment, any final status | 31,600 rows; lead days, no-show and cancel flags, link to the resulting encounter |
| `fact_billing_txn` | One row per posted charge, payment, adjustment, or denial | 119,873 rows; balances are the sum of `amount` by account |
| `dim_patient` | One row per patient **per version** (SCD type 2) | 5,000 patients, 790 with a coverage or address change; facts join to the version valid on the event date |
| `dim_provider`, `dim_department`, `dim_payer`, `dim_diagnosis` | One row per member (type 1) | Each has a `-1` unknown member so orphaned references never drop rows |
| `dim_date` | One row per day, 2023-2026 | `yyyymmdd` smart key, fiscal year starting July 1 |

Full column-level documentation: [docs/data_dictionary.md](docs/data_dictionary.md), or search it on the live site.

## Key results (seeded run)

All numbers come from `python run_all.py` on the fixed seed. They describe the synthetic data, not any real organization.

| Area | Report | Result |
|---|---|---|
| Quality | 30-day readmissions | **14.3%** of 1,641 index discharges. Heart failure patients readmit at **22.1%** vs **11.3%** for everyone else. |
| Access | Third next available (proxy) | Lakeside Internal Medicine waits **6.9 days** vs **3.0-3.3** at the other two primary care clinics. |
| Access | No-shows | In-person **14.1%** vs virtual **5.6%**. Lakeside has the highest rate at **15.9%**, so the clinic with the longest waits also loses the most slots. |
| ED throughput | ED length of stay | Median **7.5 h** for admitted patients vs **3.8 h** for discharged patients; boarding gets worse every winter. |
| Capacity | Midnight census | ICU averages **61.9%** occupancy but went over its staffed beds on **75** nights in two years. |
| Revenue cycle | Denials by payer and reason | Birch HMO denies **13.9%** of claims vs **5.3%** for Medicare fee-for-service. Missing prior authorization is the top reason at 4 of 5 payers; $4.9M of charges were denied. |
| Revenue cycle | A/R aging | **$4.35M** open; **32.3%** is older than 120 days, and **58.2%** of self-pay balances are. |
| Productivity | wRVU per FTE | Primary care providers range from **86%** to **126%** of their specialty median. |
| Virtual care | Visit mix | Behavioral health delivers **54.8%** of visits by video or audio (2025 H2) vs **14-23%** elsewhere. |
| Utilization | Top diagnoses | Hypertension (I10) leads with 5,122 encounters; heart failure (I50.9) is the top inpatient diagnosis. |

## Report catalog

Each file in `sql/reports/` starts with a header comment (title, business question, grain, definitions, chart spec) that the site reads, so the documentation and the SQL can't drift apart.

| # | Report | SQL | Output |
|---|---|---|---|
| 1 | 30-day all-cause readmissions, overall and heart failure | [r01](sql/reports/r01_readmissions_30d.sql) | [csv](reports/r01_readmissions_30d.csv) |
| 2 | Access: third next available (approximation) and lead days | [r02](sql/reports/r02_access_third_next_available.sql) | [csv](reports/r02_access_third_next_available.csv) |
| 3 | No-show rate by clinic and modality | [r03](sql/reports/r03_no_show_rate.sql) | [csv](reports/r03_no_show_rate.csv) |
| 4 | ED length of stay, median and 90th percentile | [r04](sql/reports/r04_ed_length_of_stay.sql) | [csv](reports/r04_ed_length_of_stay.csv) |
| 5 | Inpatient midnight census, occupancy, admissions and discharges | [r05](sql/reports/r05_daily_census.sql) | [csv](reports/r05_daily_census.csv) |
| 6 | Claim denial rate by payer and reason | [r06](sql/reports/r06_denials_by_payer_reason.sql) | [csv](reports/r06_denials_by_payer_reason.csv) |
| 7 | Top primary diagnoses by setting | [r07](sql/reports/r07_top_diagnoses.sql) | [csv](reports/r07_top_diagnoses.csv) |
| 8 | Provider productivity, wRVU per FTE vs specialty median | [r08](sql/reports/r08_provider_productivity.sql) | [csv](reports/r08_provider_productivity.csv) |
| 9 | Virtual vs in-person visit mix | [r09](sql/reports/r09_virtual_mix.sql) | [csv](reports/r09_virtual_mix.csv) |
| 10 | Accounts receivable aging by financial class | [r10](sql/reports/r10_ar_aging.sql) | [csv](reports/r10_ar_aging.csv) |

A few definitions worth calling out:

- **Readmissions** match on the natural key `patient_id`, not `patient_key`. With SCD type 2, one person can have several surrogate keys, and matching on the key would miss readmissions that cross a coverage change.
- **Third next available** normally comes from provider schedule templates, which this model does not have. The proxy is the 25th-percentile lead time of in-person bookings, and the report says so.
- **Denial rate** uses each claim's first payer response, so a denial that is later overturned on appeal still counts as an initial denial.

## Data quality

The generator plants defects on purpose. The ETL catches every one, and `tests/test_warehouse.py` asserts the exact counts.

| Defect planted in the source | Rule | What the ETL does |
|---|---|---|
| 6 encounters copied twice | `duplicate_row` | Loads one copy, logs the extra |
| 4 encounters that end before they start | `end_before_start` | Rejects and logs |
| 5 appointments pointing at a provider that doesn't exist | `orphan_provider` | Loads against the `-1` unknown provider and logs |
| 7 charges with a NULL amount | `null_amount` | Rejects and logs |
| 2 duplicate patient-history rows | `duplicate_row` | Builds SCD2 versions from distinct rows, logs the extra |

Validation queries in `sql/validation/` each return zero rows when healthy:

| Check | What it proves |
|---|---|
| Row-count reconciliation | source rows = loaded + rejected, for every fact and dimension |
| Orphan keys | every fact foreign key resolves to a dimension row |
| Duplicates | natural keys are unique in facts and type 1 dimensions |
| SCD2 integrity | one current row per patient, no gaps or overlaps, facts point at the version valid on their date |
| Dollar reconciliation | posted dollars by transaction type match the source to the cent |
| Business rules | no negative LOS, completed appointments link to an encounter, no-shows don't |

The tests also corrupt a copy of the warehouse (delete a row, break a key, double-flag a current version, change a dollar amount) and confirm the matching check fails, so the checks are tested too.

## How to run

Requires Python 3.10+ (SQLite ships with Python).

```bash
git clone https://github.com/wenchensheng/healthcare-reporting-warehouse.git
cd healthcare-reporting-warehouse
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python run_all.py          # generate -> ETL -> validate -> reports -> dictionary -> site data (~10 s)
```

Then open `docs/index.html` in a browser, or serve it with `python -m http.server -d docs`.

Tests and the browser check:

```bash
pip install -r requirements-dev.txt
ruff check hrw tests scripts run_all.py    # lint
pytest                                     # 21 tests: validations, defects, reports, dictionary, banned-term scan
python -m playwright install chromium      # or pass --chrome /path/to/chrome below
python scripts/screenshot.py               # desktop + phone: no JS errors, search works, saves images/
```

[`.github/workflows/ci.yml`](.github/workflows/ci.yml) runs ruff and pytest on Python 3.10–3.13 for every push and pull request.

To publish the site, enable GitHub Pages on the `main` branch with the `/docs` folder. It uses relative paths and has no build step.

## Project structure

```
healthcare-reporting-warehouse/
├── run_all.py                    # one command: generate -> ETL -> validate -> reports -> docs
├── hrw/
│   ├── generate.py               # seeded synthetic source data + planted defects
│   ├── etl.py                    # runs sql/etl in order, writes the load audit, runs validations
│   ├── reports.py                # runs sql/reports, parses header comments, writes CSVs
│   ├── dictionary.py             # metadata YAML -> Markdown + JSON + Mermaid ERD
│   ├── erd.py                    # SVG ERD for the site
│   └── site.py                   # docs/data/site_data.js + reports/summary.json
├── sql/
│   ├── source_ddl.sql            # Clarity-like source layer (13 src_ tables)
│   ├── etl/                      # 00_setup ... 09_fact_billing_txn
│   ├── validation/               # v01 ... v06, each returns zero rows when healthy
│   └── reports/                  # r01 ... r10, each with a documented header
├── metadata/warehouse.yml        # data dictionary source of truth
├── reports/                      # r01 ... r10 CSV outputs + summary.json
├── docs/                         # GitHub Pages site (index.html, assets/, data/, data_dictionary.md)
├── images/                       # screenshots from scripts/screenshot.py
├── scripts/screenshot.py         # headless Chrome check at desktop and phone sizes
├── tests/                        # pytest: warehouse, reports, dictionary, banned-term scan
├── data/                         # source.db + warehouse.db (built locally, git-ignored)
├── requirements.txt / requirements-dev.txt
├── pyproject.toml                # ruff config
├── .github/workflows/ci.yml      # CI: ruff + pytest
└── LICENSE
```

## Skills demonstrated

| Skill | Where it shows |
|---|---|
| Relational source modeling (Clarity-like concepts) | `sql/source_ddl.sql`: patients, encounters, appointments, diagnoses, orders, billing accounts and transactions |
| Dimensional modeling (Caboodle-like concepts) | Conformed dimensions, stated grain per fact, surrogate keys, unknown members, degenerate dimensions |
| Slowly changing dimensions | `sql/etl/06_dim_patient_scd2.sql` builds type 2 history with window functions; facts join as of event date |
| ETL in SQL | `sql/etl/`: ordered scripts with dedupe, quarantine, and a load audit table |
| Data validation | `sql/validation/` reconciliation, orphan, duplicate, SCD2, and dollar checks wired into pytest |
| Healthcare metrics | Readmissions, access, no-shows, ED LOS, census, denials, A/R aging, wRVU productivity, virtual mix |
| Advanced SQL | CTEs, `ROW_NUMBER`/`LEAD`/`COUNT() OVER`, percentiles without built-ins, recursive date spine, correlated `EXISTS` |
| Documentation | Metadata-driven data dictionary (YAML to Markdown and JSON), report headers with definitions, Mermaid and SVG ERDs |
| Python | Seeded data generator, ETL runner, report runner, static site bundle, Playwright browser test |

## About

Built by **Chensheng Wen** ([@wenchensheng](https://github.com/wenchensheng)), a BI and healthcare data analyst who holds Epic Cogito, Clarity, Caboodle, and Clinical and Revenue Data Model certifications. This repo shows the same ideas on fully synthetic data with an original schema.

ICD-10-CM codes and CPT-style service codes appear as public reference codes. RVU-like weights, charges, payers, and plan names are illustrative and fictional. Volumes are scaled down to about 5,000 patients, so compare providers and clinics with each other, not with national benchmarks.

## License

[MIT](LICENSE)
