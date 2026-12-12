"""Static SQL anti-pattern linter and live SQLite EXPLAIN QUERY PLAN benchmark."""

from __future__ import annotations

import re
import sqlite3
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List


@dataclass
class LintFinding:
    """Single SQL anti-pattern finding."""

    file_name: str
    severity: str
    rule_id: str
    message: str


def lint_sql_text(file_name: str, sql: str) -> List[LintFinding]:
    """Check SQL text for common warehouse performance and readability anti-patterns."""
    findings: List[LintFinding] = []
    if re.search(r"\bSELECT\s+\*", sql, re.IGNORECASE):
        findings.append(
            LintFinding(
                file_name=file_name,
                severity="WARN",
                rule_id="SQL001",
                message="Avoid SELECT *; project explicit columns to reduce scan I/O.",
            )
        )
    if re.search(r"\bLIKE\s+'%[^']*'", sql, re.IGNORECASE):
        findings.append(
            LintFinding(
                file_name=file_name,
                severity="WARN",
                rule_id="SQL002",
                message="Leading-wildcard LIKE '%...' prevents B-tree index range scans.",
            )
        )
    if re.search(
        r"\bWHERE\b[\s\S]*\b(?:UPPER|LOWER|TRIM|SUBSTR|DATE)\s*\([A-Za-z0-9_.]+\)",
        sql,
        re.IGNORECASE,
    ):
        findings.append(
            LintFinding(
                file_name=file_name,
                severity="WARN",
                rule_id="SQL003",
                message="Function applied to filter column makes predicate non-sargable.",
            )
        )
    if re.search(r"\bFROM\s+[A-Za-z0-9_.]+(?:\s+[A-Za-z0-9_]+)?\s*,\s*[A-Za-z0-9_.]+", sql, re.I):
        findings.append(
            LintFinding(
                file_name=file_name,
                severity="FAIL",
                rule_id="SQL004",
                message="Comma-separated implicit join detected; use explicit JOIN ... ON.",
            )
        )
    return findings


def lint_sql_directory(sql_dir: Path) -> List[LintFinding]:
    """Run static SQL linter across all `.sql` files in `sql_dir`."""
    all_findings: List[LintFinding] = []
    for path in sorted(sql_dir.glob("*.sql")):
        all_findings.extend(lint_sql_text(path.name, path.read_text(encoding="utf-8")))
    return all_findings


def run_query_plan_profile(row_count: int = 2500) -> List[Dict[str, Any]]:
    """Benchmark unindexed full table scan vs indexed sargable SQL query using EXPLAIN."""
    conn = sqlite3.connect(":memory:")
    try:
        conn.execute(
            """
            CREATE TABLE fact_lease_events (
                lease_id TEXT PRIMARY KEY,
                market TEXT NOT NULL,
                status TEXT NOT NULL,
                tenant_name TEXT NOT NULL,
                monthly_rent_usd REAL NOT NULL
            )
            """
        )
        markets = ["Austin", "Dallas", "Houston", "San Antonio"]
        statuses = ["ACTIVE", "EXPIRED", "PENDING", "TERMINATED"]
        rows = [
            (
                f"LSE-{i:05d}",
                markets[i % len(markets)],
                statuses[i % len(statuses)],
                f"Logistics Tenant {i}" if i % 20 == 0 else f"Enterprise Client {i}",
                10000.0 + (i % 50) * 500.0,
            )
            for i in range(row_count)
        ]
        conn.executemany(
            "INSERT INTO fact_lease_events VALUES (?, ?, ?, ?, ?)",
            rows,
        )
        conn.commit()

        unoptimized_sql = (
            "SELECT * FROM fact_lease_events "
            "WHERE UPPER(status) = 'ACTIVE' AND tenant_name LIKE '%Logistics%'"
        )
        plan_unopt = [
            r[3] for r in conn.execute(f"EXPLAIN QUERY PLAN {unoptimized_sql}").fetchall()
        ]
        t0 = time.perf_counter()
        unopt_rows = conn.execute(unoptimized_sql).fetchall()
        unopt_ms = round((time.perf_counter() - t0) * 1000.0, 3)

        conn.execute(
            "CREATE INDEX idx_lease_status_market ON fact_lease_events (status, market)"
        )
        optimized_sql = (
            "SELECT lease_id, market, monthly_rent_usd FROM fact_lease_events "
            "WHERE status = 'ACTIVE' AND market = 'Austin'"
        )
        plan_opt = [
            r[3] for r in conn.execute(f"EXPLAIN QUERY PLAN {optimized_sql}").fetchall()
        ]
        t1 = time.perf_counter()
        opt_rows = conn.execute(optimized_sql).fetchall()
        opt_ms = round((time.perf_counter() - t1) * 1000.0, 3)

        return [
            {
                "variant": "unoptimized_non_sargable",
                "rows_returned": len(unopt_rows),
                "elapsed_ms": unopt_ms,
                "query_plan": " | ".join(plan_unopt),
            },
            {
                "variant": "indexed_sargable_projection",
                "rows_returned": len(opt_rows),
                "elapsed_ms": opt_ms,
                "query_plan": " | ".join(plan_opt),
            },
        ]
    finally:
        conn.close()
