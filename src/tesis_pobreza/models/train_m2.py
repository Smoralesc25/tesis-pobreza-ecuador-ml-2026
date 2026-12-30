"""
Entrenamiento M2 (hogares): RF vs XGBoost.

Train 2021-2024, test 2025. Modelo fijado sugerido: el de mayor R² test.
"""
from __future__ import annotations

from datetime import datetime

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor

from tesis_pobreza.data.load import load_panel_m2
from tesis_pobreza.features.build_features_m2 import FeatureBuilderM2
from tesis_pobreza.models.config_m2 import (
    ANIO_TEST,
    ANIOS_TRAIN,
    INGPC,
    LINEA_POBREZA_2022,
    METADATA_COLS,
    OUT_METRICS,
    OUT_MODELS,
    RF_PARAMS,
    RUTA_PRED,
    TARGET,
    WEIGHT,
    XGB_PARAMS,
)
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


def _load_predictors(df: pd.DataFrame) -> list[str]:
    if RUTA_PRED.exists():
        pred = pd.read_csv(RUTA_PRED)
        col = "variable" if "variable" in pred.columns else pred.columns[0]
        if "seleccionada" in pred.columns:
            vars_ = pred.loc[pred["seleccionada"] == True, col].tolist()  # noqa: E712
        else:
            vars_ = pred[col].tolist()
        return [c for c in vars_ if c in df.columns]

    exclude = METADATA_COLS | {TARGET, INGPC, "ln_ingpc", "anio", "split", "fuente"}
    return sorted(
        c for c in df.select_dtypes(include=[np.number]).columns if c not in exclude
    )


def _fit_rf(x_fit, y_fit, w_fit):
    model = RandomForestRegressor(**RF_PARAMS)
    model.fit(x_fit, y_fit, sample_weight=w_fit)
    return model


def _fit_xgb(x_fit, y_fit, w_fit, x_val, y_val, w_val):
    from xgboost import XGBRegressor

    params = {k: v for k, v in XGB_PARAMS.items() if k != "early_stopping_rounds"}
    early = XGB_PARAMS.get("early_stopping_rounds", 80)
    model = XGBRegressor(**params, early_stopping_rounds=early)
    model.fit(
        x_fit, y_fit,
        sample_weight=w_fit,
        eval_set=[(x_val, y_val)],
        sample_weight_eval_set=[w_val],
        verbose=False,
    )
    return model


def _refit_xgb_full(x, y, w, n_estimators: int):
    """Reajusta XGB en todo el train con la mejor iteración (sin early stopping)."""
    from xgboost import XGBRegressor

    params = {k: v for k, v in XGB_PARAMS.items() if k != "early_stopping_rounds"}
    params["n_estimators"] = max(int(n_estimators), 1)
    model = XGBRegressor(**params)
    model.fit(x, y, sample_weight=w)
    return model


