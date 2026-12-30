"""
Script 12 — Diagnóstico socioeconómico anual (OE1, 2021-2025) y resumen
territorial de sectores censales CPV 2022 (OE6).

Replica de forma 100 % trazable:
  1) Tabla 3 (OE1): evolución ponderada 2021-2025 de ingresos, pobreza,
     escolaridad, NBI, IPM, formalidad y cobertura de bonos no contributivos
     (BDH + JGL) a partir de 03_base_entrenamiento.parquet y
     14_bonos_enemdu_hogar.parquet.
  2) Tabla 10 (OE6): cobertura censal (53,466 sectores, 45,918 publicables
     con >=50 hogares), cuantiles de tasa de pobreza sectorial y resumen
     provincial/cantonal a partir de los resultados del scoring CPV 2022.

Salidas:
  - reports/tables/diagnostico_oe1_2021_2025.xlsx
  - reports/tables/resumen_sectores_cpv2022.xlsx
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from tesis_pobreza.paths import (
    MAPA_POBREZA_DIR,
    RUTA_BASE_ENTRENAMIENTO,
    RUTA_BONOS_HOGAR,
    TABLES_DIR,
)


def weighted_mean(values: np.ndarray, weights: np.ndarray) -> float:
    mask = np.isfinite(values) & np.isfinite(weights) & (weights > 0)
    if not np.any(mask):
        return float("nan")
    return float(np.average(values[mask], weights=weights[mask]))


def weighted_quantile(values: np.ndarray, weights: np.ndarray, q: float) -> float:
    mask = np.isfinite(values) & np.isfinite(weights) & (weights > 0)
    v = np.asarray(values[mask], dtype=float)
    w = np.asarray(weights[mask], dtype=float)
    if len(v) == 0:
        return float("nan")
    order = np.argsort(v)
    v = v[order]
    w = w[order]
    cdf = np.cumsum(w) / np.sum(w)
    return float(np.interp(q, cdf, v))


def build_oe1_diagnostic() -> pd.DataFrame:
    """Calcula la evolución anual ponderada 2021-2025 (OE1)."""
    if not RUTA_BASE_ENTRENAMIENTO.exists():
        raise FileNotFoundError(
            f"No existe {RUTA_BASE_ENTRENAMIENTO}. Defina TESIS_PROCESSED_DIR "
            "o ejecute el pipeline de procesamiento (procesamiento/)."
        )

    cols = [
        "id_hogar", "anio", "fexp", "ingpc", "pobreza_linea", "pobreza_extrema",
        "hogar_escolaridad_prom", "nbi_pobre", "ipm_pobre",
        "prop_formalidad_hogar", "area_urbano",
    ]
    df = pd.read_parquet(RUTA_BASE_ENTRENAMIENTO, columns=cols)

    has_bonos = RUTA_BONOS_HOGAR.exists()
    if has_bonos:
        bonos = pd.read_parquet(
            RUTA_BONOS_HOGAR,
            columns=["id_hogar", "anio", "recibe_bono_nc", "bono_nc_pc", "bono_nc_hogar_mes"],
        ).drop_duplicates(subset=["id_hogar", "anio"])
        df = df.merge(bonos, on=["id_hogar", "anio"], how="left")

    def _summarize(sub: pd.DataFrame, label: str | int) -> dict:
        w = sub["fexp"].to_numpy(dtype=float)
        row = {
            "anio": str(label),
            "n_hogares_muestra": int(len(sub)),
            "hogares_expandidos": float(np.sum(w)),
            "ingpc_media_usd": weighted_mean(sub["ingpc"].to_numpy(dtype=float), w),
            "ingpc_mediana_usd": weighted_quantile(sub["ingpc"].to_numpy(dtype=float), w, 0.5),
            "pobreza_pct": 100.0 * weighted_mean(sub["pobreza_linea"].to_numpy(dtype=float), w),
            "pobreza_extrema_pct": 100.0 * weighted_mean(sub["pobreza_extrema"].to_numpy(dtype=float), w),
            "escolaridad_prom_anios": weighted_mean(
                sub["hogar_escolaridad_prom"].to_numpy(dtype=float), w
            ),
            "nbi_pobre_pct": 100.0 * weighted_mean(sub["nbi_pobre"].to_numpy(dtype=float), w),
            "ipm_pobre_pct": 100.0 * weighted_mean(sub["ipm_pobre"].to_numpy(dtype=float), w),
            "formalidad_pct": 100.0 * weighted_mean(
                sub["prop_formalidad_hogar"].to_numpy(dtype=float), w
            ),
            "area_urbana_pct": 100.0 * weighted_mean(sub["area_urbano"].to_numpy(dtype=float), w),
        }
        if has_bonos:
            rec = sub["recibe_bono_nc"].fillna(0).to_numpy(dtype=float)
            row["cobertura_bono_nc_pct"] = 100.0 * weighted_mean(rec, w)
            benef = sub[sub["recibe_bono_nc"] == 1]
            if not benef.empty:
                row["bono_nc_hogar_prom_benef_usd"] = weighted_mean(
                    benef["bono_nc_hogar_mes"].to_numpy(dtype=float),
                    benef["fexp"].to_numpy(dtype=float),
                )
            else:
                row["bono_nc_hogar_prom_benef_usd"] = float("nan")
        return row

    rows = [_summarize(sub, anio) for anio, sub in df.groupby("anio", sort=True)]
    rows.append(_summarize(df, "Total_2021_2025"))
    res_df = pd.DataFrame(rows)

    TABLES_DIR.mkdir(parents=True, exist_ok=True)
    out_xlsx = TABLES_DIR / "diagnostico_oe1_2021_2025.xlsx"
    with pd.ExcelWriter(out_xlsx, engine="openpyxl") as writer:
        res_df.to_excel(writer, sheet_name="Evolucion_2021_2025", index=False)

    print(f"[OE1] Guardado: {out_xlsx}")
    print(res_df[["anio", "n_hogares_muestra", "ingpc_media_usd", "ingpc_mediana_usd", "pobreza_pct", "nbi_pobre_pct", "formalidad_pct"]].to_string(index=False))
    return res_df


def build_oe6_sectors_summary() -> pd.DataFrame | None:
    """Resume distribución de pobreza en sectores censales CPV 2022 (OE6)."""
    env_sec = os.environ.get("TESIS_SECTOR_PARQUET", "").strip()
    sector_path = Path(env_sec) if env_sec else (MAPA_POBREZA_DIR / "pobreza_sector.parquet")
    if not sector_path.exists():
        print(
            f"[OE6] Aviso: no se encontró {sector_path}. Ejecute "
            "`python scripts/17_mapa_pobreza.py --skip-geo --skip-tiles` "
            "o defina TESIS_SECTOR_PARQUET."
        )
        return None

    sec = pd.read_parquet(sector_path)
    pub = sec[~sec["suprimido"]].copy()
    tasa_pct = pub["tasa_pobreza"].to_numpy(dtype=float) * 100.0

    resumen_nac_path = MAPA_POBREZA_DIR / "resumen_nacional.json"
    resumen_nac = (
        json.loads(resumen_nac_path.read_text(encoding="utf-8"))
        if resumen_nac_path.exists()
        else {}
    )

    summary_rows = [
        {"indicador": "Total hogares CPV 2022 puntuados", "valor": float(sec["n_hogares"].sum())},
        {"indicador": "Total personas CPV 2022 puntuadas", "valor": float(sec["n_personas"].sum())},
        {
            "indicador": "Tasa nacional de pobreza (personas, umbral recalibrado, %)",
            "valor": float(resumen_nac.get("pobreza_nacional_personas_recalibrada_pct", np.nan)),
        },
        {"indicador": "Sectores censales totales", "valor": float(len(sec))},
        {"indicador": "Sectores publicables (>= 50 hogares)", "valor": float(len(pub))},
        {"indicador": "Sectores suprimidos (< 50 hogares)", "valor": float(int(sec["suprimido"].sum()))},
        {"indicador": "Porcentaje de sectores publicables (%)", "valor": 100.0 * len(pub) / len(sec)},
        {"indicador": "Tasa sectorial publicable — Media simple (%)", "valor": float(np.mean(tasa_pct))},
        {"indicador": "Tasa sectorial publicable — Desv. estándar (pp)", "valor": float(np.std(tasa_pct, ddof=1))},
        {"indicador": "Tasa sectorial publicable — Percentil 10 (%)", "valor": float(np.percentile(tasa_pct, 10))},
        {"indicador": "Tasa sectorial publicable — Percentil 25 (%)", "valor": float(np.percentile(tasa_pct, 25))},
        {"indicador": "Tasa sectorial publicable — Mediana P50 (%)", "valor": float(np.percentile(tasa_pct, 50))},
        {"indicador": "Tasa sectorial publicable — Percentil 75 (%)", "valor": float(np.percentile(tasa_pct, 75))},
        {"indicador": "Tasa sectorial publicable — Percentil 90 (%)", "valor": float(np.percentile(tasa_pct, 90))},
        {"indicador": "Sectores publicables con pobreza < 10 %", "valor": float(np.sum(tasa_pct < 10.0))},
        {"indicador": "Sectores publicables con pobreza 10 % – < 25 %", "valor": float(np.sum((tasa_pct >= 10.0) & (tasa_pct < 25.0)))},
        {"indicador": "Sectores publicables con pobreza 25 % – < 50 %", "valor": float(np.sum((tasa_pct >= 25.0) & (tasa_pct < 50.0)))},
        {"indicador": "Sectores publicables con pobreza >= 50 %", "valor": float(np.sum(tasa_pct >= 50.0))},
    ]
    df_summary = pd.DataFrame(summary_rows)

    TABLES_DIR.mkdir(parents=True, exist_ok=True)
    out_xlsx = TABLES_DIR / "resumen_sectores_cpv2022.xlsx"
    with pd.ExcelWriter(out_xlsx, engine="openpyxl") as writer:
        df_summary.to_excel(writer, sheet_name="Resumen_sectores_CPV2022", index=False)
        for fname, sheet in (
            ("pobreza_provincia.csv", "Provincias_24"),
            ("pobreza_canton.csv", "Cantones_221"),
            ("pobreza_parroquia.csv", "Parroquias_1042"),
        ):
            p = MAPA_POBREZA_DIR / fname
            if p.exists():
                pd.read_csv(p).to_excel(writer, sheet_name=sheet, index=False)

    print(f"\n[OE6] Guardado: {out_xlsx}")
    print(df_summary.to_string(index=False))
    return df_summary


if __name__ == "__main__":
    build_oe1_diagnostic()
    build_oe6_sectors_summary()
