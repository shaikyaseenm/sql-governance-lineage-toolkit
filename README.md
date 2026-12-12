# SQL Governance & Lineage Toolkit

![Python](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)
![NetworkX](https://img.shields.io/badge/Lineage-NetworkX-0284C7)
![SQLite](https://img.shields.io/badge/Profiling-SQLite%20EXPLAIN-003B57?logo=sqlite&logoColor=white)
![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)

## 1. Overview

`sql-governance-lineage-toolkit` is a unified data governance and SQL performance engineering toolkit built in Python. It extracts table-level and column-level lineage graphs from SQL transformation models (CTEs, views, joins), performs downstream impact analysis and Mermaid graph exports, lints SQL anti-patterns, benchmarks unindexed table scans against indexed sargable queries using live SQLite `EXPLAIN QUERY PLAN`, enforces YAML-driven RBAC PII masking, generates a searchable Purview-inspired Data Catalog, and includes reference Terraform IaC templates.
 
## 2. Objectives

- Automate table and column lineage discovery and blast-radius impact analysis across multi-layer SQL models.
- Detect non-sargable predicates and `SELECT *` anti-patterns statically while demonstrating index scan optimization empirically via `EXPLAIN QUERY PLAN`.
- Enforce least-privilege RBAC PII masking (`admin`, `analyst`, `viewer`) and consolidate metadata into Markdown and JSON data catalogs.

## 3. Key Features

- **SQL Table & Column Lineage (`lineage.py`):** Parses `CREATE VIEW`/`TABLE`, `WITH` CTEs, `FROM`/`JOIN` tables, and `SELECT` column aliases into `NetworkX` directed graphs (`19` column edges extracted on sample models) with downstream impact traversal and Mermaid exports.
- **Static SQL Linter (`profiler.py`):** Flags `SELECT *` (`SQL001`), leading-wildcard `LIKE '%...'` (`SQL002`), non-sargable functions wrapping filter columns (`SQL003`), and implicit comma joins (`SQL004`).
- **Live Query-Plan Profiler (`profiler.py`):** Generates a 2,500-row dataset in SQLite and contrasts `SCAN fact_lease_events` against `SEARCH fact_lease_events USING INDEX idx_lease_status_market`.
- **YAML RBAC PII Masking (`masking.py`):** Applies `none`, `redact`, `sha256_hash`, `partial_email`, and `partial_phone` strategies per role on Pandas DataFrames.
- **Governance Catalog & Reference IaC (`catalog.py`, `iac/terraform/`):** Produces `DATA_CATALOG.md` + `data_catalog.json` alongside AWS KMS/S3/IAM reference Terraform HCL.

## 4. Technologies and Tools Used

| Component | Technology | Role |
| --------- | ---------- | ---- |
| Lineage & Masking Core | Python 3.11+, NetworkX, Pandas | SQL parsing, graph traversal, column-level PII transformations |
| Policy & Reporting | PyYAML, `tabulate` | YAML classification policies and CLI tables |
| Query Plan Engine | SQLite 3 (`EXPLAIN QUERY PLAN`) | Live full-scan vs B-tree index search profiling |
| Reference IaC | Terraform HCL (`iac/terraform/`) | Governed S3 + KMS + IAM reader template (reference only) |
| Quality & CI | `pytest`, `flake8`, GitHub Actions | Automated testing and PEP 8 linting |

## 5. System Architecture & Data Flow

1. **SQL Transformation Models (`data/sample/sql_models/`):** Bronze-to-Gold SQL views and legacy anti-pattern queries.
2. **Lineage & Linter Engine:** Extracts table/column graphs into `lineage_manifest.json` and `lineage_graph.mmd`, while linting SQL rules.
3. **Query Profiler (`profile-sql`):** Executes unoptimized vs indexed queries on SQLite and reports `EXPLAIN QUERY PLAN` details and timings.
4. **Policy & Catalog Engine (`masking.py`, `catalog.py`):** Masks CSV records by role (`admin`, `analyst`, `viewer`) and builds `DATA_CATALOG.md`.

## 6. Project Architecture Diagram

```mermaid
flowchart LR
    SQL["SQL Models<br/>(01..05_*.sql)"] --> LIN["SQL Lineage Parser<br/>(Table & Column NetworkX)"]
    SQL --> LNT["Static SQL Linter<br/>(SQL001–SQL004)"]
    POL["Governance Policies YAML"] --> MSK["RBAC PII Masking<br/>(admin / analyst / viewer)"]
    POL --> CAT["Data Catalog Builder<br/>(JSON + DATA_CATALOG.md)"]
    LIN --> CAT
    PROF["SQLite EXPLAIN Profiler<br/>(SCAN vs INDEX SEARCH)"] --> OUT["Verified Governance Artifacts"]
    CAT --> OUT
```

## 7. Repository Structure

```text
sql-governance-lineage-toolkit/
├── .github/workflows/ci.yml
├── config/
│   └── governance_policies.yaml
├── data/sample/
│   ├── customers_pii.csv
│   └── sql_models/
│       ├── 01_silver_properties.sql
│       ├── 02_silver_leases.sql
│       ├── 03_gold_occupancy.sql
│       ├── 04_gold_market_summary.sql
│       └── 05_legacy_anti_patterns.sql
├── iac/terraform/
│   ├── main.tf
│   ├── outputs.tf
│   └── variables.tf
├── src/governance_toolkit/
│   ├── __init__.py
│   ├── __main__.py
│   ├── catalog.py
│   ├── cli.py
│   ├── lineage.py
│   ├── masking.py
│   └── profiler.py
├── tests/
│   └── test_governance_toolkit.py
├── .gitignore
├── LICENSE
├── pyproject.toml
├── README.md
└── requirements.txt
```

## 8. Dataset Information and Source

- `data/sample/sql_models/`: 5 synthetic CRE SQL models chaining `bronze_properties` & `bronze_leases` -> `silver_*` -> `gold_property_occupancy` -> `gold_market_summary`, plus `05_legacy_anti_patterns.sql`.
- `data/sample/customers_pii.csv`: 4 synthetic CRM records (`C-1001`..`C-1004`) using `@example.org`/`@example.net`/`@example.com` and `555-01xx` placeholder phone numbers for RBAC masking demos.

## 9. Prerequisites

- Python `3.11+` (verified locally on Python `3.13.0` and SQLite `3.45.3`)
- `pip` and `git`

## 10. Installation and Setup

```bash
git clone https://github.com/shaikyaseenm/sql-governance-lineage-toolkit.git
cd sql-governance-lineage-toolkit
python -m venv .venv
python -m pip install -r requirements.txt pytest flake8
```

## 11. Configuration

Data classifications (`PUBLIC`, `INTERNAL`, `CONFIDENTIAL`, `PII`) and per-role masking strategies (`none`, `redact`, `sha256_hash`, `partial_email`, `partial_phone`) are configured in [config/governance_policies.yaml](config/governance_policies.yaml).

## 12. Database Setup

`profile-sql` creates a transient in-memory SQLite warehouse populated with synthetic lease rows (`--rows 2500`)—no manual setup needed.

## 13. Step-by-Step Execution Instructions

```bash
# 1. Extract SQL table/column lineage and inspect downstream blast radius
PYTHONPATH=src python -m governance_toolkit lineage --sql-dir data/sample/sql_models --impact bronze_leases --out-dir runtime/governance

# 2. Lint SQL models for anti-patterns
PYTHONPATH=src python -m governance_toolkit lint-sql --sql-dir data/sample/sql_models

# 3. Profile unoptimized scan vs indexed sargable query using EXPLAIN QUERY PLAN
PYTHONPATH=src python -m governance_toolkit profile-sql --rows 2500

# 4. Apply RBAC PII masking as analyst
PYTHONPATH=src python -m governance_toolkit apply-masking --policy config/governance_policies.yaml --input data/sample/customers_pii.csv --role analyst --out runtime/governance/masked_analyst.csv

# 5. Build JSON & Markdown Data Catalog
PYTHONPATH=src python -m governance_toolkit build-catalog --policy config/governance_policies.yaml --sql-dir data/sample/sql_models --out-dir runtime/governance
```

## 14. Usage Examples

Compare `viewer` vs `admin` masking output simply by changing `--role`:

```bash
PYTHONPATH=src python -m governance_toolkit apply-masking \
  --policy config/governance_policies.yaml \
  --input data/sample/customers_pii.csv \
  --role viewer \
  --out runtime/governance/masked_viewer.csv
```

## 15. Data Processing and Transformation Logic

- **CTE Column Resolution:** When a `SELECT` references a CTE alias (`lr.total_monthly_rent`), `lineage.py` resolves CTE aliases back to physical upstream tables (`silver_leases`) to preserve end-to-end column lineage.
- **Masking Determinism:** `sha256_hash` uses `HASH-<12-HEX>` so analysts can still join/group anonymized subjects without seeing raw names.

## 16. Testing and Validation

```bash
python -m flake8 src tests --max-line-length=100
PYTHONPATH=src python -m pytest -v
```

Verified local test results:
- `flake8`: exited `0` (0 warnings/errors)
- `pytest`: `4 passed` (`test_sql_table_and_column_lineage_and_impact`, `test_static_linter_and_explain_query_plan`, `test_rbac_pii_masking_across_roles`, `test_catalog_and_cli_commands`)

## 17. Expected Results

Verified lineage impact and profiling outputs:
- Downstream impact for `bronze_leases`: `['gold_market_summary', 'gold_property_occupancy', 'silver_leases']` (`19` column lineage edges extracted)
- Static linter findings on `05_legacy_anti_patterns.sql`: `SQL001`, `SQL002`, `SQL003`

## 18. Workflow & Output Examples

Actual verified outputs observed from CLI execution:

### `profile-sql --rows 2500`
| variant | rows_returned | elapsed_ms | query_plan |
| --- | ---: | ---: | --- |
| unoptimized_non_sargable | 125 | 2.825 | SCAN fact_lease_events |
| indexed_sargable_projection | 625 | 1.855 | SEARCH fact_lease_events USING INDEX idx_lease_status_market (status=? AND market=?) |

### `apply-masking --role analyst`
| customer_id | full_name | email | phone | account_tier | annual_contract_usd |
| --- | --- | --- | --- | --- | ---: |
| C-1001 | HASH-ef8d5e30f01f | al***@example.org | ***-***-0142 | Enterprise | 125000 |
| C-1002 | HASH-32e6d17be343 | de***@example.net | ***-***-0188 | MidMarket | 48000 |
| C-1003 | HASH-ab3d3731f7f5 | ha***@example.com | ***-***-0199 | Enterprise | 210000 |
| C-1004 | HASH-fc09708bc33c | li***@example.org | ***-***-0134 | SMB | 19500 |

## 19. Troubleshooting

- **Terraform Reference Templates (`iac/terraform/`):** Provided as declarative cloud IaC examples for KMS encryption, S3 public-access blocks, and IAM least-privilege roles; **not applied (`terraform apply`) to any live AWS account**.
- **Unknown Dataset Error in Masking:** Verify `--dataset` matches a top-level key under `datasets` in `config/governance_policies.yaml`.

## 20. Future Improvements

- Add `sqlglot` AST dialect adapter for Snowflake / BigQuery / T-SQL complex subqueries.
- Emit Microsoft Purview / OpenLineage JSON asset payloads directly from `build-catalog`.

## 21. License

This project is licensed under the MIT License — see [LICENSE](LICENSE) for details.
