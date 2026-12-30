"""Extrapolación de predictoras cohorte-año hacia el futuro."""
from __future__ import annotations

import numpy as np
import pandas as pd

from tesis_pobreza.models.config_m1 import COHORT, TARGET, WEIGHT, Y_LAGS


def _linear_extrapolate(series: pd.Series, years: pd.Series, target_year: int) -> float:
    mask = series.notna() & years.notna()
    if mask.sum() == 0:
        return float("nan")
    if mask.sum() == 1:
        return float(series[mask].iloc[-1])

    x = years[mask].astype(float).values
    y = series[mask].astype(float).values
    if np.unique(x).size == 1:
        return float(y[-1])

    coef = np.polyfit(x, y, 1)
    return float(np.polyval(coef, target_year))


def build_projection_row(
    cohort_history: pd.DataFrame,
    predictors: list[str],
    target_year: int,
    *,
    ln_ingpc_lag1: float | None = None,
    ln_ingpc_lag2: float | None = None,
) -> dict:
    hist = cohort_history.sort_values("anio")
    row: dict = {
        COHORT: hist[COHORT].iloc[0],
        "anio": target_year,
    }

    for col in predictors:
        if col in hist.columns:
            row[col] = _linear_extrapolate(hist[col], hist["anio"], target_year)

    if ln_ingpc_lag1 is not None:
        row["ln_ingpc_lag1"] = ln_ingpc_lag1
    elif "ln_ingpc_lag1" in Y_LAGS:
        row["ln_ingpc_lag1"] = _linear_extrapolate(
            hist.get("ln_ingpc_lag1", hist[TARGET]), hist["anio"], target_year
        )

    if ln_ingpc_lag2 is not None:
        row["ln_ingpc_lag2"] = ln_ingpc_lag2
    elif "ln_ingpc_lag2" in Y_LAGS:
        row["ln_ingpc_lag2"] = _linear_extrapolate(
            hist.get("ln_ingpc_lag2", pd.Series(dtype=float)), hist["anio"], target_year
        )

    t0 = int(hist["anio"].min())
    row["t"] = target_year - t0 + 1
    row[WEIGHT] = float(hist[WEIGHT].iloc[-1])
    if "n_hogares_poblacion" in hist.columns:
        row["n_hogares_poblacion"] = float(hist["n_hogares_poblacion"].iloc[-1])

    return row


def extrapolate_cohort_year(
    annual_panel: pd.DataFrame,
    predictors: list[str],
    target_year: int,
    cohort_preds: pd.DataFrame | None = None,
) -> pd.DataFrame:
    """Proyecta una fila por cohorte en target_year."""
    pred_map: dict[tuple[str, int], float] = {}
    if cohort_preds is not None:
        for _, r in cohort_preds.iterrows():
            pred_map[(str(r[COHORT]), int(r["anio"]))] = float(r["ln_ingpc_pred"])

    rows = []
    for cohort, grp in annual_panel.groupby(COHORT, sort=False):
        hist = grp[grp["anio"] < target_year]
        if hist.empty:
            continue

        lag1 = pred_map.get((str(cohort), target_year - 1))
        lag2 = pred_map.get((str(cohort), target_year - 2))
        if lag1 is None and target_year - 1 in hist["anio"].values:
            obs = hist.loc[hist["anio"] == target_year - 1, TARGET]
            if len(obs):
                lag1 = float(obs.iloc[0])
        if lag2 is None and target_year - 2 in hist["anio"].values:
            obs = hist.loc[hist["anio"] == target_year - 2, TARGET]
            if len(obs):
                lag2 = float(obs.iloc[0])

        rows.append(
            build_projection_row(
                hist,
                predictors,
                target_year,
                ln_ingpc_lag1=lag1,
                ln_ingpc_lag2=lag2,
            )
        )

    return pd.DataFrame(rows)
