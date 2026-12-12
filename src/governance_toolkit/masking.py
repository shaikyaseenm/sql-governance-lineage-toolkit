"""YAML-driven RBAC PII masking engine for tabular datasets."""

from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Any, Dict

import pandas as pd
import yaml


def load_governance_policies(policy_path: Path) -> Dict[str, Any]:
    """Load dataset classification and RBAC masking policy YAML."""
    if not policy_path.exists():
        raise FileNotFoundError(f"Policy file not found: {policy_path}")
    return yaml.safe_load(policy_path.read_text(encoding="utf-8")) or {}


def _mask_value(val: Any, strategy: str) -> Any:
    if pd.isna(val) or strategy == "none":
        return val
    text = str(val)
    if strategy == "redact":
        return "***REDACTED***"
    if strategy == "sha256_hash":
        return f"HASH-{hashlib.sha256(text.encode('utf-8')).hexdigest()[:12]}"
    if strategy == "partial_email":
        if "@" not in text:
            return "***"
        local, domain = text.split("@", 1)
        prefix = local[:2] if len(local) >= 2 else local[:1]
        return f"{prefix}***@{domain}"
    if strategy == "partial_phone":
        digits = "".join(ch for ch in text if ch.isdigit())
        return f"***-***-{digits[-4:]}" if len(digits) >= 4 else "***"
    raise ValueError(f"Unsupported masking strategy: {strategy}")


def apply_rbac_masking(
    df: pd.DataFrame,
    policies: Dict[str, Any],
    dataset_name: str,
    role: str,
) -> pd.DataFrame:
    """Apply column masking rules for `role` against a DataFrame copy."""
    ds_cfg = policies.get("datasets", {}).get(dataset_name)
    if ds_cfg is None:
        raise KeyError(f"Dataset '{dataset_name}' not found in governance policies.")

    masked = df.copy()
    for col, col_cfg in ds_cfg.get("columns", {}).items():
        if col not in masked.columns:
            continue
        strategies = col_cfg.get("strategies", {})
        strategy = strategies.get(role, "redact")
        if strategy == "none":
            continue
        masked[col] = masked[col].apply(lambda v, st=strategy: _mask_value(v, st))
    return masked
