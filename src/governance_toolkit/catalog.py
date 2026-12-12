"""Purview-inspired searchable Data Catalog generator combining policies and SQL lineage."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List, Tuple

from governance_toolkit.lineage import LineageResult, parse_sql_lineage
from governance_toolkit.masking import load_governance_policies


def build_data_catalog(
    policy_path: Path,
    sql_dir: Path,
    out_dir: Path,
) -> Tuple[Path, Path]:
    """Generate JSON and Markdown Data Catalog combining governance policies and lineage."""
    policies = load_governance_policies(policy_path)
    lineage: LineageResult = parse_sql_lineage(sql_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    catalog_entries: List[Dict[str, Any]] = []
    for ds_name, ds_cfg in policies.get("datasets", {}).items():
        catalog_entries.append(
            {
                "asset": ds_name,
                "kind": "governed_dataset",
                "owner": ds_cfg.get("owner", "unassigned"),
                "domain": ds_cfg.get("domain", "general"),
                "description": ds_cfg.get("description", ""),
                "columns": ds_cfg.get("columns", {}),
                "upstream": [],
                "downstream": [],
            }
        )

    for tbl in sorted(lineage.table_graph.nodes()):
        catalog_entries.append(
            {
                "asset": tbl,
                "kind": "sql_model_or_source",
                "owner": "analytics-engineering",
                "domain": "commercial-real-estate",
                "model_file": lineage.model_files.get(tbl, "source_table"),
                "upstream": sorted(lineage.table_graph.predecessors(tbl)),
                "downstream": sorted(lineage.table_graph.successors(tbl)),
            }
        )

    json_path = out_dir / "data_catalog.json"
    md_path = out_dir / "DATA_CATALOG.md"
    json_path.write_text(json.dumps({"assets": catalog_entries}, indent=2), encoding="utf-8")

    md_lines = [
        "# Enterprise Data Governance Catalog",
        "",
        "| Asset | Kind | Owner | Domain | Upstream | Downstream |",
        "| --- | --- | --- | --- | --- | --- |",
    ]
    for entry in catalog_entries:
        up = ", ".join(entry.get("upstream", [])) or "-"
        down = ", ".join(entry.get("downstream", [])) or "-"
        md_lines.append(
            f"| `{entry['asset']}` | {entry['kind']} | {entry['owner']} | "
            f"{entry['domain']} | {up} | {down} |"
        )
    md_path.write_text("\n".join(md_lines) + "\n", encoding="utf-8")
    return json_path, md_path
