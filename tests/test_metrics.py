"""Tests de métricas de regresión y factor de Duan."""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from tesis_pobreza.utils.metrics import (
    regression_metrics,
    regression_metrics_both_scales,
    smearing_factor,
)


def test_prediccion_perfecta():
    y = np.array([1.0, 2.0, 3.0])
    res = regression_metrics(y, y)
    assert res["rmse"] == 0.0
    assert res["mae"] == 0.0
    assert res["r2"] == 1.0
    assert res["n"] == 3


def test_rmse_ponderado_conocido():
    y_true = np.array([0.0, 0.0])
    y_pred = np.array([1.0, 3.0])
    w = np.array([3.0, 1.0])
    res = regression_metrics(y_true, y_pred, w)
    # MSE ponderado = (3*1 + 1*9) / 4 = 3
    assert np.isclose(res["rmse"], np.sqrt(3.0))
    assert np.isclose(res["mae"], (3 * 1 + 1 * 3) / 4)


def test_smearing_residuos_cero_es_uno():
    y = np.array([1.0, 2.0, 3.0])
    assert np.isclose(smearing_factor(y, y), 1.0)


def test_smearing_mayor_que_uno_con_residuos_simetricos():
    # E[exp(resid)] > 1 si los residuos son simétricos y no degenerados (Jensen)
    y_true = np.array([1.0, 1.0])
    y_pred = np.array([0.5, 1.5])
    assert smearing_factor(y_true, y_pred) > 1.0


def test_both_scales_consistencia():
    rng = np.random.default_rng(0)
    y_true = rng.normal(4.0, 0.5, 200)
    y_pred = y_true + rng.normal(0, 0.2, 200)
    res = regression_metrics_both_scales(y_true, y_pred, smearing=1.1)
    assert set(res) == {"log", "usd", "usd_smearing"}
    # La escala usd equivale a comparar exponenciales
    esperado = regression_metrics(np.exp(y_true), np.exp(y_pred))
    assert np.isclose(res["usd"]["rmse"], esperado["rmse"])
    # Con predicción perfecta en log, el smearing != 1 introduce error en usd
    perfecto = regression_metrics_both_scales(y_true, y_true, smearing=1.1)
    assert perfecto["log"]["rmse"] == 0.0
    assert perfecto["usd_smearing"]["rmse"] > 0.0