def train_m2() -> dict:
    """Entrena M2, guarda artefactos y métricas de pobreza test."""
    df = load_panel_m2()
    if TARGET not in df.columns:
        df[TARGET] = np.log(df[INGPC].clip(lower=1e-6))

    predictors = _load_predictors(df)
    train = df[df["anio"].isin(ANIOS_TRAIN)].copy()
    test = df[df["anio"] == ANIO_TEST].copy()
    if train.empty or test.empty:
        raise ValueError("Particiones train/test vacías; revise el panel hogar.")

    # Val = último año de train (2024) para early stopping XGB
    fit = train[train["anio"] < ANIO_TEST - 1].copy() if (ANIO_TEST - 1) in set(train["anio"]) else train
    val = train[train["anio"] == (ANIO_TEST - 1)].copy()
    if fit.empty:
        fit = train
    if val.empty:
        val = train.sample(frac=0.2, random_state=42)

    fb = FeatureBuilderM2(predictors)
    x_fit = fb.fit_transform(fit)
    x_val = fb.transform(val)
    x_tr = fb.transform(train)
    x_te = fb.transform(test)

    results = {}
    models = {}
    preds_test = {}
    smearing = {}

    # RF: primero se ajusta en 2021-23 solo para estimar el factor de Duan con
    # residuos fuera de muestra (val 2024); el modelo final se ajusta en todo
    # el train (2021-24), igual que XGB reajustado — comparación justa.
    rf_fit = _fit_rf(x_fit, fit[TARGET].values, fit[WEIGHT].values)
    smearing["random_forest"] = smearing_factor(
        val[TARGET].values, rf_fit.predict(x_val), val[WEIGHT].values
    )
    rf = _fit_rf(x_tr, train[TARGET].values, train[WEIGHT].values)
    preds_test["random_forest"] = rf.predict(x_te)
    results["random_forest"] = regression_metrics_both_scales(
        test[TARGET].values, preds_test["random_forest"], test[WEIGHT].values,
        smearing=smearing["random_forest"],
    )
    models["random_forest"] = rf

    # XGB: early stopping en val 2024 para fijar nº de árboles; luego se
    # reajusta en todo el train con esa mejor iteración.
    xgb_es = _fit_xgb(
        x_fit, fit[TARGET].values, fit[WEIGHT].values,
        x_val, val[TARGET].values, val[WEIGHT].values,
    )
    smearing["xgboost"] = smearing_factor(
        val[TARGET].values, xgb_es.predict(x_val), val[WEIGHT].values
    )
    best_iter = getattr(xgb_es, "best_iteration", None)
    n_estimators = (best_iter + 1) if best_iter is not None else XGB_PARAMS["n_estimators"]
    xgb = _refit_xgb_full(x_tr, train[TARGET].values, train[WEIGHT].values, n_estimators)
    preds_test["xgboost"] = xgb.predict(x_te)
    results["xgboost"] = regression_metrics_both_scales(
        test[TARGET].values, preds_test["xgboost"], test[WEIGHT].values,
        smearing=smearing["xgboost"],
    )
    models["xgboost"] = xgb

    # Selección: menor RMSE en test sobre el ingreso real (USD, Duan)
    best = min(results, key=lambda m: results[m]["usd_smearing"]["rmse"])

    # Pobreza con la predicción del modelo fijado, en dos retransformaciones.
    # Nota: Duan corrige la MEDIA del ingreso, pero la predicción comprime la
    # distribución (regresión a la media); al subir todos los ingresos, la
    # tasa de pobreza (un cuantil) tiende a subestimarse. Se reportan ambas.
    test_sc = test.copy()
    test_sc["ingpc_pred_naive"] = np.exp(preds_test[best])
    test_sc["ingpc_pred"] = smearing[best] * test_sc["ingpc_pred_naive"]
    line_obs = calibrate_poverty_line(
        test[INGPC].values, test["pobreza_linea"].values, test[WEIGHT].values
    )
    pobreza_obs = poverty_rates_by_group(test, ingpc_col=INGPC, line=line_obs, weight_col=WEIGHT)
    pobreza_pred = {
        key: poverty_rates_by_group(test_sc, ingpc_col=col, line=line_obs, weight_col=WEIGHT)
        for key, col in (("naive", "ingpc_pred_naive"), ("smearing", "ingpc_pred"))
    }

    # Clasificación de pobreza a nivel hogar (focalización), ambas variantes
    clasif = {
        key: poverty_classification_metrics(
            test["pobreza_linea"].values,
            (test_sc[col] < line_obs).values,
            test[WEIGHT].values,
        )
        for key, col in (("naive", "ingpc_pred_naive"), ("smearing", "ingpc_pred"))
    }

    # --- Recalibración del umbral de pobreza (aprendida en validación 2024) ---
    # El ingreso predicho comprime la cola baja (regresión a la media) y subestima
    # la pobreza al clasificar con la línea oficial. Se aprende un factor τ/línea en
    # 2024 y se aplica a 2025 (y, en el scoring, a la línea del censo 2022): corrige
    # el sesgo y mejora la focalización (sensibilidad) sin usar el año de prueba.
    pred_val_best = models[best].predict(x_val)
    ingpc_pred_val = smearing[best] * np.exp(pred_val_best)
    line_val = calibrate_poverty_line(
        val[INGPC].values, val["pobreza_linea"].values, val[WEIGHT].values
    )
    factor_recal = poverty_threshold_recalibration_factor(
        ingpc_pred_val, val["pobreza_linea"].values, val[WEIGHT].values, line_val
    )
    umbral_recal_test = factor_recal * line_obs
    poor_pred_recal = (test_sc["ingpc_pred"] < umbral_recal_test).values
    clasif["smearing_recalibrado"] = poverty_classification_metrics(
        test["pobreza_linea"].values, poor_pred_recal, test[WEIGHT].values
    )
    tasa_pred_recal = weighted_rate(
        poor_pred_recal.astype(float), test[WEIGHT].values
    )

    out_dir = OUT_MODELS / "m2"
    out_dir.mkdir(parents=True, exist_ok=True)
    joblib.dump(models[best], out_dir / f"modelo_{best}.joblib")
    joblib.dump(fb, out_dir / "feature_builder.joblib")
    joblib.dump(predictors, out_dir / "predictors.joblib")
    joblib.dump(
        {
            "model": models[best],
            "feature_builder": fb,
            "predictors": predictors,
            "modelo": best,
            "smearing_factor": smearing[best],
            "factor_recalibracion_umbral": float(factor_recal),
            "linea_ref_calibracion_usd": float(LINEA_POBREZA_2022),
        },
        OUT_MODELS / "m2_best.joblib",
    )

    meta = {
        "fecha": str(datetime.now()),
        "modelo_fijado": best,
        "criterio_seleccion": (
            "menor RMSE en test sobre ingreso real (USD/mes pc, "
            "retransformación con factor de Duan)"
        ),
        "n_train": len(train),
        "n_test": len(test),
        "n_predictors": len(predictors),
        "predictors": predictors,
        "smearing_factors": smearing,
        "xgb_n_estimators_refit": int(n_estimators),
        "metricas_test": results,
        "nota_escalas": (
            "El target de entrenamiento siempre es ln(ingpc). Las métricas 'log' "
            "son sobre esa escala; 'usd' evalúa exp(pred) contra el ingreso real; "
            "'usd_smearing' aplica además el factor de Duan estimado en validación "
            "2024 para corregir el sesgo de retransformación."
        ),
        "linea_pobreza_test_usd": line_obs,
        "pobreza_test_obs": float(pobreza_obs["tasa_pobreza"].iloc[0]),
        "pobreza_test_pred": {
            key: float(df_p["tasa_pobreza"].iloc[0]) for key, df_p in pobreza_pred.items()
        },
        "nota_pobreza": (
            "'naive' clasifica con exp(pred); 'smearing' con exp(pred) x factor de "
            "Duan. Duan corrige la media del ingreso pero, como la predicción "
            "comprime la distribución, tiende a subestimar la tasa de pobreza."
        ),
        "clasificacion_pobreza_test": clasif,
        "recalibracion_umbral": {
            "factor": float(factor_recal),
            "linea_validacion_2024_usd": float(line_val),
            "umbral_recalibrado_test_usd": float(umbral_recal_test),
            "pobreza_test_pred_recalibrada": float(tasa_pred_recal),
            "nota": (
                "Factor τ/línea aprendido con el ingreso predicho (Duan) en la "
                "validación 2024 para reproducir la tasa observada; aplicado a la "
                "línea de 2025 (test) y, en el scoring, a la línea del censo 2022. "
                "Corrige el sesgo de subestimación y mejora la sensibilidad de la "
                "clasificación sin usar el año de prueba (sin fuga)."
            ),
        },
    }
    OUT_METRICS.mkdir(parents=True, exist_ok=True)
    save_json(meta, OUT_METRICS / "m2_resumen.json")

    # Comparación de modelos (tabla pequeña → xlsx)
    comp_rows = []
    for name, res in results.items():
        row = {"modelo": name, "muestra": "test", "n": res["log"]["n"]}
        for scale in ("log", "usd", "usd_smearing"):
            for m in ("rmse", "mae", "r2"):
                row[f"{m}_{scale}"] = res[scale][m]
        comp_rows.append(row)
    pd.DataFrame(comp_rows).to_excel(OUT_METRICS / "m2_comparacion_modelos.xlsx", index=False)

    # Predicciones test para reportes (~100k filas → parquet)
    pred_df = test[["anio"]].copy() if "anio" in test.columns else pd.DataFrame(index=test.index)
    if "id_hogar" in test.columns:
        pred_df["id_hogar"] = test["id_hogar"].values
    pred_df["fexp"] = test[WEIGHT].values
    pred_df["ln_ingpc"] = test[TARGET].values
    pred_df["ingpc"] = test[INGPC].values
    pred_df["pobreza_obs"] = test["pobreza_linea"].values
    pred_df["y_pred"] = preds_test[best]
    pred_df["ingpc_pred"] = np.exp(pred_df["y_pred"])
    pred_df["ingpc_pred_smearing"] = smearing[best] * pred_df["ingpc_pred"]
    pred_df.to_parquet(out_dir / "predicciones_test.parquet", index=False)

    print(
        f"Mejor M2: {best} | R2 test(log)={results[best]['log']['r2']:.4f} "
        f"| RMSE test(USD, Duan)={results[best]['usd_smearing']['rmse']:.2f} "
        f"| F1 pobreza naive={clasif['naive']['f1']:.3f} "
        f"smearing={clasif['smearing']['f1']:.3f} "
        f"recal={clasif['smearing_recalibrado']['f1']:.3f} "
        f"(factor={factor_recal:.3f}, recall_recal="
        f"{clasif['smearing_recalibrado']['recall']:.3f})"
    )
    return meta


if __name__ == "__main__":
    train_m2()
