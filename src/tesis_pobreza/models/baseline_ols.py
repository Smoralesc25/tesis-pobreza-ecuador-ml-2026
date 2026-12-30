"""
Modelo lineal de referencia (MCO / OLS ponderado) para M1 (cohortes) y M2 (hogares).

Permite contrastar explícitamente los algoritmos de aprendizaje automático
(Random Forest y XGBoost) frente a una especificación lineal clásica estimada
bajo exactamente las mismas particiones temporales, pesos muestrales, conjunto
de predictores, factor de Duan (validación 2024) y recalibración de umbral de
pobreza (fuera de muestra, sin fuga de 2025).
"""
from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LinearRegression
from sklearn.pipeline import Pipeline

from tesis_pobreza.data.load import load_panel_m1, load_panel_m2
from tesis_pobreza.features.build_features_m1 import FeatureBuilderM1, FeatureConfig
from tesis_pobreza.features.build_features_m2 import FeatureBuilderM2
from tesis_pobreza.models import config_m1 as cfg_m1
from tesis_pobreza.models import config_m2 as cfg_m2
from tesis_pobreza.models.splits import TemporalSplits
from tesis_pobreza.models.train_m2 import _load_predictors as load_predictors_m2
from tesis_pobreza.paths import METRICS_DIR, TABLES_DIR
from tesis_pobreza.utils.metrics import (
    regression_metrics_both_scales,
    save_json,
    smearing_factor,
)
from tesis_pobreza.utils.poverty import (
    calibrate_poverty_line,
    poverty_classification_metrics,
    poverty_rates_by_group,
    poverty_threshold_recalibration_factor,
    weighted_rate,
)


def fit_weighted_ols(
    x_fit: pd.DataFrame | np.ndarray,
    y_fit: np.ndarray,
    w_fit: np.ndarray,
) -> Pipeline:
    """Ajusta MCO ponderado con imputación por mediana en el conjunto de ajuste."""
    pipe = Pipeline([
        ("imputer", SimpleImputer(strategy="median")),
        ("ols", LinearRegression()),
    ])
    pipe.fit(x_fit, y_fit, ols__sample_weight=np.asarray(w_fit, dtype=float))
    return pipe


def _extract_coefficients(pipe: Pipeline, feature_names: list[str]) -> list[dict[str, float | str]]:
    ols: LinearRegression = pipe.named_steps["ols"]
    coefs = [
        {"variable": name, "coeficiente": float(val)}
        for name, val in zip(feature_names, ols.coef_)
    ]
    coefs.sort(key=lambda r: abs(r["coeficiente"]), reverse=True)
    return coefs


def evaluate_ols_m1(
    splits: TemporalSplits | None = None,
    predictors: list[str] | None = None,
) -> dict[str, Any]:
    """Evalúa MCO ponderado en M1 (pseudopanel anual, train 2021-23, val 2024, test 2025)."""
    if splits is None or predictors is None:
        _, loaded_predictors, loaded_splits = load_panel_m1()
        splits = splits or loaded_splits
        predictors = predictors or loaded_predictors

    fb = FeatureBuilderM1(predictors=predictors, config=FeatureConfig())
    fb.fit(splits.train_full)

    x_fit = fb.transform(splits.train_fit)
    x_val = fb.transform(splits.train_val)
    x_full = fb.transform(splits.train_full)
    x_test = fb.transform(splits.test)

    model = fit_weighted_ols(
        x_fit,
        splits.train_fit[cfg_m1.TARGET].values,
        splits.train_fit[cfg_m1.WEIGHT].values,
    )

    smear = smearing_factor(
        splits.train_val[cfg_m1.TARGET].values,
        model.predict(x_val),
        splits.train_val[cfg_m1.WEIGHT].values,
    )

    def _eval(df_split: pd.DataFrame, x_mat: pd.DataFrame) -> dict[str, dict[str, float]]:
        return regression_metrics_both_scales(
            df_split[cfg_m1.TARGET].values,
            model.predict(x_mat),
            df_split[cfg_m1.WEIGHT].values,
            smearing=smear,
        )

    metrics = {
        "train_fit": _eval(splits.train_fit, x_fit),
        "train_val": _eval(splits.train_val, x_val),
        "train_full": _eval(splits.train_full, x_full),
        "test": _eval(splits.test, x_test),
    }

    ols: LinearRegression = model.named_steps["ols"]
    return {
        "modelo": "ols",
        "granularity": cfg_m1.GRANULARITY,
        "n_predictors_base": len(predictors),
        "n_features_total": len(fb.feature_names_),
        "feature_names": list(fb.feature_names_),
        "smearing_factor": float(smear),
        "intercept": float(ols.intercept_),
        "metricas": metrics,
        "metricas_test": metrics["test"],
        "coeficientes": _extract_coefficients(model, fb.feature_names_),
    }


