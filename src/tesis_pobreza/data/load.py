"""Carga de paneles procesados para M1 y M2."""
from __future__ import annotations

import numpy as np
import pandas as pd

from tesis_pobreza.features.aggregate import to_annual
from tesis_pobreza.features.select_features import load_or_select_predictors
from tesis_pobreza.models.config_m1 import GRANULARITY, INGPC, RUTA_PP, TARGET
from tesis_pobreza.models.config_m2 import RUTA_PANEL
from tesis_pobreza.models.splits import TemporalSplits, assign_splits

LAG1 = "ln_ingpc_lag1"


def load_panel_m1(
    *,
    require_y_lag: bool = True,
    granularity: str | None = None,
) -> tuple[pd.DataFrame, list[str], TemporalSplits]:
    """Carga pseudopanel M1, agrega a anual si corresponde y asigna splits."""
    gran = granularity or GRANULARITY
    if not RUTA_PP.exists():
        raise FileNotFoundError(
            f"No existe {RUTA_PP}. Ejecute scripts/01_sync_processed.py "
            "o genere el pseudopanel desde el pipeline histórico."
        )

    df = pd.read_parquet(RUTA_PP)
    if TARGET not in df.columns:
        df[TARGET] = np.log(df[INGPC].clip(lower=1e-6))

    if gran == "anual":
        df = to_annual(df)
        df["muestra"] = np.where(df["anio"] <= 2024, "train", "test")
    else:
        df["muestra"] = np.where(
            df["anio"] <= 2024, "train",
            np.where(df["anio"] == 2025, "test", "otro"),
        )

    if require_y_lag:
        df = df.dropna(subset=[LAG1]).copy()

    predictors = load_or_select_predictors(df)
    splits = assign_splits(df)
    return df, predictors, splits


def load_panel_m2() -> pd.DataFrame:
    """Carga panel hogar ENEMDU para M2."""
    if not RUTA_PANEL.exists():
        raise FileNotFoundError(
            f"Falta {RUTA_PANEL}. Ejecute scripts/01_sync_processed.py"
        )
    return pd.read_parquet(RUTA_PANEL)
