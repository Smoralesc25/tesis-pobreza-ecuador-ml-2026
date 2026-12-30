"""Configuración central M2 — hogares ENEMDU + scoring CPV."""
from tesis_pobreza.paths import METRICS_DIR, MODELS_DIR, RUTA_CPV_HOGAR, RUTA_PANEL_HOGAR, RUTA_PRED_M2

TARGET = "ln_ingpc"
INGPC = "ingpc"
WEIGHT = "fexp"
SPLIT = "split"
ID_HOGAR = "id_hogar"

ANIOS_TRAIN = (2021, 2022, 2023, 2024)
ANIO_TEST = 2025
ANIO_CENSO = 2022
LINEA_POBREZA_2022 = 91.66666666666671
V01_COLECTIVA_MIN = 6

SEL_EXCLUDE = {
    "pobreza_linea", "pobreza_extrema", "ipm_pobre", "nbi_pobre", "nbi_pobre_2dim",
    "total_miembros", "total_ocupados", "hogar_sin_seg_salud", "hogar_priv_salud",
    "razon_dependencia",
}

METADATA_COLS = {
    "id_hogar", "periodo", "anio", "split", "fexp", "id_cohorte",
    "quinque_label", "sexo", "cod_provincia", "cod_region", "id_sector",
    "cod_canton", "cod_parroquia",
}

XGB_PARAMS = {
    "n_estimators": 3000,
    "max_depth": 6,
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
    "n_estimators": 500,
    "max_depth": 16,
    "min_samples_leaf": 10,
    "min_samples_split": 30,
    "max_features": "sqrt",
    "random_state": 42,
    "n_jobs": -1,
}

RUTA_PANEL = RUTA_PANEL_HOGAR
RUTA_CPV = RUTA_CPV_HOGAR
RUTA_PRED = RUTA_PRED_M2
OUT_MODELS = MODELS_DIR
OUT_METRICS = METRICS_DIR
