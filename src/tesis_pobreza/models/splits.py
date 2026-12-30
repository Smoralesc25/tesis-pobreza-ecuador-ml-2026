"""Particiones temporales train / validación / test (M1)."""
from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

from tesis_pobreza.models.config_m1 import ANIO_TEST, ANIO_TRAIN_END, ANIO_VAL, SPLIT


@dataclass
class TemporalSplits:
    train_fit: pd.DataFrame   # 2021-2023
    train_val: pd.DataFrame   # 2024
    train_full: pd.DataFrame  # 2021-2024
    test: pd.DataFrame        # 2025


def assign_splits(df: pd.DataFrame) -> TemporalSplits:
    df = df[df[SPLIT].isin(["train", "test"])].copy()
    return TemporalSplits(
        train_fit=df[df["anio"] <= ANIO_TRAIN_END].copy(),
        train_val=df[df["anio"] == ANIO_VAL].copy(),
        train_full=df[df["anio"] <= ANIO_VAL].copy(),
        test=df[df["anio"] == ANIO_TEST].copy(),
    )
