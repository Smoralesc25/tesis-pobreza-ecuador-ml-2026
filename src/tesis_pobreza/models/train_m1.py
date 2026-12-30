"""
Entrenamiento M1 (cohortes): XGBoost + Random Forest.

Splits temporales: train 2021-23 | val 2024 | test 2025.
"""
from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Any, Callable

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor

from tesis_pobreza.features.build_features_m1 import FeatureBuilderM1, FeatureConfig
from tesis_pobreza.models.config_m1 import (
    ANIO_TRAIN_END,
    GRANULARITY,
    INGPC,
    OUT_METRICS,
    OUT_MODELS,
    RF_PARAMS,
    TARGET,
    WEIGHT,
    XGB_PARAMS,
)
from tesis_pobreza.data.load import load_panel_m1
from tesis_pobreza.features.aggregate import to_annual
from tesis_pobreza.features.select_features import select_ml_predictors
from tesis_pobreza.models.splits import TemporalSplits
from tesis_pobreza.paths import RUTA_PSEUDOPANEL
from tesis_pobreza.utils.metrics import (
    regression_metrics_both_scales,
    save_json,
    smearing_factor,
)


def _eval_split(
    model, fb: FeatureBuilderM1, df: pd.DataFrame, smearing: float
) -> dict[str, dict[str, float]]:
    """Métricas del split en escala log (ln_ingpc) y real (USD/mes pc)."""
    x = fb.transform(df)
    return regression_metrics_both_scales(
        df[TARGET].values, model.predict(x), df[WEIGHT].values, smearing=smearing
    )


def _train_one(
    model_name: str,
    splits: TemporalSplits,
    predictors: list[str],
    fit_fn: Callable,
) -> dict[str, Any]:
    fb = FeatureBuilderM1(predictors=predictors, config=FeatureConfig())
    fb.fit(splits.train_full)

    x_fit = fb.transform(splits.train_fit)
    x_val = fb.transform(splits.train_val)
    model = fit_fn(
        x_fit,
        splits.train_fit[TARGET].values,
        splits.train_fit[WEIGHT].values,
        x_val,
        splits.train_val[TARGET].values,
        splits.train_val[WEIGHT].values,
    )

    # Factor de Duan estimado con residuos de validación (2024), fuera de la
    # muestra de ajuste; corrige el sesgo de exp(pred_log) al pasar a USD.
    smear = smearing_factor(
        splits.train_val[TARGET].values,
        model.predict(fb.transform(splits.train_val)),
        splits.train_val[WEIGHT].values,
    )

    metrics = {
        "train_fit": _eval_split(model, fb, splits.train_fit, smear),
        "train_val": _eval_split(model, fb, splits.train_val, smear),
        "train_full": _eval_split(model, fb, splits.train_full, smear),
        "test": _eval_split(model, fb, splits.test, smear),
    }

    out_dir = OUT_MODELS / "m1" / model_name
    out_dir.mkdir(parents=True, exist_ok=True)
    joblib.dump(
        {"model": model, "feature_builder": fb, "predictors": predictors, "smearing_factor": smear},
        out_dir / "artifact.joblib",
    )
    save_json({"smearing_factor": smear, **metrics}, out_dir / "metrics.json")

    # Importancias (tabla pequeña → xlsx)
    if hasattr(model, "feature_importances_"):
        imp = pd.DataFrame({
            "variable": fb.feature_names_,
            "importance": model.feature_importances_,
        }).sort_values("importance", ascending=False)
        imp.to_excel(out_dir / "importancias.xlsx", index=False)

    # Predicciones test (M1 anual ~800 filas → xlsx)
    id_cols = [c for c in ["id_cohorte", "periodo", "anio", TARGET, INGPC] if c in splits.test.columns]
    pred_test = splits.test[id_cols].copy()
    pred_test["y_pred"] = model.predict(fb.transform(splits.test))
    pred_test["ingpc_pred"] = np.exp(pred_test["y_pred"])
    pred_test["ingpc_pred_smearing"] = smear * pred_test["ingpc_pred"]
    pred_test.to_excel(out_dir / "predicciones_test.xlsx", index=False)

    print(
        f"[{model_name}] test R2(log)={metrics['test']['log']['r2']:.4f} "
        f"RMSE(log)={metrics['test']['log']['rmse']:.4f} "
        f"RMSE(USD, Duan)={metrics['test']['usd_smearing']['rmse']:.2f}"
    )
    return {
        "model_name": model_name,
        "metrics": metrics,
        "smearing_factor": smear,
        "out_dir": str(out_dir),
    }


