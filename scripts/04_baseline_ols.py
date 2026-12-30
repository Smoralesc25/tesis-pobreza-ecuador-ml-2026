"""
Script 04 — Modelo lineal de referencia (MCO / OLS ponderado) para M1 y M2.

Replica la comparación econométrica lineal solicitada para contrastar
Random Forest y XGBoost bajo exactamente las mismas particiones temporales,
pesos muestrales, predictores, factor de Duan y recalibración de umbral.

Salidas:
  - artifacts/metrics/baseline_ols_resumen.json
  - reports/tables/comparacion_ols_vs_ml.xlsx
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from tesis_pobreza.models.baseline_ols import run_baseline_ols


if __name__ == "__main__":
    run_baseline_ols()
