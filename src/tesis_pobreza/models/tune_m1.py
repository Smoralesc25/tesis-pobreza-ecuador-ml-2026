"""
Búsqueda aleatoria de hiperparámetros para M1 con validación temporal.

Ajuste en 2021-2023, evaluación en 2024 (validación); el test 2025 no se toca.
Objetivo: RMSE ponderado sobre ln_ingpc en validación. Incluye la configuración
actual de config_m1 como línea base para saber si conviene cambiarla.

Salida: reports/tables/m1_tuning.xlsx (hojas: random_forest, xgboost).
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor

from tesis_pobreza.data.load import load_panel_m1
from tesis_pobreza.features.build_features_m1 import FeatureBuilderM1, FeatureConfig
from tesis_pobreza.models.config_m1 import RF_PARAMS, TARGET, WEIGHT, XGB_PARAMS
from tesis_pobreza.paths import TABLES_DIR
from tesis_pobreza.utils.metrics import regression_metrics

RF_SPACE = {
    "n_estimators": [300, 400, 600],
    "max_depth": [8, 10, 12, 14, 16, 20],
    "min_samples_leaf": [2, 4, 8, 12],
    "min_samples_split": [5, 10, 20, 30],
    "max_features": ["sqrt", 0.3, 0.5],
}

XGB_SPACE = {
    "max_depth": [3, 4, 5, 6],
    "learning_rate": [0.01, 0.03, 0.05, 0.1],
    "subsample": [0.7, 0.85, 1.0],
    "colsample_bytree": [0.7, 0.85, 1.0],
    "min_child_weight": [1, 3, 5, 10],
    "reg_alpha": [0.0, 0.5, 1.0],
    "reg_lambda": [1.0, 2.0, 5.0],
}


def _sample(space: dict, rng: np.random.Generator) -> dict:
    return {k: v[rng.integers(len(v))] for k, v in space.items()}


def _eval_rf(params, x_fit, y_fit, w_fit, x_val, y_val, w_val) -> dict:
    model = RandomForestRegressor(**{**params, "random_state": 42, "n_jobs": -1})
    model.fit(x_fit, y_fit, sample_weight=w_fit)
    return regression_metrics(y_val, model.predict(x_val), w_val)


def _eval_xgb(params, x_fit, y_fit, w_fit, x_val, y_val, w_val) -> dict:
    from xgboost import XGBRegressor

    model = XGBRegressor(
        **params,
        n_estimators=3000,
        objective="reg:squarederror",
        random_state=42,
        n_jobs=-1,
        early_stopping_rounds=80,
    )
    model.fit(
        x_fit, y_fit, sample_weight=w_fit,
        eval_set=[(x_val, y_val)], sample_weight_eval_set=[w_val],
        verbose=False,
    )
    return regression_metrics(y_val, model.predict(x_val), w_val)


def tune_m1(n_iter: int = 20, seed: int = 42) -> dict[str, pd.DataFrame]:
    """Corre la búsqueda para RF y XGB; guarda tabla de resultados."""
    _, predictors, splits = load_panel_m1()
    fb = FeatureBuilderM1(predictors=predictors, config=FeatureConfig())
    fb.fit(splits.train_fit)

    x_fit = fb.transform(splits.train_fit)
    x_val = fb.transform(splits.train_val)
    y_fit, w_fit = splits.train_fit[TARGET].values, splits.train_fit[WEIGHT].values
    y_val, w_val = splits.train_val[TARGET].values, splits.train_val[WEIGHT].values

    rng = np.random.default_rng(seed)
    out: dict[str, pd.DataFrame] = {}

    base_rf = {k: v for k, v in RF_PARAMS.items() if k in RF_SPACE}
    base_xgb = {k: v for k, v in XGB_PARAMS.items() if k in XGB_SPACE}
    jobs = {
        "random_forest": (_eval_rf, RF_SPACE, base_rf),
        "xgboost": (_eval_xgb, XGB_SPACE, base_xgb),
    }

    for name, (eval_fn, space, base) in jobs.items():
        trials = [("config_actual", base)]
        trials += [(f"trial_{i:02d}", _sample(space, rng)) for i in range(n_iter)]
        rows = []
        for label, params in trials:
            res = eval_fn(params, x_fit, y_fit, w_fit, x_val, y_val, w_val)
            rows.append({
                "trial": label,
                "rmse_val_log": res["rmse"],
                "mae_val_log": res["mae"],
                "r2_val_log": res["r2"],
                **params,
            })
        out[name] = (
            pd.DataFrame(rows).sort_values("rmse_val_log").reset_index(drop=True)
        )
        best = out[name].iloc[0]
        print(f"[{name}] mejor: {best['trial']} RMSE val(log)={best['rmse_val_log']:.4f}")

    TABLES_DIR.mkdir(parents=True, exist_ok=True)
    path = TABLES_DIR / "m1_tuning.xlsx"
    with pd.ExcelWriter(path, engine="openpyxl") as xw:
        for name, df in out.items():
            df.to_excel(xw, sheet_name=name, index=False)
    print(f"Tuning M1 -> {path}")
    return out


if __name__ == "__main__":
    tune_m1()