def evaluate_ols_m2(
    df: pd.DataFrame | None = None,
    predictors: list[str] | None = None,
) -> dict[str, Any]:
    """Evalúa MCO ponderado en M2 (hogares ENEMDU, train 2021-24, test 2025, 58 predictores)."""
    if df is None:
        df = load_panel_m2()
    df = df.copy()
    if cfg_m2.TARGET not in df.columns:
        df[cfg_m2.TARGET] = np.log(df[cfg_m2.INGPC].clip(lower=1e-6))

    predictors = predictors or load_predictors_m2(df)
    train = df[df["anio"].isin(cfg_m2.ANIOS_TRAIN)].copy()
    test = df[df["anio"] == cfg_m2.ANIO_TEST].copy()
    if train.empty or test.empty:
        raise ValueError("Particiones train/test vacías en M2; revise el panel hogar.")

    val_year = cfg_m2.ANIO_TEST - 1
    fit = train[train["anio"] < val_year].copy() if val_year in set(train["anio"]) else train
    val = train[train["anio"] == val_year].copy()
    if fit.empty:
        fit = train
    if val.empty:
        val = train.sample(frac=0.2, random_state=42)

    fb = FeatureBuilderM2(predictors)
    x_fit = fb.fit_transform(fit)
    x_val = fb.transform(val)
    x_tr = fb.transform(train)
    x_te = fb.transform(test)

    # Factor de Duan estimado fuera de muestra (ajuste 2021-23, residuos 2024)
    ols_fit = fit_weighted_ols(x_fit, fit[cfg_m2.TARGET].values, fit[cfg_m2.WEIGHT].values)
    smear = smearing_factor(
        val[cfg_m2.TARGET].values,
        ols_fit.predict(x_val),
        val[cfg_m2.WEIGHT].values,
    )

    # Reajuste final en todo train (2021-24), equivalente a RF y XGBoost en train_m2.py
    ols_full = fit_weighted_ols(x_tr, train[cfg_m2.TARGET].values, train[cfg_m2.WEIGHT].values)
    pred_test = ols_full.predict(x_te)

    metrics_test = regression_metrics_both_scales(
        test[cfg_m2.TARGET].values,
        pred_test,
        test[cfg_m2.WEIGHT].values,
        smearing=smear,
    )

    # Clasificación de pobreza en test 2025 (naive, smearing y smearing recalibrado)
    test_sc = test.copy()
    test_sc["ingpc_pred_naive"] = np.exp(pred_test)
    test_sc["ingpc_pred"] = smear * test_sc["ingpc_pred_naive"]

    line_obs = calibrate_poverty_line(
        test[cfg_m2.INGPC].values,
        test["pobreza_linea"].values,
        test[cfg_m2.WEIGHT].values,
    )
    pobreza_obs = poverty_rates_by_group(
        test, ingpc_col=cfg_m2.INGPC, line=line_obs, weight_col=cfg_m2.WEIGHT
    )
    pobreza_pred = {
        key: poverty_rates_by_group(
            test_sc, ingpc_col=col, line=line_obs, weight_col=cfg_m2.WEIGHT
        )
        for key, col in (("naive", "ingpc_pred_naive"), ("smearing", "ingpc_pred"))
    }
    clasif = {
        key: poverty_classification_metrics(
            test["pobreza_linea"].values,
            (test_sc[col] < line_obs).values,
            test[cfg_m2.WEIGHT].values,
        )
        for key, col in (("naive", "ingpc_pred_naive"), ("smearing", "ingpc_pred"))
    }

    # Recalibración del umbral aprendida en validación 2024 (sin fuga de 2025)
    ingpc_pred_val = smear * np.exp(ols_full.predict(x_val))
    line_val = calibrate_poverty_line(
        val[cfg_m2.INGPC].values,
        val["pobreza_linea"].values,
        val[cfg_m2.WEIGHT].values,
    )
    factor_recal = poverty_threshold_recalibration_factor(
        ingpc_pred_val, val["pobreza_linea"].values, val[cfg_m2.WEIGHT].values, line_val
    )
    umbral_recal_test = factor_recal * line_obs
    poor_pred_recal = (test_sc["ingpc_pred"] < umbral_recal_test).values
    clasif["smearing_recalibrado"] = poverty_classification_metrics(
        test["pobreza_linea"].values, poor_pred_recal, test[cfg_m2.WEIGHT].values
    )
    tasa_pred_recal = weighted_rate(poor_pred_recal.astype(float), test[cfg_m2.WEIGHT].values)

    ols_est: LinearRegression = ols_full.named_steps["ols"]
    return {
        "modelo": "ols",
        "n_train": int(len(train)),
        "n_test": int(len(test)),
        "n_predictors": len(predictors),
        "predictors": list(predictors),
        "smearing_factor": float(smear),
        "intercept": float(ols_est.intercept_),
        "metricas_test": metrics_test,
        "linea_pobreza_test_usd": float(line_obs),
        "pobreza_test_obs": float(pobreza_obs["tasa_pobreza"].iloc[0]),
        "pobreza_test_pred": {
            key: float(df_p["tasa_pobreza"].iloc[0]) for key, df_p in pobreza_pred.items()
        },
        "clasificacion_pobreza_test": clasif,
        "recalibracion_umbral": {
            "factor": float(factor_recal),
            "linea_validacion_2024_usd": float(line_val),
            "umbral_recalibrado_test_usd": float(umbral_recal_test),
            "pobreza_test_pred_recalibrada": float(tasa_pred_recal),
        },
        "coeficientes": _extract_coefficients(ols_full, predictors),
    }


