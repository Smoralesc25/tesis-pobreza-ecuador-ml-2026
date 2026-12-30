"""
Robustez del pseudopanel M1 (evidencia para la tesis).

Dos ejercicios que responden a las críticas usuales a los pseudopaneles
construidos con ENEMDU:

1. Validación rolling-origin: se entrena hasta el año T-1 y se predice el año
   T, para T = 2023, 2024, 2025. Si el modelo generaliza en varios años de
   test distintos, el resultado no depende de un solo corte temporal.

2. Diagnóstico de celdas: tamaño muestral de las celdas cohorte × año
   (mediana, percentiles, % de celdas con ≥30 hogares), que documenta que la
   agregación anual controla el error de muestreo de las medias de cohorte
   (Deaton 1985; Verbeek & Nijman 1992).

Salida: reports/tables/m1_robustez.xlsx (hojas: ventanas, celdas).
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor

from tesis_pobreza.features.aggregate import to_annual
from tesis_pobreza.features.build_features_m1 import FeatureBuilderM1, FeatureConfig
from tesis_pobreza.features.select_features import load_or_select_predictors
from tesis_pobreza.models.config_m1 import INGPC, RF_PARAMS, TARGET, WEIGHT, XGB_PARAMS
from tesis_pobreza.paths import RUTA_PSEUDOPANEL, TABLES_DIR
from tesis_pobreza.utils.metrics import regression_metrics_both_scales

LAG1 = "ln_ingpc_lag1"


def _load_annual() -> pd.DataFrame:
    df = pd.read_parquet(RUTA_PSEUDOPANEL)
    if TARGET not in df.columns:
        df[TARGET] = np.log(df[INGPC].clip(lower=1e-6))
    return to_annual(df)


def cell_diagnostics(annual: pd.DataFrame) -> pd.DataFrame:
    """Tamaño muestral de las celdas cohorte × año."""
    g = annual.groupby("anio")["n_hogares_muestra"]
    out = pd.DataFrame({
        "n_celdas": g.size(),
        "hogares_mediana": g.median(),
        "hogares_p25": g.quantile(0.25),
        "hogares_p75": g.quantile(0.75),
        "hogares_min": g.min(),
        "pct_celdas_30_o_mas": g.apply(lambda s: 100 * (s >= 30).mean()),
    }).reset_index()
    return out


def _fit_rf(x, y, w):
    model = RandomForestRegressor(**RF_PARAMS)
    model.fit(x, y, sample_weight=w)
    return model


def _fit_xgb(x_fit, y_fit, w_fit, x_val, y_val, w_val):
    from xgboost import XGBRegressor

    params = {k: v for k, v in XGB_PARAMS.items() if k != "early_stopping_rounds"}
    early = XGB_PARAMS.get("early_stopping_rounds", 80)
    model = XGBRegressor(**params, early_stopping_rounds=early)
    model.fit(
        x_fit, y_fit, sample_weight=w_fit,
        eval_set=[(x_val, y_val)], sample_weight_eval_set=[w_val],
        verbose=False,
    )
    return model


def rolling_origin(
    annual: pd.DataFrame,
    predictors: list[str],
    test_years: tuple[int, ...] = (2023, 2024, 2025),
) -> pd.DataFrame:
    """Entrena con años < T y evalúa en T, para cada T en test_years."""
    df = annual.dropna(subset=[LAG1]).copy()
    rows = []
    for year in test_years:
        train = df[df["anio"] < year]
        test = df[df["anio"] == year]
        if train.empty or test.empty:
            continue

        fb = FeatureBuilderM1(predictors=predictors, config=FeatureConfig())
        fb.fit(train)
        x_tr, x_te = fb.transform(train), fb.transform(test)

        fitted = {"random_forest": _fit_rf(x_tr, train[TARGET].values, train[WEIGHT].values)}

        # XGB requiere un año de validación para early stopping
        val = train[train["anio"] == year - 1]
        fit_part = train[train["anio"] < year - 1]
        if not fit_part.empty and not val.empty:
            fitted["xgboost"] = _fit_xgb(
                fb.transform(fit_part), fit_part[TARGET].values, fit_part[WEIGHT].values,
                fb.transform(val), val[TARGET].values, val[WEIGHT].values,
            )

        for name, model in fitted.items():
            res = regression_metrics_both_scales(
                test[TARGET].values, model.predict(x_te), test[WEIGHT].values
            )
            rows.append({
                "anio_test": year,
                "modelo": name,
                "anios_train": f"{int(train['anio'].min())}-{int(train['anio'].max())}",
                "n_train": len(train),
                "n_test": len(test),
                "rmse_log": res["log"]["rmse"],
                "r2_log": res["log"]["r2"],
                "rmse_usd": res["usd"]["rmse"],
                "r2_usd": res["usd"]["r2"],
            })
    return pd.DataFrame(rows)


def run_robustness() -> pd.DataFrame:
    """Ejecuta ambos ejercicios y guarda m1_robustez.xlsx."""
    annual = _load_annual()
    celdas = cell_diagnostics(annual)
    predictors = load_or_select_predictors(annual.dropna(subset=[LAG1]))
    ventanas = rolling_origin(annual, predictors)

    TABLES_DIR.mkdir(parents=True, exist_ok=True)
    out = TABLES_DIR / "m1_robustez.xlsx"
    with pd.ExcelWriter(out, engine="openpyxl") as xw:
        ventanas.to_excel(xw, sheet_name="ventanas", index=False)
        celdas.to_excel(xw, sheet_name="celdas", index=False)

    print(f"Robustez M1 -> {out}")
    print(ventanas.to_string(index=False))
    return ventanas
