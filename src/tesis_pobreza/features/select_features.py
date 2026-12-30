"""Selección de predictoras ML (criterios relajados vs EDA econométrico)."""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from tesis_pobreza.models.config_m1 import (
    INGPC,
    METADATA_COLS,
    SEL_COR_MIN,
    SEL_COR_PAIR_MAX,
    SEL_EXCLUDE,
    SEL_MAX_FEATURES,
    TARGET,
    WEIGHT,
)
from tesis_pobreza.paths import RUTA_PRED_M1_ML


def _candidate_columns(df: pd.DataFrame) -> list[str]:
    skip_prefix = ("ln_ingpc_lag",)
    skip_suffix = tuple(f"_lag{k}" for k in range(1, 13))
    cols = []
    for col in df.columns:
        if col in METADATA_COLS or col in SEL_EXCLUDE:
            continue
        if col in {TARGET, INGPC, "ln_ingpc"}:
            continue
        if col.startswith(skip_prefix) or any(col.endswith(s) for s in skip_suffix):
            continue
        if df[col].dtype.kind not in "iufcb":
            continue
        valid = df[col].notna()
        if valid.sum() < 30 or df.loc[valid, col].nunique() <= 1:
            continue
        cols.append(col)
    return cols


def _weighted_corr(x: pd.Series, y: pd.Series, w: pd.Series) -> float:
    mask = x.notna() & y.notna() & w.notna()
    if mask.sum() < 30:
        return 0.0
    x, y, w = x[mask].astype(float), y[mask].astype(float), w[mask].astype(float)
    if not np.isfinite(x).all() or not np.isfinite(y).all():
        return 0.0
    w = w / w.sum()
    mx, my = np.average(x, weights=w), np.average(y, weights=w)
    cov = np.average((x - mx) * (y - my), weights=w)
    sx = np.sqrt(np.average((x - mx) ** 2, weights=w))
    sy = np.sqrt(np.average((y - my) ** 2, weights=w))
    if sx == 0 or sy == 0:
        return 0.0
    return float(cov / (sx * sy))


def select_ml_predictors(
    df: pd.DataFrame,
    save_path: Path | None = RUTA_PRED_M1_ML,
) -> list[str]:
    """Selecciona predictoras por correlación ponderada + filtro de colinealidad."""
    work = df.copy()
    if TARGET not in work.columns:
        work[TARGET] = np.log(work[INGPC].clip(lower=1e-6))

    w, y = work[WEIGHT], work[TARGET]
    cor_rows = []
    for col in _candidate_columns(work):
        r = _weighted_corr(work[col], y, w)
        cor_rows.append({"variable": col, "cor_ln_ingpc": r, "abs_cor": abs(r)})

    cor_df = pd.DataFrame(cor_rows).sort_values("abs_cor", ascending=False)
    cor_df = cor_df[cor_df["abs_cor"] >= SEL_COR_MIN]

    selected: list[str] = []
    for var in cor_df["variable"]:
        if len(selected) >= SEL_MAX_FEATURES:
            break
        if not selected:
            selected.append(var)
            continue
        if all(abs(_weighted_corr(work[var], work[kept], w)) <= SEL_COR_PAIR_MAX for kept in selected):
            selected.append(var)

    detail = cor_df.copy()
    detail["seleccionada"] = detail["variable"].isin(selected)
    detail["criterio"] = "ML relajado"
    if save_path is not None:
        save_path.parent.mkdir(parents=True, exist_ok=True)
        detail.to_csv(save_path, index=False)
    return selected


def load_or_select_predictors(df: pd.DataFrame) -> list[str]:
    """Carga CSV de predictoras si existe; si no, selecciona de nuevo."""
    if RUTA_PRED_M1_ML.exists():
        pred = pd.read_csv(RUTA_PRED_M1_ML)
        if "seleccionada" in pred.columns:
            cols = pred.loc[pred["seleccionada"] == True, "variable"].tolist()  # noqa: E712
        else:
            cols = pred["variable"].tolist()
        cols = [c for c in cols if c in df.columns]
        if cols:
            return cols
    return select_ml_predictors(df)
