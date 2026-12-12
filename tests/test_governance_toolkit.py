"""Tests for SQL lineage, static linting, live EXPLAIN profiling, RBAC masking, and catalog."""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

from governance_toolkit.catalog import build_data_catalog
from governance_toolkit.cli import main
from governance_toolkit.lineage import downstream_impact, export_mermaid, parse_sql_lineage
from governance_toolkit.masking import apply_rbac_masking, load_governance_policies
from governance_toolkit.profiler import lint_sql_directory, run_query_plan_profile


def test_sql_table_and_column_lineage_and_impact() -> None:
    root = Path(__file__).resolve().parents[1]
    res = parse_sql_lineage(root / "data" / "sample" / "sql_models")

    impacted = downstream_impact(res.table_graph, "bronze_leases")
    assert impacted == [
        "gold_market_summary",
        "gold_property_occupancy",
        "silver_leases",
    ]
    assert res.column_graph.has_edge(
        "bronze_leases.monthly_rent_usd", "silver_leases.monthly_rent_usd"
    )
    assert res.column_graph.has_edge(
        "gold_property_occupancy.total_monthly_rent",
        "gold_market_summary.market_monthly_rent",
    )

    mermaid = export_mermaid(res.table_graph)
    assert "flowchart LR" in mermaid
    assert "bronze_leases" in mermaid


def test_static_linter_and_explain_query_plan() -> None:
    root = Path(__file__).resolve().parents[1]
    findings = lint_sql_directory(root / "data" / "sample" / "sql_models")
    rule_ids = {f.rule_id for f in findings}
    assert {"SQL001", "SQL002", "SQL003"}.issubset(rule_ids)

    profile = run_query_plan_profile(row_count=2000)
    by_var = {row["variant"]: row for row in profile}
    assert "SCAN fact_lease_events" in by_var["unoptimized_non_sargable"]["query_plan"]
    assert "SEARCH fact_lease_events USING INDEX" in (
        by_var["indexed_sargable_projection"]["query_plan"]
    )


def test_rbac_pii_masking_across_roles() -> None:
    root = Path(__file__).resolve().parents[1]
    policies = load_governance_policies(root / "config" / "governance_policies.yaml")
    df = pd.read_csv(root / "data" / "sample" / "customers_pii.csv")

    admin_df = apply_rbac_masking(df, policies, "customers_pii", "admin")
    assert admin_df.loc[0, "email"] == "alice.mercer@example.org"
    assert admin_df.loc[0, "full_name"] == "Alice Mercer"

    analyst_df = apply_rbac_masking(df, policies, "customers_pii", "analyst")
    assert str(analyst_df.loc[0, "full_name"]).startswith("HASH-")
    assert analyst_df.loc[0, "email"] == "al***@example.org"
    assert analyst_df.loc[0, "phone"] == "***-***-0142"

    viewer_df = apply_rbac_masking(df, policies, "customers_pii", "viewer")
    assert viewer_df.loc[0, "email"] == "***REDACTED***"
    assert viewer_df.loc[0, "annual_contract_usd"] == "***REDACTED***"
    assert viewer_df.loc[0, "customer_id"] == "C-1001"


def test_catalog_and_cli_commands(tmp_path: Path) -> None:
    root = Path(__file__).resolve().parents[1]
    out_dir = tmp_path / "gov_out"

    j_path, m_path = build_data_catalog(
        root / "config" / "governance_policies.yaml",
        root / "data" / "sample" / "sql_models",
        out_dir,
    )
    catalog = json.loads(j_path.read_text(encoding="utf-8"))
    assert len(catalog["assets"]) >= 6
    assert m_path.exists()

    assert main(
        [
            "lineage",
            "--sql-dir",
            str(root / "data" / "sample" / "sql_models"),
            "--out-dir",
            str(out_dir),
        ]
    ) == 0
    assert main(["lint-sql", "--sql-dir", str(root / "data" / "sample" / "sql_models")]) == 0
    assert main(["profile-sql", "--rows", "1000"]) == 0
    assert main(
        [
            "apply-masking",
            "--policy",
            str(root / "config" / "governance_policies.yaml"),
            "--input",
            str(root / "data" / "sample" / "customers_pii.csv"),
            "--role",
            "analyst",
            "--out",
            str(out_dir / "masked.csv"),
        ]
    ) == 0