def _metrics_row(modelo: str, smear: float | None, m: dict[str, dict[str, float]]) -> dict[str, Any]:
    return {
        "modelo": modelo,
        "n_test": m["log"]["n"],
        "factor_duan": smear,
        "rmse_log": m["log"]["rmse"],
        "mae_log": m["log"]["mae"],
        "r2_log": m["log"]["r2"],
        "rmse_usd": m["usd"]["rmse"],
        "mae_usd": m["usd"]["mae"],
        "r2_usd": m["usd"]["r2"],
        "rmse_usd_smearing": m["usd_smearing"]["rmse"],
        "mae_usd_smearing": m["usd_smearing"]["mae"],
        "r2_usd_smearing": m["usd_smearing"]["r2"],
    }


def _load_json_if_exists(path: Path) -> dict[str, Any] | None:
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    return None


def export_comparison_excel(
    ols_m1: dict[str, Any],
    ols_m2: dict[str, Any],
    out_xlsx: Path | None = None,
) -> Path:
    """Exporta tabla comparativa OLS vs Random Forest vs XGBoost en Excel."""
    out_xlsx = out_xlsx or (TABLES_DIR / "comparacion_ols_vs_ml.xlsx")
    out_xlsx.parent.mkdir(parents=True, exist_ok=True)

    m1_json = _load_json_if_exists(METRICS_DIR / "m1_resumen.json")
    m2_json = _load_json_if_exists(METRICS_DIR / "m2_resumen.json")

    rows_m1 = [_metrics_row("OLS (referencia lineal)", ols_m1["smearing_factor"], ols_m1["metricas_test"])]
    if m1_json:
        for key, label in (("random_forest", "Random Forest"), ("xgboost", "XGBoost (fijado)")):
            if key in m1_json.get("metricas_test", {}):
                rows_m1.append(
                    _metrics_row(
                        label,
                        m1_json.get("smearing_factors", {}).get(key),
                        m1_json["metricas_test"][key],
                    )
                )

    rows_m2 = [_metrics_row("OLS (referencia lineal)", ols_m2["smearing_factor"], ols_m2["metricas_test"])]
    if m2_json:
        for key, label in (("random_forest", "Random Forest"), ("xgboost", "XGBoost (fijado)")):
            if key in m2_json.get("metricas_test", {}):
                rows_m2.append(
                    _metrics_row(
                        label,
                        m2_json.get("smearing_factors", {}).get(key),
                        m2_json["metricas_test"][key],
                    )
                )

    clasif_rows = []
    for variant in ("naive", "smearing", "smearing_recalibrado"):
        c_ols = ols_m2["clasificacion_pobreza_test"][variant]
        clasif_rows.append({"modelo": "OLS (referencia lineal)", "retransformacion": variant, **c_ols})
        if m2_json and variant in m2_json.get("clasificacion_pobreza_test", {}):
            c_xgb = m2_json["clasificacion_pobreza_test"][variant]
            clasif_rows.append({"modelo": "XGBoost (fijado)", "retransformacion": variant, **c_xgb})

    with pd.ExcelWriter(out_xlsx, engine="openpyxl") as writer:
        pd.DataFrame(rows_m1).to_excel(writer, sheet_name="M1_comparacion", index=False)
        pd.DataFrame(rows_m2).to_excel(writer, sheet_name="M2_comparacion", index=False)
        pd.DataFrame(clasif_rows).to_excel(writer, sheet_name="M2_clasificacion_pobreza", index=False)
        pd.DataFrame(ols_m1["coeficientes"]).to_excel(writer, sheet_name="M1_coeficientes_ols", index=False)
        pd.DataFrame(ols_m2["coeficientes"]).to_excel(writer, sheet_name="M2_coeficientes_ols", index=False)

    return out_xlsx


