"""Métricas de pobreza por ingresos (ponderadas)."""
from __future__ import annotations

import numpy as np
import pandas as pd


def weighted_rate(indicator: np.ndarray, weights: np.ndarray) -> float:
    w = np.asarray(weights, dtype=float)
    x = np.asarray(indicator, dtype=float)
    mask = np.isfinite(w) & np.isfinite(x) & (w > 0)
    if mask.sum() == 0:
        return float("nan")
    w, x = w[mask], x[mask]
    return float(np.average(x, weights=w))


def calibrate_poverty_line(
    ingpc: np.ndarray,
    pobreza_obs: np.ndarray,
    fexp: np.ndarray,
) -> float:
    """
    Umbral de ingpc (USD/mes pc) que reproduce la tasa observada
    cuando se clasifica ingpc < umbral (promedio ponderado con fexp).
    """
    ingpc = np.asarray(ingpc, dtype=float)
    pobreza_obs = np.asarray(pobreza_obs, dtype=float)
    fexp = np.asarray(fexp, dtype=float)
    mask = np.isfinite(ingpc) & np.isfinite(pobreza_obs) & np.isfinite(fexp) & (fexp > 0)
    if mask.sum() == 0:
        return float("nan")

    ingpc, pobreza_obs, fexp = ingpc[mask], pobreza_obs[mask], fexp[mask]
    target = np.average(pobreza_obs, weights=fexp)

    lo, hi = 0.0, float(np.nanmax(ingpc) * 1.5 + 1.0)
    for _ in range(80):
        mid = (lo + hi) / 2.0
        rate = np.average(ingpc < mid, weights=fexp)
        if rate < target:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2.0


def poverty_threshold_recalibration_factor(
    ingpc_pred: np.ndarray,
    pobreza_obs: np.ndarray,
    weights: np.ndarray,
    line_ref: float,
) -> float:
    """
    Factor multiplicativo de recalibración del umbral de pobreza.

    El modelo comprime la distribución del ingreso (regresión a la media) y tiende
    a subestimar la pobreza cuando se clasifica con la línea oficial. Este factor
    corrige ese sesgo: se busca el umbral τ sobre el ingreso PREDICHO que reproduce
    la tasa observada, y se devuelve τ / línea_referencia. Aplicado a la línea de
    cualquier año (τ_año = factor × línea_año), traslada la corrección sin fuga si
    se estima en un año de validación distinto al de prueba.
    """
    tau = calibrate_poverty_line(ingpc_pred, pobreza_obs, weights)
    if not (line_ref and np.isfinite(line_ref)) or line_ref <= 0:
        return 1.0
    if not np.isfinite(tau) or tau <= 0:
        return 1.0
    return float(tau / line_ref)


def poverty_classification_metrics(
    poor_obs: np.ndarray,
    poor_pred: np.ndarray,
    weights: np.ndarray | None = None,
) -> dict[str, float]:
    """
    Métricas de clasificación de pobreza a nivel hogar (ponderadas).

    La tasa agregada puede coincidir aunque se clasifique mal a hogares
    individuales; precisión/recall miden la focalización real.
    """
    obs = np.asarray(poor_obs, dtype=float) > 0.5
    pred = np.asarray(poor_pred, dtype=float) > 0.5
    if weights is None:
        w = np.ones(len(obs), dtype=float)
    else:
        w = np.asarray(weights, dtype=float)
    mask = np.isfinite(w) & (w > 0)
    obs, pred, w = obs[mask], pred[mask], w[mask]
    w = w / w.sum()

    tp = float(np.sum(w * (obs & pred)))
    fp = float(np.sum(w * (~obs & pred)))
    fn = float(np.sum(w * (obs & ~pred)))
    tn = float(np.sum(w * (~obs & ~pred)))

    precision = tp / (tp + fp) if (tp + fp) > 0 else float("nan")
    recall = tp / (tp + fn) if (tp + fn) > 0 else float("nan")
    f1 = (
        2 * precision * recall / (precision + recall)
        if np.isfinite(precision) and np.isfinite(recall) and (precision + recall) > 0
        else float("nan")
    )
    return {
        "accuracy": tp + tn,
        "precision": precision,
        "recall": recall,
        "f1": f1,
        "tasa_obs": tp + fn,
        "tasa_pred": tp + fp,
        "n": int(len(obs)),
    }


def poverty_rates_by_group(
    df: pd.DataFrame,
    *,
    ingpc_col: str,
    line: float,
    weight_col: str = "fexp",
    group_col: str | None = None,
) -> pd.DataFrame:
    """Tasa de pobreza (ingpc < línea) por grupo o nacional."""
    tmp = df.copy()
    tmp["_poor"] = (tmp[ingpc_col] < line).astype(float)

    if group_col is None:
        return pd.DataFrame([{
            "grupo": "NACIONAL",
            "n_hogares": len(tmp),
            "tasa_pobreza": weighted_rate(tmp["_poor"].values, tmp[weight_col].values),
        }])

    rows = []
    for key, g in tmp.groupby(group_col, dropna=False):
        rows.append({
            group_col: key,
            "n_hogares": len(g),
            "tasa_pobreza": weighted_rate(g["_poor"].values, g[weight_col].values),
        })
    return pd.DataFrame(rows)


def extrapolate_poverty_line(lines_by_year: dict[int, float], target_year: int) -> float:
    """Extrapola la línea de pobreza calibrada con tendencia lineal."""
    years = sorted(lines_by_year.keys())
    ys = [lines_by_year[y] for y in years]
    if len(years) == 1:
        return ys[0]
    coef = np.polyfit(years, ys, 1)
    return float(np.polyval(coef, target_year))


def compare_observed_vs_predicted_poverty(
    df: pd.DataFrame,
    *,
    ingpc_obs_col: str,
    ingpc_pred_col: str,
    pobreza_obs_col: str,
    weight_col: str = "fexp",
    group_col: str | None = None,
) -> tuple[pd.DataFrame, float]:
    """Calibra línea con ingreso observado y compara tasas observadas vs predichas."""
    line = calibrate_poverty_line(
        df[ingpc_obs_col].values,
        df[pobreza_obs_col].values,
        df[weight_col].values,
    )

    tmp = df.copy()
    tmp["_poor_obs"] = tmp[pobreza_obs_col].astype(float)
    tmp["_poor_pred_inc"] = (tmp[ingpc_pred_col] < line).astype(float)

    if group_col is None:
        t_obs = weighted_rate(tmp["_poor_obs"].values, tmp[weight_col].values)
        t_pred = weighted_rate(tmp["_poor_pred_inc"].values, tmp[weight_col].values)
        out = pd.DataFrame([{
            "grupo": "NACIONAL",
            "linea_pobreza_usd": line,
            "tasa_observada": t_obs,
            "tasa_predicha_ingreso": t_pred,
            "error_pp": (t_pred - t_obs) * 100,
            "n_hogares": len(tmp),
        }])
        return out, line

    rows = []
    for key, g in tmp.groupby(group_col, dropna=False):
        t_obs = weighted_rate(g["_poor_obs"].values, g[weight_col].values)
        t_pred = weighted_rate(g["_poor_pred_inc"].values, g[weight_col].values)
        rows.append({
            group_col: key,
            "linea_pobreza_usd": line,
            "tasa_observada": t_obs,
            "tasa_predicha_ingreso": t_pred,
            "error_pp": (t_pred - t_obs) * 100,
            "n_hogares": len(g),
        })
    return pd.DataFrame(rows), line
