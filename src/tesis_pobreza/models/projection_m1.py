"""Proyección de pobreza M1 a 2026 (cohortes + asignación a hogares)."""
from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd
from xgboost import XGBRegressor

from tesis_pobreza.data.load import load_panel_m1
from tesis_pobreza.features.build_features_m1 import FeatureBuilderM1, FeatureConfig
from tesis_pobreza.features.extrapolate import extrapolate_cohort_year
from tesis_pobreza.models.config_m1 import (
    ANIO_VAL,
    COHORT,
    INGPC,
    TARGET,
    WEIGHT,
    XGB_PARAMS,
)
from tesis_pobreza.models.splits import TemporalSplits
from tesis_pobreza.paths import POLICY_M1_PROJECTION, RUTA_BASE_ENTRENAMIENTO, TABLES_DIR
from tesis_pobreza.utils.metrics import regression_metrics_both_scales, save_json
from tesis_pobreza.utils.poverty import (
    compare_observed_vs_predicted_poverty,
    extrapolate_poverty_line,
    poverty_rates_by_group,
    weighted_rate,
)

ANIO_PROYECCION = 2026
MODELO = "xgboost"


def _fit_xgb(x_fit, y_fit, w_fit, x_val, y_val, w_val):
    model = XGBRegressor(**XGB_PARAMS)
    model.fit(
        x_fit,
        y_fit,
        sample_weight=w_fit,
        eval_set=[(x_val, y_val)],
        sample_weight_eval_set=[w_val],
        verbose=False,
    )
    return model


def train_final_model(
    splits: TemporalSplits,
    predictors: list[str],
) -> tuple[object, FeatureBuilderM1, dict[str, Any]]:
    """Ajuste final XGBoost sobre 2021-2024; métricas en test 2025."""
    fb = FeatureBuilderM1(predictors=predictors, config=FeatureConfig())
    fb.fit(splits.train_full)

    x_full = fb.transform(splits.train_full)
    y_full = splits.train_full[TARGET].values
    w_full = splits.train_full[WEIGHT].values

    x_val = fb.transform(splits.train_val)
    model = _fit_xgb(
        x_full, y_full, w_full,
        x_val, splits.train_val[TARGET].values, splits.train_val[WEIGHT].values,
    )

    metrics = {
        "train_full": regression_metrics_both_scales(
            y_full, model.predict(x_full), w_full
        )["log"],
        "test": regression_metrics_both_scales(
            splits.test[TARGET].values,
            model.predict(fb.transform(splits.test)),
            splits.test[WEIGHT].values,
        )["log"],
    }
    return model, fb, metrics


def predict_cohort_panel(
    model,
    fb: FeatureBuilderM1,
    panel: pd.DataFrame,
) -> pd.DataFrame:
    x = fb.transform(panel)
    out = panel[[COHORT, "anio"]].copy()
    out["ln_ingpc_pred"] = model.predict(x)
    out[INGPC] = np.exp(out["ln_ingpc_pred"])
    return out


def load_hogares(anio: int) -> pd.DataFrame:
    cols = ["id_hogar", COHORT, "cod_provincia", INGPC, "pobreza_linea", "fexp", "anio"]
    df = pd.read_parquet(RUTA_BASE_ENTRENAMIENTO, columns=cols)
    return df[df["anio"] == anio].copy()


def cohort_observed_ingpc(hogares: pd.DataFrame) -> pd.DataFrame:
    def _wmean(g: pd.DataFrame) -> float:
        return float(np.average(g[INGPC].values, weights=g["fexp"].values))

    return (
        hogares.groupby(COHORT, as_index=False)
        .apply(lambda g: pd.Series({"ingpc_cohort_obs": _wmean(g)}), include_groups=False)
    )


