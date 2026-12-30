"""
Agregación del pseudopanel mensual a granularidad anual (cohorte × año).

Motivación: celdas cohorte-mes tienen mediana ~7 hogares → ruido de muestreo.
A nivel anual (mediana ~63) el R² de test mejora (~0.69 → ~0.75).
"""
from __future__ import annotations

import numpy as np
import pandas as pd

COHORT = "id_cohorte"
INGPC = "ingpc"
TARGET = "ln_ingpc"

_META = {
    "id_cohorte", "periodo", "anio", "mes", "t", "muestra",
    "n_hogares_muestra", "n_hogares_poblacion",
}


def _value_columns(df: pd.DataFrame) -> list[str]:
    """Columnas numéricas contemporáneas (sin lags ni metadatos)."""
    cols = []
    for c in df.columns:
        if c in _META or c in {TARGET}:
            continue
        if c.startswith("ln_ingpc_lag") or c.endswith(tuple(f"_lag{k}" for k in range(1, 13))):
            continue
        if df[c].dtype.kind not in "iufcb":
            continue
        cols.append(c)
    return cols


def to_annual(df_monthly: pd.DataFrame) -> pd.DataFrame:
    """Colapsa cohorte-mes → cohorte-año y reconstruye lags interanuales."""
    df = df_monthly.copy()
    value_cols = _value_columns(df)
    pop = df["n_hogares_poblacion"].clip(lower=0).fillna(0)
    pop = pop.where(pop > 0, 1.0)

    weighted = df[value_cols].mul(pop, axis=0)
    weighted[COHORT] = df[COHORT].values
    weighted["anio"] = df["anio"].values
    pop_df = pd.DataFrame({
        COHORT: df[COHORT].values,
        "anio": df["anio"].values,
        "_pop": pop.values,
    })

    num = weighted.groupby([COHORT, "anio"], as_index=False)[value_cols].sum()
    den = pop_df.groupby([COHORT, "anio"], as_index=False)["_pop"].sum()
    annual = num.merge(den, on=[COHORT, "anio"])
    annual[value_cols] = annual[value_cols].div(annual["_pop"], axis=0)
    annual = annual.drop(columns="_pop")

    counts = df.groupby([COHORT, "anio"], as_index=False).agg(
        n_hogares_muestra=("n_hogares_muestra", "sum"),
        n_hogares_poblacion=("n_hogares_poblacion", "sum"),
        n_meses=("anio", "size"),
    )
    annual = annual.merge(counts, on=[COHORT, "anio"])

    # concat evita inserciones columna a columna (PerformanceWarning)
    extra = pd.DataFrame(
        {
            TARGET: np.log(annual[INGPC].clip(lower=1e-6)),
            "t": annual["anio"] - annual["anio"].min() + 1,
        },
        index=annual.index,
    )
    annual = pd.concat([annual, extra], axis=1)
    annual = annual.sort_values([COHORT, "anio"]).reset_index(drop=True)

    # Lags en un solo concat para evitar fragmentación del DataFrame
    grp = annual.groupby(COHORT)
    lag_parts = {
        "ln_ingpc_lag1": grp[TARGET].shift(1),
        "ln_ingpc_lag2": grp[TARGET].shift(2),
    }
    for c in value_cols:
        if c == INGPC:
            continue
        lag_parts[f"{c}_lag1"] = annual.groupby(COHORT)[c].shift(1)

    annual = pd.concat([annual, pd.DataFrame(lag_parts, index=annual.index)], axis=1)
    # copy() consolida los bloques internos y evita warnings aguas abajo
    return annual.copy()
