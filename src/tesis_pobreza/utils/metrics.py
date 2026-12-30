"""Utilidades genéricas de métricas y serialización."""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score


def regression_metrics(
    y_true: np.ndarray,
    y_pred: np.ndarray,
    weights: np.ndarray | None = None,
) -> dict[str, float]:
    """RMSE / MAE / R2; si hay pesos, usa promedios ponderados."""
    y_true = np.asarray(y_true, dtype=float)
    y_pred = np.asarray(y_pred, dtype=float)

    if weights is not None:
        w = np.asarray(weights, dtype=float)
        w = w / w.sum()
        rmse = float(np.sqrt(np.average((y_true - y_pred) ** 2, weights=w)))
        mae = float(np.average(np.abs(y_true - y_pred), weights=w))
        y_bar = float(np.average(y_true, weights=w))
        ss_res = float(np.average((y_true - y_pred) ** 2, weights=w))
        ss_tot = float(np.average((y_true - y_bar) ** 2, weights=w))
        r2 = float(1 - ss_res / ss_tot) if ss_tot > 0 else float("nan")
    else:
        rmse = float(np.sqrt(mean_squared_error(y_true, y_pred)))
        mae = float(mean_absolute_error(y_true, y_pred))
        r2 = float(r2_score(y_true, y_pred))

    return {"rmse": rmse, "mae": mae, "r2": r2, "n": int(len(y_true))}


def smearing_factor(
    y_true_ln: np.ndarray,
    y_pred_ln: np.ndarray,
    weights: np.ndarray | None = None,
) -> float:
    """
    Factor de retransformación de Duan (1983): E[exp(residuo en log)].

    Por la desigualdad de Jensen, exp(predicción en log) subestima la media
    condicional del ingreso; multiplicar por este factor corrige ese sesgo
    sin cambiar la escala de entrenamiento (que sigue siendo ln_ingpc).
    Debe estimarse con residuos fuera de la muestra de ajuste (p. ej. validación).
    """
    resid = np.asarray(y_true_ln, dtype=float) - np.asarray(y_pred_ln, dtype=float)
    if weights is None:
        return float(np.mean(np.exp(resid)))
    w = np.asarray(weights, dtype=float)
    return float(np.average(np.exp(resid), weights=w / w.sum()))


def regression_metrics_both_scales(
    y_true_ln: np.ndarray,
    y_pred_ln: np.ndarray,
    weights: np.ndarray | None = None,
    smearing: float | None = None,
) -> dict[str, dict[str, float]]:
    """
    Métricas en varias escalas a partir del target logarítmico ln(ingpc):

    - "log": sobre ln(ingpc) — escala en la que se entrena el modelo.
    - "usd": sobre ingpc = exp(ln_ingpc), en USD/mes per cápita (valores reales),
      con la retransformación ingenua exp(pred).
    - "usd_smearing" (si se pasa el factor): exp(pred) × factor de Duan,
      que corrige el sesgo de retransformación.
    """
    y_true_ln = np.asarray(y_true_ln, dtype=float)
    y_pred_ln = np.asarray(y_pred_ln, dtype=float)
    out = {
        "log": regression_metrics(y_true_ln, y_pred_ln, weights),
        "usd": regression_metrics(np.exp(y_true_ln), np.exp(y_pred_ln), weights),
    }
    if smearing is not None:
        out["usd_smearing"] = regression_metrics(
            np.exp(y_true_ln), smearing * np.exp(y_pred_ln), weights
        )
    return out


def save_json(data: dict, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
