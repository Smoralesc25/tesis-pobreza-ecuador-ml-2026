"""Tests de la agregación cohorte-mes → cohorte-año."""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from tesis_pobreza.features.aggregate import to_annual


def _panel_mensual() -> pd.DataFrame:
    """Una cohorte, dos años, dos meses por año, ponderación conocida."""
    return pd.DataFrame({
        "id_cohorte": ["c1"] * 4,
        "anio": [2021, 2021, 2022, 2022],
        "mes": [1, 2, 1, 2],
        "periodo": ["2021-01", "2021-02", "2022-01", "2022-02"],
        "t": [1, 2, 13, 14],
        "ingpc": [100.0, 200.0, 300.0, 100.0],
        "n_hogares_muestra": [10, 10, 10, 10],
        "n_hogares_poblacion": [1000.0, 3000.0, 1000.0, 1000.0],
    })


def test_media_ponderada_por_poblacion():
    annual = to_annual(_panel_mensual())
    fila_2021 = annual[annual["anio"] == 2021].iloc[0]
    # (100*1000 + 200*3000) / 4000 = 175
    assert np.isclose(fila_2021["ingpc"], 175.0)
    assert np.isclose(fila_2021["ln_ingpc"], np.log(175.0))
    assert fila_2021["n_hogares_muestra"] == 20
    assert fila_2021["n_meses"] == 2


def test_lag_interanual():
    annual = to_annual(_panel_mensual())
    fila_2022 = annual[annual["anio"] == 2022].iloc[0]
    assert np.isclose(fila_2022["ln_ingpc_lag1"], np.log(175.0))
    fila_2021 = annual[annual["anio"] == 2021].iloc[0]
    assert pd.isna(fila_2021["ln_ingpc_lag1"])