def run_baseline_ols(save_outputs: bool = True) -> dict[str, Any]:
    """Ejecuta MCO ponderado en M1 y M2, guarda JSON y tabla comparativa en Excel."""
    ols_m1 = evaluate_ols_m1()
    ols_m2 = evaluate_ols_m2()

    summary = {
        "fecha": str(datetime.now()),
        "descripcion": (
            "Modelo lineal de referencia (MCO ponderado con imputación por mediana "
            "en train) evaluado bajo las mismas particiones temporales, pesos, "
            "predictores y factor de Duan (validación 2024) que M1 y M2."
        ),
        "m1_ols": {k: v for k, v in ols_m1.items() if k != "coeficientes"},
        "m2_ols": {k: v for k, v in ols_m2.items() if k != "coeficientes"},
    }

    if save_outputs:
        METRICS_DIR.mkdir(parents=True, exist_ok=True)
        save_json(summary, METRICS_DIR / "baseline_ols_resumen.json")
        xlsx_path = export_comparison_excel(ols_m1, ols_m2)
        summary["excel_comparativo"] = str(xlsx_path)

    m1_t = ols_m1["metricas_test"]
    m2_t = ols_m2["metricas_test"]
    c2 = ols_m2["clasificacion_pobreza_test"]["smearing_recalibrado"]
    print(
        f"[M1 OLS] n={m1_t['log']['n']} | R2(log)={m1_t['log']['r2']:.4f} "
        f"| RMSE(log)={m1_t['log']['rmse']:.4f} "
        f"| RMSE(USD, Duan)={m1_t['usd_smearing']['rmse']:.2f} "
        f"| R2(USD, Duan)={m1_t['usd_smearing']['r2']:.4f} "
        f"| Duan={ols_m1['smearing_factor']:.4f}"
    )
    print(
        f"[M2 OLS] n={m2_t['log']['n']} | R2(log)={m2_t['log']['r2']:.4f} "
        f"| RMSE(log)={m2_t['log']['rmse']:.4f} "
        f"| RMSE(USD, Duan)={m2_t['usd_smearing']['rmse']:.2f} "
        f"| R2(USD, Duan)={m2_t['usd_smearing']['r2']:.4f} "
        f"| Duan={ols_m2['smearing_factor']:.4f} "
        f"| Recal factor={ols_m2['recalibracion_umbral']['factor']:.4f} "
        f"| Acc={c2['accuracy']:.3f} Prec={c2['precision']:.3f} "
        f"Recall={c2['recall']:.3f} F1={c2['f1']:.3f}"
    )
    return summary


if __name__ == "__main__":
    run_baseline_ols()
