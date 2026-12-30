"""Tests unitarios para el modelo lineal de referencia (OLS ponderado)."""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from tesis_pobreza.models.baseline_ols import (
    evaluate_ols_m1,
    evaluate_ols_m2,
    fit_weighted_ols,
)
from tesis_pobreza.models.splits import TemporalSplits


def test_fit_weighted_ols_handles_nans_and_recovers_linear_signal():
    rng = np.random.default_rng(42)
    n = 400
    x1 = rng.normal(0, 1, size=n)
    x2 = rng.normal(5, 2, size=n)
    y = 2.0 + 1.5 * x1 - 0.5 * x2 + rng.normal(0, 0.05, size=n)
    w = rng.uniform(1.0, 5.0, size=n)

    x_df = pd.DataFrame({"x1": x1, "x2": x2})
    x_df.loc[[0, 10, 25], "x1"] = np.nan

    pipe = fit_weighted_ols(x_df, y, w)
    pred = pipe.predict(x_df)
    assert np.isfinite(pred).all()
    assert np.corrcoef(y, pred)[0, 1] > 0.98


def test_evaluate_ols_m1_synthetic():
    rng = np.random.default_rng(123)
    rows = []
    for anio in (2021, 2022, 2023, 2024, 2025):
        for c in range(25):
            x1 = rng.normal(8 + 0.1 * c, 0.5)
            x2 = rng.uniform(0.1, 0.9)
            lag1 = 4.5 + 0.15 * x1 + 0.4 * x2 + rng.normal(0, 0.08)
            lag2 = lag1 - 0.02 + rng.normal(0, 0.08) if anio > 2021 else np.nan
            ln_y = 0.6 * lag1 + 0.08 * x1 + 0.25 * x2 + 1.1 + rng.normal(0, 0.06)
            rows.append({
                "id_cohorte": f"C{c:02d}",
                "anio": anio,
                "muestra": "train" if anio <= 2024 else "test",
                "n_hogares_muestra": float(rng.integers(30, 120)),
                "x1": x1,
                "x2": x2,
                "ln_ingpc_lag1": lag1,
                "ln_ingpc_lag2": lag2,
                "ln_ingpc": ln_y,
                "ingpc": float(np.exp(ln_y)),
            })
    df = pd.DataFrame(rows)
    splits = TemporalSplits(
        train_fit=df[df["anio"] <= 2023].copy(),
        train_val=df[df["anio"] == 2024].copy(),
        train_full=df[df["anio"] <= 2024].copy(),
        test=df[df["anio"] == 2025].copy(),
    )
    res = evaluate_ols_m1(splits=splits, predictors=["x1", "x2"])
    assert res["smearing_factor"] >= 0.99
    assert res["n_features_total"] == 5  # x1, x2, lag1, lag2, cohort_te
    assert res["metricas_test"]["log"]["r2"] > 0.85
    assert res["metricas_test"]["usd_smearing"]["n"] == 25


def test_evaluate_ols_m2_synthetic():
    rng = np.random.default_rng(7)
    rows = []
    for anio in (2021, 2022, 2023, 2024, 2025):
        n_y = 200
        educ = rng.uniform(2, 16, size=n_y)
        form = rng.uniform(0, 1, size=n_y)
        nbi = rng.integers(0, 4, size=n_y)
        ln_y = 3.8 + 0.12 * educ + 0.65 * form - 0.30 * nbi + rng.normal(0, 0.35, size=n_y)
        ingpc = np.exp(ln_y)
        linea = 90.0
        for i in range(n_y):
            rows.append({
                "id_hogar": f"{anio}_{i}",
                "anio": anio,
                "fexp": float(rng.uniform(50, 300)),
                "educ": educ[i],
                "form": form[i],
                "nbi": float(nbi[i]),
                "ln_ingpc": ln_y[i],
                "ingpc": ingpc[i],
                "pobreza_linea": int(ingpc[i] < linea),
            })
    df = pd.DataFrame(rows)
    res = evaluate_ols_m2(df=df, predictors=["educ", "form", "nbi"])
    assert res["smearing_factor"] >= 1.0
    assert res["metricas_test"]["log"]["r2"] > 0.60
    assert res["recalibracion_umbral"]["factor"] > 0.5
    clasif = res["clasificacion_pobreza_test"]["smearing_recalibrado"]
    assert 0.0 <= clasif["f1"] <= 1.0
    assert clasif["n"] == 200