def assign_household_income(
    hogares: pd.DataFrame,
    cohort_preds: pd.DataFrame,
    anio: int,
    *,
    cohort_obs_ingpc: pd.DataFrame | None = None,
) -> pd.DataFrame:
    pred = cohort_preds[cohort_preds["anio"] == anio][
        [COHORT, "ln_ingpc_pred", INGPC]
    ].rename(columns={INGPC: f"{INGPC}_cohorte_pred"})
    out = hogares.merge(pred, on=COHORT, how="left")
    missing = out[f"{INGPC}_cohorte_pred"].isna().mean()
    if missing > 0:
        print(f"  Advertencia: {missing:.1%} hogares sin prediccion de cohorte")

    if cohort_obs_ingpc is not None:
        out = out.merge(cohort_obs_ingpc, on=COHORT, how="left")
        ratio = out[INGPC] / out["ingpc_cohort_obs"].clip(lower=1e-6)
        out[f"{INGPC}_pred"] = out[f"{INGPC}_cohorte_pred"] * ratio
    else:
        out[f"{INGPC}_pred"] = out[f"{INGPC}_cohorte_pred"]

    out["ln_ingpc_pred"] = np.log(out[f"{INGPC}_pred"].clip(lower=1e-6))
    return out


def mobility_matrix(
    hogares: pd.DataFrame,
    line_2025: float,
    line_2026: float,
) -> pd.DataFrame:
    tmp = hogares.copy()
    tmp["pobre_2025"] = tmp["pobreza_linea"].astype(int)
    tmp["pobre_2026"] = (tmp[f"{INGPC}_pred"] < line_2026).astype(int)

    rows = []
    for cohort, g in tmp.groupby(COHORT):
        w = g["fexp"].values
        p25 = weighted_rate(g["pobre_2025"].values, w)
        p26 = weighted_rate(g["pobre_2026"].values, w)
        ing25 = float(np.average(g[INGPC].values, weights=w))
        ing26 = float(np.average(g[f"{INGPC}_pred"].values, weights=w))
        rows.append({
            COHORT: cohort,
            "ingpc_2025_obs": ing25,
            "ingpc_2026_pred": ing26,
            "tasa_pobreza_2025": p25,
            "tasa_pobreza_2026_pred": p26,
            "delta_pobreza_pp": (p26 - p25) * 100,
        })
    return pd.DataFrame(rows).sort_values("delta_pobreza_pp")


def calibrate_lines_by_year() -> dict[int, float]:
    lines: dict[int, float] = {}
    for yr in range(2021, 2026):
        h = pd.read_parquet(
            RUTA_BASE_ENTRENAMIENTO,
            columns=[INGPC, "pobreza_linea", "fexp", "anio"],
        )
        h = h[h["anio"] == yr]
        if len(h):
            from tesis_pobreza.utils.poverty import calibrate_poverty_line
            lines[yr] = calibrate_poverty_line(
                h[INGPC].values, h["pobreza_linea"].values, h["fexp"].values
            )
    return lines


