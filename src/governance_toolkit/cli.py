"""CLI entrypoint for the SQL Governance, Lineage & Profiling Toolkit."""

from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd
from tabulate import tabulate

from governance_toolkit.catalog import build_data_catalog
from governance_toolkit.lineage import (
    downstream_impact,
    export_lineage_manifest,
    parse_sql_lineage,
)
from governance_toolkit.masking import apply_rbac_masking, load_governance_policies
from governance_toolkit.profiler import lint_sql_directory, run_query_plan_profile


def build_parser() -> argparse.ArgumentParser:
    """Create CLI argument parser."""
    parser = argparse.ArgumentParser(description="SQL Governance & Lineage Toolkit CLI")
    sub = parser.add_subparsers(dest="command", required=True)

    p_lin = sub.add_parser("lineage")
    p_lin.add_argument("--sql-dir", default="data/sample/sql_models")
    p_lin.add_argument("--impact", default="bronze_leases")
    p_lin.add_argument("--out-dir", default="runtime/governance")

    p_lint = sub.add_parser("lint-sql")
    p_lint.add_argument("--sql-dir", default="data/sample/sql_models")

    p_prof = sub.add_parser("profile-sql")
    p_prof.add_argument("--rows", type=int, default=2500)

    p_mask = sub.add_parser("apply-masking")
    p_mask.add_argument("--policy", default="config/governance_policies.yaml")
    p_mask.add_argument("--dataset", default="customers_pii")
    p_mask.add_argument("--input", required=True)
    p_mask.add_argument("--role", required=True, choices=["admin", "analyst", "viewer"])
    p_mask.add_argument("--out", default="runtime/governance/masked.csv")

    p_cat = sub.add_parser("build-catalog")
    p_cat.add_argument("--policy", default="config/governance_policies.yaml")
    p_cat.add_argument("--sql-dir", default="data/sample/sql_models")
    p_cat.add_argument("--out-dir", default="runtime/governance")

    return parser


def main(argv: list[str] | None = None) -> int:
    """CLI main function."""
    args = build_parser().parse_args(argv)

    if args.command == "lineage":
        res = parse_sql_lineage(Path(args.sql_dir))
        json_p, mmd_p = export_lineage_manifest(res, Path(args.out_dir))
        impacted = downstream_impact(res.table_graph, args.impact)
        edges = [{"source": u, "target": v} for u, v in sorted(res.table_graph.edges())]
        print("=== Table Lineage Edges ===")
        print(tabulate(edges, headers="keys", tablefmt="github"))
        print(f"\nDownstream impact for '{args.impact}': {impacted}")
        print(f"Column lineage edges extracted: {res.column_graph.number_of_edges()}")
        print(f"Artifacts: {json_p}, {mmd_p}")
        return 0

    if args.command == "lint-sql":
        findings = lint_sql_directory(Path(args.sql_dir))
        rows = [
            {
                "file": f.file_name,
                "severity": f.severity,
                "rule": f.rule_id,
                "message": f.message,
            }
            for f in findings
        ]
        print("=== Static SQL Lint Findings ===")
        print(tabulate(rows, headers="keys", tablefmt="github") if rows else "No lint issues.")
        return 0

    if args.command == "profile-sql":
        profile_rows = run_query_plan_profile(row_count=args.rows)
        print(f"=== SQLite EXPLAIN QUERY PLAN Benchmark ({args.rows} rows) ===")
        print(tabulate(profile_rows, headers="keys", tablefmt="github"))
        return 0

    if args.command == "apply-masking":
        policies = load_governance_policies(Path(args.policy))
        df = pd.read_csv(args.input)
        masked = apply_rbac_masking(df, policies, args.dataset, args.role)
        out_path = Path(args.out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        masked.to_csv(out_path, index=False)
        print(f"=== Masked Output (role={args.role}) ===")
        print(tabulate(masked.to_dict(orient="records"), headers="keys", tablefmt="github"))
        return 0

    if args.command == "build-catalog":
        j_p, m_p = build_data_catalog(
            Path(args.policy), Path(args.sql_dir), Path(args.out_dir)
        )
        print(f"Catalog generated: {j_p}, {m_p}")
        return 0

    return 1
