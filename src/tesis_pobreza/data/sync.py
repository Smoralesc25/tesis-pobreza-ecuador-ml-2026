"""
Sincroniza artefactos procesados desde el proyecto OneDrive histórico.

No modifica el origen; solo copia a data/processed/.
"""
from __future__ import annotations

import shutil
from pathlib import Path

from tesis_pobreza.paths import ORIGEN_ONEDRIVE, PROCESSED_DIR

# (relativo al origen, nombre destino en processed/)
SYNC_MAP = [
    ("02_procesamiento/outputs/01_enemdu_personas_2021_2025.parquet", "01_enemdu_personas_2021_2025.parquet"),
    ("02_procesamiento/outputs/02_enemdu_viviendas_2021_2025.parquet", "02_enemdu_viviendas_2021_2025.parquet"),
    ("02_procesamiento/outputs/03_base_entrenamiento.parquet", "03_base_entrenamiento.parquet"),
    ("02_procesamiento/outputs/04_base_cpv_hogar.parquet", "04_base_cpv_hogar.parquet"),
    ("03_modelo_cohortes_M1/modelamiento/M1/outputs/11_pseudopanel_lags.parquet", "11_pseudopanel_lags.parquet"),
    ("04_modelo_hogares_M2/modelamiento/M2/outputs/01_panel_hogar_enemdu.parquet", "01_panel_hogar_enemdu.parquet"),
    ("03_modelo_cohortes_M1/modelamiento/M1/outputs/09_predictores_M1.csv", "09_predictores_M1.csv"),
    ("03_modelo_cohortes_M1/modelamiento/M1/python/outputs/12_predictores_ml.csv", "12_predictores_ml.csv"),
    ("04_modelo_hogares_M2/modelamiento/M2/outputs/10_predictores_M2.csv", "10_predictores_M2.csv"),
]


def sync_processed(*, force: bool = False) -> list[str]:
    """Copia archivos clave del origen. Retorna lista de archivos sincronizados."""
    if not ORIGEN_ONEDRIVE.exists():
        raise FileNotFoundError(f"No se encuentra el origen: {ORIGEN_ONEDRIVE}")

    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    done = []
    for rel, name in SYNC_MAP:
        src = ORIGEN_ONEDRIVE / rel
        dst = PROCESSED_DIR / name
        if not src.exists():
            print(f"[skip] no existe en origen: {rel}")
            continue
        if dst.exists() and not force:
            print(f"[ok] ya existe: {name}")
            done.append(name)
            continue
        shutil.copy2(src, dst)
        print(f"[copy] {name}")
        done.append(name)
    return done


def inventory_processed() -> pd_inventory:
    """Lista archivos en data/processed con tamaño."""
    rows = []
    for p in sorted(PROCESSED_DIR.glob("*")):
        if p.name == ".gitkeep":
            continue
        rows.append({"archivo": p.name, "mb": round(p.stat().st_size / 1e6, 2)})
    return rows


# alias tipado suave para evitar import circular de pandas en type hint
pd_inventory = list