def run_projection(*, out_dir: Path | None = None) -> dict[str, Any]:
    """Ejecuta proyección 2026 con XGBoost y guarda artefactos."""
    out_dir = out_dir or POLICY_M1_PROJECTION
    out_dir.mkdir(parents=True, exist_ok=True)

    panel, predictors, splits = load_panel_m1()
    model, fb, metrics = train_final_model(splits, predictors)
    save_json(metrics, out_dir / "metrics_final.json")
    joblib.dump({"model": model, "feature_builder": fb}, out_dir / "artifact_final.joblib")

    pred_2025 = predict_cohort_panel(model, fb, splits.test)
    pred_2025.to_csv(out_dir / "predicciones_cohorte_2025.csv", index=False)

    pred_hist = predict_cohort_panel(
        model, fb, panel[panel["anio"].between(2021, ANIO_VAL)]
    )
    cohort_preds_for_lags = pd.concat([
        pred_hist[[COHORT, "anio", "ln_ingpc_pred"]],
        pred_2025[[COHORT, "anio", "ln_ingpc_pred"]],
    ], ignore_index=True)
    panel_2026 = extrapolate_cohort_year(
        panel, predictors, ANIO_PROYECCION, cohort_preds=cohort_preds_for_lags
    )
    pred_2026 = predict_cohort_panel(model, fb, panel_2026)
    pred_2026.to_csv(out_dir / "predicciones_cohorte_2026.csv", index=False)

    hog_2025 = load_hogares(2025)
    cohort_ref = cohort_observed_ingpc(hog_2025)
    hog_val = assign_household_income(hog_2025, pred_2025, 2025, cohort_obs_ingpc=cohort_ref)
    hog_proj = assign_household_income(
        hog_2025, pred_2026, ANIO_PROYECCION, cohort_obs_ingpc=cohort_ref
    )

    lines = calibrate_lines_by_year()
    line_2025 = lines.get(2025)
    line_2026 = extrapolate_poverty_line(lines, ANIO_PROYECCION)

    comp_nat, _ = compare_observed_vs_predicted_poverty(
        hog_val,
        ingpc_obs_col=INGPC,
        ingpc_pred_col=f"{INGPC}_pred",
        pobreza_obs_col="pobreza_linea",
    )
    comp_prov, _ = compare_observed_vs_predicted_poverty(
        hog_val,
        ingpc_obs_col=INGPC,
        ingpc_pred_col=f"{INGPC}_pred",
        pobreza_obs_col="pobreza_linea",
        group_col="cod_provincia",
    )
    comp_nat.to_csv(out_dir / "pobreza_validacion_2025_nacional.csv", index=False)
    comp_prov.to_csv(out_dir / "pobreza_validacion_2025_provincial.csv", index=False)

    pob_2026_nat = poverty_rates_by_group(
        hog_proj, ingpc_col=f"{INGPC}_pred", line=line_2026
    )
    pob_2026_prov = poverty_rates_by_group(
        hog_proj, ingpc_col=f"{INGPC}_pred", line=line_2026, group_col="cod_provincia"
    )
    pob_2026_nat["linea_pobreza_usd"] = line_2026
    pob_2026_prov["linea_pobreza_usd"] = line_2026
    pob_2026_nat.to_csv(out_dir / "pobreza_proyeccion_2026_nacional.csv", index=False)
    pob_2026_prov.to_csv(out_dir / "pobreza_proyeccion_2026_provincial.csv", index=False)

    mob = mobility_matrix(hog_proj, line_2025=line_2025, line_2026=line_2026)
    mob.to_csv(out_dir / "movilidad_cohortes_2025_2026.csv", index=False)

    t_obs = comp_nat["tasa_observada"].iloc[0] * 100
    t_pred = comp_nat["tasa_predicha_ingreso"].iloc[0] * 100
    t_2026 = pob_2026_nat["tasa_pobreza"].iloc[0] * 100

    summary = {
        "modelo": MODELO,
        "fecha": datetime.now().isoformat(),
        "lineas_pobreza": {str(k): v for k, v in sorted(lines.items())},
        "linea_2026": line_2026,
        "pobreza_2025_obs_pct": t_obs,
        "pobreza_2025_pred_pct": t_pred,
        "pobreza_2026_proyectada_pct": t_2026,
        "delta_2026_vs_obs_2025_pp": t_2026 - t_obs,
        "metricas_test_r2": metrics["test"]["r2"],
        "metricas_test_rmse": metrics["test"]["rmse"],
    }
    save_json(summary, out_dir / "resumen_proyeccion.json")
    (out_dir / "resumen.txt").write_text(
        "\n".join([
            f"Proyeccion M1 ({MODELO})",
            f"Pobreza 2025 obs: {t_obs:.2f}%",
            f"Pobreza 2025 pred: {t_pred:.2f}%",
            f"Pobreza 2026 proyectada: {t_2026:.2f}%",
            f"Linea 2026: USD {line_2026:.2f}",
        ]) + "\n",
        encoding="utf-8",
    )

    TABLES_DIR.mkdir(parents=True, exist_ok=True)
    with pd.ExcelWriter(TABLES_DIR / "m1_proyeccion_2026.xlsx", engine="openpyxl") as xl:
        comp_nat.to_excel(xl, sheet_name="validacion_2025", index=False)
        pob_2026_nat.to_excel(xl, sheet_name="proyeccion_2026", index=False)
        mob.head(50).to_excel(xl, sheet_name="movilidad_top50", index=False)

    print(f"Proyeccion 2026: {t_2026:.2f}% (linea USD {line_2026:.2f})")
    return summary