def _fit_xgb(x_fit, y_fit, w_fit, x_val, y_val, w_val):
    import xgboost as xgb

    params = {k: v for k, v in XGB_PARAMS.items() if k != "early_stopping_rounds"}
    early = XGB_PARAMS.get("early_stopping_rounds", 50)
    model = xgb.XGBRegressor(**params, early_stopping_rounds=early)
    model.fit(
        x_fit, y_fit,
        sample_weight=w_fit,
        eval_set=[(x_val, y_val)],
        sample_weight_eval_set=[w_val],
        verbose=False,
    )
    return model


def _fit_rf(x_fit, y_fit, w_fit, x_val, y_val, w_val):
    del x_val, y_val, w_val
    model = RandomForestRegressor(**RF_PARAMS)
    model.fit(x_fit, y_fit, sample_weight=w_fit)
    return model


def ensure_predictors() -> None:
    """Regenera selección de predictoras ML si hace falta."""
    panel = pd.read_parquet(RUTA_PSEUDOPANEL)
    if TARGET not in panel.columns:
        panel[TARGET] = np.log(panel[INGPC].clip(lower=1e-6))
    if GRANULARITY == "anual":
        panel = to_annual(panel)
    panel = panel[panel["anio"] <= ANIO_TRAIN_END]
    select_ml_predictors(panel)


def train_m1(models: list[str] | None = None) -> pd.DataFrame:
    """Entrena modelos M1 y guarda artefactos + tabla comparativa."""
    models = models or ["xgboost", "random_forest"]
    ensure_predictors()
    _, predictors, splits = load_panel_m1()

    rows = []
    results = []
    fitters = {"xgboost": _fit_xgb, "random_forest": _fit_rf}
    for name in models:
        res = _train_one(name, splits, predictors, fitters[name])
        results.append(res)
        for split, vals in res["metrics"].items():
            row = {"modelo": name, "muestra": split, "n": vals["log"]["n"]}
            for scale in ("log", "usd", "usd_smearing"):
                for m in ("rmse", "mae", "r2"):
                    row[f"{m}_{scale}"] = vals[scale][m]
            rows.append(row)

    df = pd.DataFrame(rows)
    OUT_METRICS.mkdir(parents=True, exist_ok=True)
    df.to_excel(OUT_METRICS / "m1_comparacion_modelos.xlsx", index=False)

    # Criterio de selección: menor RMSE en test sobre el ingreso real
    # (USD/mes pc, retransformación corregida por Duan), alineado con el
    # objetivo final del producto (ingreso y pobreza en niveles).
    test = df[df["muestra"] == "test"].sort_values("rmse_usd_smearing")
    best = test.iloc[0]["modelo"]
    # Copia “mejor” para la app
    best_art = OUT_MODELS / "m1" / best / "artifact.joblib"
    joblib.dump(joblib.load(best_art), OUT_MODELS / "m1_best.joblib")

    summary = {
        "fecha": str(datetime.now()),
        "mejor_modelo": best,
        "criterio_seleccion": (
            "menor RMSE en test sobre ingreso real (USD/mes pc, "
            "retransformación con factor de Duan)"
        ),
        "granularity": GRANULARITY,
        "n_predictors": len(predictors),
        "smearing_factors": {res["model_name"]: res["smearing_factor"] for res in results},
        "metricas_test": {
            res["model_name"]: res["metrics"]["test"] for res in results
        },
        "nota_escalas": (
            "El target de entrenamiento siempre es ln(ingpc). Las métricas 'log' "
            "son sobre esa escala; 'usd' evalúa exp(pred) contra el ingreso real; "
            "'usd_smearing' aplica además el factor de Duan estimado en validación "
            "2024 para corregir el sesgo de retransformación."
        ),
    }
    save_json(summary, OUT_METRICS / "m1_resumen.json")
    print(f"\nMejor M1: {best}")
    return df


if __name__ == "__main__":
    train_m1()
