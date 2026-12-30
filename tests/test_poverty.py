"""Tests de calibración de línea de pobreza y clasificación."""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from tesis_pobreza.utils.poverty import (
    calibrate_poverty_line,
    poverty_classification_metrics,
)


def test_calibracion_reproduce_tasa_observada():
    rng = np.random.default_rng(42)
    ingpc = rng.lognormal(mean=4.5, sigma=0.8, size=5000)
    fexp = rng.uniform(0.5, 2.0, size=5000)
    pobreza_obs = (ingpc < 90.0).astype(float)

    line = calibrate_poverty_line(ingpc, pobreza_obs, fexp)
    tasa_obj = np.average(pobreza_obs, weights=fexp)
    tasa_line = np.average(ingpc < line, weights=fexp)
    assert np.isclose(tasa_line, tasa_obj, atol=1e-3)
    assert np.isclose(line, 90.0, rtol=0.05)


def test_clasificacion_perfecta():
    obs = np.array([1, 0, 1, 0], dtype=float)
    res = poverty_classification_metrics(obs, obs)
    assert res["accuracy"] == 1.0
    assert res["precision"] == 1.0
    assert res["recall"] == 1.0
    assert res["f1"] == 1.0
    assert res["tasa_obs"] == res["tasa_pred"] == 0.5


def test_clasificacion_ponderada():
    obs = np.array([1, 1, 0, 0], dtype=float)
    pred = np.array([1, 0, 0, 0], dtype=float)
    w = np.array([2.0, 1.0, 1.0, 1.0])
    res = poverty_classification_metrics(obs, pred, w)
    # TP=2/5, FN=1/5, TN=2/5 → recall = 2/3, precision = 1
    assert np.isclose(res["recall"], 2 / 3)
    assert np.isclose(res["precision"], 1.0)
    assert np.isclose(res["accuracy"], 4 / 5)
    assert np.isclose(res["tasa_obs"], 3 / 5)
