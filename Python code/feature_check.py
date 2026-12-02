"""Summarize the final model inputs, one row per feature, for cross-site comparison.

Runs the same `_prepare_features()` used by local_training.py and the evaluation
script, so the summary reflects exactly what the model receives. The output contains
feature-level summaries only (no patient-level rows).

Place this file in the same folder as local_training.py.

Example:
    python feature_check.py --data-path "Q:/.../gc_case_control_features_ccf.csv" \
        --target-column Cohort --drop-columns person_id --output feature_check_CCF.xlsx
"""

from __future__ import annotations

import argparse
import hashlib

import numpy as np
import pandas as pd

from validate_model import _prepare_features  # same preprocessing as training/evaluation


def _hash(value: str) -> float:
    """Same hash as _prepare_features, then float32 as fed to the model."""
    return float(np.float32(float(int(hashlib.md5(value.encode("utf-8")).hexdigest()[:8], 16))))


def feature_check(
        raw: pd.DataFrame,
        target_col: str = "Cohort",
        drop_cols: tuple[str, ...] = ("person_id",),
        max_levels: int = 15,
) -> pd.DataFrame:
    """Feature-level summary of the final model input; no patient rows are returned."""
    X_raw = raw.drop(columns=[c for c in (target_col, *drop_cols) if c in raw.columns])
    X = _prepare_features(X_raw)  # exactly what the model receives

    rows = []
    for col in X.columns:
        r, x = X_raw[col], X[col]
        raw_missing = r.isna()

        # Encoding path: same 95% rule as _prepare_features
        if pd.api.types.is_numeric_dtype(r):
            path, text = "numeric (as read)", None
        else:
            text = r.astype(str).str.strip().str.lower().replace({"": np.nan, "nan": np.nan})
            share_numeric = pd.to_numeric(text, errors="coerce").notna().mean()
            path = "numeric (converted from text)" if share_numeric >= 0.95 else "hashed"

        # Category levels: raw value = value the model receives (low-cardinality features only)
        levels = ""
        if path == "hashed":
            vc = text.dropna().value_counts()
            if vc.size <= max_levels:
                levels = "; ".join(f"{v} = {_hash(v):.0f}" for v in vc.index)
            else:
                levels = f"{vc.size} levels (not listed)"
        elif r.nunique(dropna=True) <= max_levels:
            levels = "; ".join(map(str, sorted(pd.unique(x.dropna()))))

        numeric = path != "hashed"
        rows.append({
            "Feature": col,
            "Read dtype": str(r.dtype),
            "Encoding path": path,
            "Missing % (model input)": round(100 * x.isna().mean(), 1),
            "Coerced to missing (n)": int(
                (x.isna() & ~raw_missing).sum()) if path == "numeric (converted from text)" else 0,
            "Unique values": int(r.nunique(dropna=True)),
            "Levels (raw = encoded)": levels,
            # percentiles instead of min/max, which are single-patient values
            "P1": x.quantile(0.01) if numeric else np.nan,
            "Median": x.median() if numeric else np.nan,
            "P99": x.quantile(0.99) if numeric else np.nan,
        })

    out = pd.DataFrame(rows)
    # Columns to be filled in manually by each site
    for col in ("Source variable", "Units", "Comments"):
        out[col] = ""
    return out


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Feature-level summary of final model inputs.")
    parser.add_argument("--data-path", required=True, help="CSV used for training or evaluation.")
    parser.add_argument("--target-column", default="Cohort")
    parser.add_argument("--drop-columns", default="person_id", help="Comma-separated columns to drop.")
    parser.add_argument("--max-levels", type=int, default=15, help="List category values only up to this many levels.")
    parser.add_argument("--output", default="feature_check.xlsx", help="Output file (.xlsx or .csv).")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    raw = pd.read_csv(args.data_path, na_values=["NA"], keep_default_na=True)  # same as training
    drop_cols = tuple(c.strip() for c in args.drop_columns.split(",") if c.strip())
    check = feature_check(raw, args.target_column, drop_cols, args.max_levels)

    if args.output.lower().endswith(".csv"):
        check.to_csv(args.output, index=False)
    else:
        check.to_excel(args.output, index=False)

    n_by_path = check["Encoding path"].value_counts().to_dict()
    print(f"Features: {len(check)} | {n_by_path}")
    print(f"Saved: {args.output}")


if __name__ == "__main__":
    main()
