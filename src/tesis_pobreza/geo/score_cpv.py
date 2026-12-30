"""
Scoring del CPV 2022 con el modelo M2 y agregación de pobreza por nivel.

Salida: artifacts/policy/m2_mapa_pobreza/pobreza_{nivel}.parquet|csv
        artifacts/policy/m2_mapa_pobreza/resumen_nacional.json

La tasa de pobreza se pondera por número de miembros del hogar (pobreza a nivel
de personas). El enmascaramiento marca sectores con pocos hogares.
"""
from __future__ import annotations

import json
from datetime import datetime

import joblib
import numpy as np
import pandas as pd

from tesis_pobreza.geo.config import (
    LINEA_POBREZA_2022,
    NIVELES,
    RETRANSFORM_MAPA,
    UMBRAL_HOGARES_SUPRESION,
)
from tesis_pobreza.paths import MAPA_POBREZA_DIR, MODELS_DIR, RUTA_CPV_HOGAR

WEIGHT_PERSONAS = "hogar_num_miembros"


def _cargar_modelo() -> dict:
    art = joblib.load(MODELS_DIR / "m2_best.joblib")
    return art


def _preparar_cpv(cpv: pd.DataFrame, predictors: list[str]) -> pd.DataFrame:
    """Repara columnas necesarias y deriva códigos geográficos faltantes."""
    # La base CPV trae total_hijos_hogar como _x/_y (artefacto de merge).
    if "total_hijos_hogar" not in cpv.columns:
        for alt in ("total_hijos_hogar_x", "total_hijos_hogar_y"):
            if alt in cpv.columns:
                cpv["total_hijos_hogar"] = cpv[alt]
                break

    # Códigos geográficos derivados del id_sector (12 dígitos).
    sec = cpv["id_sector"].astype(str).str.zfill(12)
    if "cod_provincia" not in cpv.columns:
        cpv["cod_provincia"] = sec.str[:2]
    if "cod_canton" not in cpv.columns:
        cpv["cod_canton"] = sec.str[:4]
    if "cod_parroquia" not in cpv.columns:
        cpv["cod_parroquia"] = sec.str[:6]
    cpv["cod_canton"] = cpv["cod_canton"].astype(str).str.zfill(4)
    cpv["id_sector"] = sec

    faltan = [p for p in predictors if p not in cpv.columns]
    if faltan:
        raise KeyError(f"Faltan predictoras en la base CPV: {faltan}")

    if WEIGHT_PERSONAS not in cpv.columns:
        cpv[WEIGHT_PERSONAS] = 1.0
    return cpv


def _agrega_nivel(cpv: pd.DataFrame, code_col: str) -> pd.DataFrame:
    """Agrega pobreza por un nivel geográfico (ponderada por personas)."""
    g = cpv.groupby(code_col, dropna=False)
    w = cpv[WEIGHT_PERSONAS].clip(lower=0).fillna(0)
    poor = cpv["pobre"].astype(float)

    df = pd.DataFrame({
        "n_hogares": g.size(),
        "n_personas": g[WEIGHT_PERSONAS].sum(min_count=1),
        "ingpc_mediana": g["ingpc_pred"].median(),
    })
    # Tasa ponderada por personas: sum(pobre*miembros)/sum(miembros)
    num = (poor * w).groupby(cpv[code_col], dropna=False).sum()
    den = w.groupby(cpv[code_col], dropna=False).sum()
    df["tasa_pobreza"] = (num / den.replace(0, np.nan))
    # Tasa a nivel de hogar (sin ponderar por personas)
    df["tasa_pobreza_hogar"] = g["pobre"].mean()

    df = df.reset_index().rename(columns={code_col: "codigo"})

    # Intervalo de confianza aproximado (proporción, n = hogares).
    p = df["tasa_pobreza"].clip(0, 1)
    n = df["n_hogares"].clip(lower=1)
    se = np.sqrt((p * (1 - p) / n).clip(lower=0))
    df["ic_low"] = (p - 1.96 * se).clip(lower=0)
    df["ic_high"] = (p + 1.96 * se).clip(upper=1)

    # Enmascaramiento por secreto estadístico.
    df["suprimido"] = df["n_hogares"] < UMBRAL_HOGARES_SUPRESION
    return df


