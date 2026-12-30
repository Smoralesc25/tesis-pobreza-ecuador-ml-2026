"""Configuración central M1 — pseudopanel de cohortes."""
from tesis_pobreza.paths import METRICS_DIR, MODELS_DIR, RUTA_PRED_M1_ML, RUTA_PSEUDOPANEL

TARGET = "ln_ingpc"
INGPC = "ingpc"
COHORT = "id_cohorte"
WEIGHT = "n_hogares_muestra"
TREND = "t"
SPLIT = "muestra"

# "anual" reduce ruido de celdas pequeñas (recomendado)
GRANULARITY = "anual"

ANIO_TRAIN_END = 2023
ANIO_VAL = 2024
ANIO_TEST = 2025

if GRANULARITY == "anual":
    Y_LAGS = ["ln_ingpc_lag1", "ln_ingpc_lag2"]
    USE_X_LAGS = False
    USE_TREND = False
else:
    Y_LAGS = ["ln_ingpc_lag1", "ln_ingpc_lag2", "ln_ingpc_lag3"]
    USE_X_LAGS = True
    USE_TREND = True

SEL_COR_MIN = 0.08
SEL_COR_PAIR_MAX = 0.90
SEL_MAX_FEATURES = 40
SEL_EXCLUDE = {
    "pobreza_linea", "pobreza_extrema", "ipm_pobre", "nbi_pobre", "nbi_pobre_2dim",
    "total_miembros", "total_ocupados", "hogar_sin_seg_salud", "hogar_priv_salud",
}
METADATA_COLS = {
    "id_cohorte", "periodo", "anio", "mes", "t", "muestra",
    "n_hogares_muestra", "n_hogares_poblacion",
}

XGB_PARAMS = {
    "n_estimators": 3000,
    "max_depth": 5,
    "learning_rate": 0.03,
    "subsample": 0.85,
    "colsample_bytree": 0.85,
    "reg_alpha": 0.5,
    "reg_lambda": 2.0,
    "min_child_weight": 5,
    "objective": "reg:squarederror",
    "random_state": 42,
    "n_jobs": -1,
    "early_stopping_rounds": 80,
}

RF_PARAMS = {
    "n_estimators": 400,
    "max_depth": 14,
    "min_samples_leaf": 8,
    "min_samples_split": 20,
    "max_features": "sqrt",
    "random_state": 42,
    "n_jobs": -1,
}

# Rutas (reexport para scripts)
RUTA_PP = RUTA_PSEUDOPANEL
RUTA_PRED_ML = RUTA_PRED_M1_ML
OUT_MODELS = MODELS_DIR
OUT_METRICS = METRICS_DIR
