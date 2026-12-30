"""Utilidades de bonos no contributivos y brecha de pobreza."""
from __future__ import annotations

import numpy as np
import pandas as pd

from tesis_pobreza.utils.poverty import weighted_rate


def apply_bono_subtraction(
    df: pd.DataFrame,
    *,
    ingpc_col: str,
    bono_pc_col: str = "bono_nc_pc",
    out_col: str = "ingpc_sin_bono",
) -> pd.DataFrame:
    """Resta el bono per cápita del hogar al ingreso per cápita."""
    out = df.copy()
    bono = out[bono_pc_col].fillna(0).clip(lower=0)
    out[out_col] = (out[ingpc_col] - bono).clip(lower=0)
    out["ln_ingpc_sin_bono"] = np.log(out[out_col].clip(lower=1e-6))
    return out


def poverty_gap(
    ingpc: np.ndarray,
    line: float,
    weights: np.ndarray,
) -> dict[str, float]:
    """Brecha de pobreza ponderada (distancia media a la línea, solo pobres)."""
    ingpc = np.asarray(ingpc, dtype=float)
    weights = np.asarray(weights, dtype=float)
    mask = np.isfinite(ingpc) & np.isfinite(weights) & (weights > 0)
    ingpc, weights = ingpc[mask], weights[mask]
    gap_i = np.maximum(0.0, line - ingpc)
    total = weights.sum()
    return {
        "brecha_media_ponderada": float(np.sum(gap_i * weights) / total),
        "brecha_total_fexp": float(np.sum(gap_i * weights)),
        "n_hogares": int(len(ingpc)),
    }


def rates_with_line(
    df: pd.DataFrame,
    ingpc_col: str,
    line: float,
    *,
    weight_col: str = "fexp",
    group_col: str | None = None,
) -> pd.DataFrame:
    """Tasa de pobreza (ingpc < línea) nacional o por grupo."""
    tmp = df.copy()
    tmp["_poor"] = (tmp[ingpc_col] < line).astype(float)
    if group_col is None:
        return pd.DataFrame([{
            "grupo": "NACIONAL",
            "tasa_pobreza": weighted_rate(tmp["_poor"].values, tmp[weight_col].values),
            "n_hogares": len(tmp),
        }])
    rows = []
    for key, g in tmp.groupby(group_col, dropna=False):
        rows.append({
            group_col: key,
            "tasa_pobreza": weighted_rate(g["_poor"].values, g[weight_col].values),
            "n_hogares": len(g),
        })
    return pd.DataFrame(rows)