def score_cpv() -> dict:
    """Ejecuta scoring del CPV y guarda tablas de pobreza por nivel."""
    art = _cargar_modelo()
    model = art["model"]
    fb = art["feature_builder"]
    predictors = art["predictors"]
    smearing = float(art.get("smearing_factor", 1.0))

    # Factor de recalibración del umbral aprendido en validación 2024 (train_m2).
    # Corrige la subestimación de pobreza que produce comprimir la distribución.
    factor_recal = float(art.get("factor_recalibracion_umbral", 1.0))
    umbral_recal = factor_recal * LINEA_POBREZA_2022

    cpv = pd.read_parquet(RUTA_CPV_HOGAR)
    cpv = _preparar_cpv(cpv, predictors)

    X = fb.transform(cpv)
    ln_hat = model.predict(X)
    cpv["ingpc_pred_naive"] = np.exp(ln_hat)
    cpv["ingpc_pred_smearing"] = smearing * cpv["ingpc_pred_naive"]

    # Ingreso reportado: corrección de Duan (media insesgada). La clasificación de
    # pobreza usa el umbral recalibrado en lugar de la línea cruda, lo que sustituye
    # el antiguo recurso ad hoc de clasificar con la retransformación 'naive'.
    cpv["ingpc_pred"] = cpv["ingpc_pred_smearing"]
    cpv["pobre"] = (cpv["ingpc_pred"] < umbral_recal).astype(float)

    MAPA_POBREZA_DIR.mkdir(parents=True, exist_ok=True)

    tablas = {}
    for nivel in NIVELES:
        df = _agrega_nivel(cpv, nivel.code_cpv)
        df.to_parquet(MAPA_POBREZA_DIR / f"pobreza_{nivel.name}.parquet", index=False)
        df.to_csv(MAPA_POBREZA_DIR / f"pobreza_{nivel.name}.csv", index=False)
        tablas[nivel.name] = df
        print(
            f"[{nivel.name:10s}] unidades={len(df):6d}  "
            f"suprimidas={int(df['suprimido'].sum()):5d}  "
            f"tasa_media={df['tasa_pobreza'].mean():.3f}"
        )

    # Resumen nacional (varias variantes para transparencia).
    w = cpv[WEIGHT_PERSONAS].clip(lower=0).fillna(0)
    def _nac(col, umbral=LINEA_POBREZA_2022):
        poor = (cpv[col] < umbral).astype(float)
        return float(np.average(poor, weights=w)) if w.sum() > 0 else float("nan")

    resumen = {
        "fecha": str(datetime.now()),
        "modelo": art.get("modelo"),
        "linea_pobreza_2022_usd": LINEA_POBREZA_2022,
        "factor_recalibracion_umbral": factor_recal,
        "umbral_recalibrado_2022_usd": umbral_recal,
        "clasificacion_pobreza": "smearing (Duan) con umbral recalibrado",
        "retransformacion_mapa": RETRANSFORM_MAPA,
        "umbral_hogares_supresion": UMBRAL_HOGARES_SUPRESION,
        "n_hogares_cpv": int(len(cpv)),
        "n_personas_cpv": float(w.sum()),
        "pobreza_nacional_personas_naive_pct": 100 * _nac("ingpc_pred_naive"),
        "pobreza_nacional_personas_smearing_pct": 100 * _nac("ingpc_pred_smearing"),
        "pobreza_nacional_personas_recalibrada_pct": 100 * _nac(
            "ingpc_pred_smearing", umbral_recal
        ),
        "n_sectores": int(cpv["id_sector"].nunique()),
        "n_parroquias": int(cpv["cod_parroquia"].nunique()),
        "n_cantones": int(cpv["cod_canton"].nunique()),
        "n_provincias": int(cpv["cod_provincia"].nunique()),
    }
    (MAPA_POBREZA_DIR / "resumen_nacional.json").write_text(
        json.dumps(resumen, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    print("Resumen nacional:", json.dumps(resumen, indent=2, ensure_ascii=False))
    return resumen


if __name__ == "__main__":
    score_cpv()
