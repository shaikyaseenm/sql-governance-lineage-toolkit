"""SQL table-level and column-level lineage extractor with NetworkX impact analysis."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Set, Tuple

import networkx as nx

CREATE_TARGET_RE = re.compile(
    r"CREATE\s+(?:OR\s+REPLACE\s+)?(?:VIEW|TABLE)\s+([A-Za-z_][A-Za-z0-9_.]*)",
    re.IGNORECASE,
)
CTE_DEF_RE = re.compile(
    r"(?:WITH|,)\s*([A-Za-z_][A-Za-z0-9_]*)\s+AS\s*\(",
    re.IGNORECASE,
)
FROM_JOIN_RE = re.compile(
    r"\b(?:FROM|JOIN)\s+([A-Za-z_][A-Za-z0-9_.]*)(?:\s+(?:AS\s+)?([A-Za-z_][A-Za-z0-9_]*))?",
    re.IGNORECASE,
)
SELECT_BLOCK_RE = re.compile(
    r"SELECT\s+(.*?)\s+FROM\s+",
    re.IGNORECASE | re.DOTALL,
)
COL_EXPR_RE = re.compile(
    r"([A-Za-z_][A-Za-z0-9_]*)\.([A-Za-z_][A-Za-z0-9_]*)"
)


@dataclass
class LineageResult:
    """Table and column lineage graphs built from SQL model files."""

    table_graph: nx.DiGraph
    column_graph: nx.DiGraph
    model_files: Dict[str, str]


def _strip_comments(sql: str) -> str:
    lines = [ln for ln in sql.splitlines() if not ln.lstrip().startswith("--")]
    return "\n".join(lines)


def _split_top_level_commas(expr: str) -> List[str]:
    parts: List[str] = []
    depth = 0
    buf: List[str] = []
    for ch in expr:
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth = max(0, depth - 1)
        elif ch == "," and depth == 0:
            parts.append("".join(buf).strip())
            buf = []
            continue
        buf.append(ch)
    if buf:
        parts.append("".join(buf).strip())
    return parts


def parse_sql_lineage(sql_dir: Path) -> LineageResult:
    """Parse all `.sql` files in `sql_dir` into table & column lineage graphs."""
    t_graph = nx.DiGraph()
    c_graph = nx.DiGraph()
    model_files: Dict[str, str] = {}

    for sql_file in sorted(sql_dir.glob("*.sql")):
        cleaned = _strip_comments(sql_file.read_text(encoding="utf-8"))
        tgt_match = CREATE_TARGET_RE.search(cleaned)
        if not tgt_match:
            continue
        target_table = tgt_match.group(1).lower()
        model_files[target_table] = sql_file.name
        t_graph.add_node(target_table)

        cte_names: Set[str] = {m.group(1).lower() for m in CTE_DEF_RE.finditer(cleaned)}
        alias_to_table: Dict[str, str] = {}
        upstream_tables: Set[str] = set()

        for fj in FROM_JOIN_RE.finditer(cleaned):
            raw_tbl = fj.group(1).lower()
            alias = (fj.group(2) or raw_tbl).lower()
            if alias in {"where", "group", "order", "on", "join", "left", "inner", "select"}:
                alias = raw_tbl
            alias_to_table[alias] = raw_tbl
            if raw_tbl not in cte_names and raw_tbl != target_table:
                upstream_tables.add(raw_tbl)
                t_graph.add_edge(raw_tbl, target_table, file=sql_file.name)

        # Extract column-level projections from the final SELECT block
        select_matches = list(SELECT_BLOCK_RE.finditer(cleaned))
        if select_matches:
            final_select = select_matches[-1].group(1)
            for item in _split_top_level_commas(final_select):
                as_match = re.search(r"\s+AS\s+([A-Za-z_][A-Za-z0-9_]*)$", item, re.IGNORECASE)
                target_col = as_match.group(1).lower() if as_match else item.split(".")[-1].lower()
                if not re.match(r"^[a-z_][a-z0-9_]*$", target_col):
                    continue
                tgt_node = f"{target_table}.{target_col}"
                c_graph.add_node(tgt_node)

                for col_ref in COL_EXPR_RE.finditer(item):
                    ref_alias, ref_col = col_ref.group(1).lower(), col_ref.group(2).lower()
                    src_tbl = alias_to_table.get(ref_alias, ref_alias)
                    if src_tbl in cte_names:
                        # Map CTE source columns to underlying physical upstream tables
                        for cte_src in upstream_tables:
                            c_graph.add_edge(f"{cte_src}.{ref_col}", tgt_node)
                    else:
                        c_graph.add_edge(f"{src_tbl}.{ref_col}", tgt_node)

    return LineageResult(table_graph=t_graph, column_graph=c_graph, model_files=model_files)


def downstream_impact(graph: nx.DiGraph, node: str) -> List[str]:
    """Return sorted downstream impacted nodes reachable from `node`."""
    norm = node.lower()
    if norm not in graph:
        return []
    return sorted(nx.descendants(graph, norm))


def export_mermaid(graph: nx.DiGraph) -> str:
    """Render a NetworkX lineage DiGraph as a Mermaid flowchart."""
    lines = ["flowchart LR"]
    for u, v in sorted(graph.edges()):
        u_id = re.sub(r"[^A-Za-z0-9_]", "_", u)
        v_id = re.sub(r"[^A-Za-z0-9_]", "_", v)
        lines.append(f'    {u_id}["{u}"] --> {v_id}["{v}"]')
    return "\n".join(lines)


def export_lineage_manifest(res: LineageResult, out_dir: Path) -> Tuple[Path, Path]:
    """Write JSON manifest and Mermaid diagram to `out_dir`."""
    out_dir.mkdir(parents=True, exist_ok=True)
    json_path = out_dir / "lineage_manifest.json"
    mmd_path = out_dir / "lineage_graph.mmd"

    payload: Dict[str, Any] = {
        "tables": sorted(res.table_graph.nodes()),
        "table_edges": [{"source": u, "target": v} for u, v in sorted(res.table_graph.edges())],
        "column_edges": [{"source": u, "target": v} for u, v in sorted(res.column_graph.edges())],
    }
    json_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    mmd_path.write_text(export_mermaid(res.table_graph), encoding="utf-8")
    return json_path, mmd_path
