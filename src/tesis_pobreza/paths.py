"""
Rutas centralizadas y portables del proyecto.

Todas las rutas se resuelven respecto a la raíz del repositorio y admiten
sobreescritura opcional mediante variables de entorno (`TESIS_DATA_DIR`,
`TESIS_RAW_DIR`, `TESIS_PROCESSED_DIR`, `TESIS_EXTERNAL_DIR`,
`TESIS_ORIGEN_DATA`) para apuntar a datos almacenados fuera del repositorio
(por ejemplo, un disco local con las bases pesadas de INEC/MDH).
"""
from __future__ import annotations

import os
from pathlib import Path


def _env_path(var_name: str, default: Path) -> Path:
    val = os.environ.get(var_name, "").strip()
    return Path(val) if val else default


def _pred_path(filename: str, processed_dir: Path, repo_processed_dir: Path) -> Path:
    candidate = processed_dir / filename
    if candidate.exists():
        return candidate
    return repo_processed_dir / filename


# Raíz del repositorio (src/tesis_pobreza/paths.py -> parents[2])
PROJECT_ROOT = Path(__file__).resolve().parents[2]

_REPO_DATA_DIR = PROJECT_ROOT / "data"
_REPO_PROCESSED_DIR = _REPO_DATA_DIR / "processed"

DATA_DIR = _env_path("TESIS_DATA_DIR", _REPO_DATA_DIR)
RAW_DIR = _env_path("TESIS_RAW_DIR", DATA_DIR / "raw")
PROCESSED_DIR = _env_path("TESIS_PROCESSED_DIR", DATA_DIR / "processed")
EXTERNAL_DIR = _env_path("TESIS_EXTERNAL_DIR", DATA_DIR / "external")

ARTIFACTS_DIR = PROJECT_ROOT / "artifacts"
MODELS_DIR = ARTIFACTS_DIR / "models"
METRICS_DIR = ARTIFACTS_DIR / "metrics"
POLICY_DIR = ARTIFACTS_DIR / "policy"

REPORTS_DIR = PROJECT_ROOT / "reports"
FIGURES_DIR = REPORTS_DIR / "figures"
TABLES_DIR = REPORTS_DIR / "tables"

# --- Archivos procesados clave (generados por procesamiento/) ---
RUTA_PSEUDOPANEL = PROCESSED_DIR / "11_pseudopanel_lags.parquet"
RUTA_PANEL_HOGAR = PROCESSED_DIR / "01_panel_hogar_enemdu.parquet"
RUTA_BASE_ENTRENAMIENTO = PROCESSED_DIR / "03_base_entrenamiento.parquet"
RUTA_CPV_HOGAR = PROCESSED_DIR / "04_base_cpv_hogar.parquet"
RUTA_ENEMDU_PERSONAS = PROCESSED_DIR / "01_enemdu_personas_2021_2025.parquet"
RUTA_ENEMDU_VIVIENDAS = PROCESSED_DIR / "02_enemdu_viviendas_2021_2025.parquet"
RUTA_BONOS_HOGAR = PROCESSED_DIR / "14_bonos_enemdu_hogar.parquet"

RUTA_MDH_BENEFICIARIOS = RAW_DIR / "bonos" / "aggregados" / "mdh_beneficiarios_mensual.csv"

POLICY_M1_PROJECTION = POLICY_DIR / "m1_proyeccion_2026"
POLICY_M1_BONOS = POLICY_DIR / "m1_sensibilidad_bonos"

# --- Observatorio / mapa de pobreza (geo) ---
CARTOGRAFIA_DIR = EXTERNAL_DIR / "cartografia"
RUTA_GPKG_SECTORES = CARTOGRAFIA_DIR / "sectores_censales" / "sectores_anonimizados.gpkg"
GPKG_LAYER_SECTORES = "sectores_anonimizados_indicadores_censo_2022"

MAPA_POBREZA_DIR = POLICY_DIR / "m2_mapa_pobreza"
GEO_DIR = DATA_DIR / "geo"
GEO_TILES_DIR = GEO_DIR / "tiles"

WEB_DIR = PROJECT_ROOT / "web"
WEB_PUBLIC_DATA_DIR = WEB_DIR / "public" / "data"

RUTA_PRED_M1_ML = _pred_path("12_predictores_ml.csv", PROCESSED_DIR, _REPO_PROCESSED_DIR)
RUTA_PRED_M1_ECON = _pred_path("09_predictores_M1.csv", PROCESSED_DIR, _REPO_PROCESSED_DIR)
RUTA_PRED_M2 = _pred_path("10_predictores_M2.csv", PROCESSED_DIR, _REPO_PROCESSED_DIR)

# Origen externo opcional para sincronización local (configurable vía TESIS_ORIGEN_DATA)
ORIGEN_ONEDRIVE = _env_path("TESIS_ORIGEN_DATA", DATA_DIR)
