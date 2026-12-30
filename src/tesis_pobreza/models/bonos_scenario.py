"""Escenario contrafactual: eliminación de bonos no contributivos."""
from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from tesis_pobreza.data.bonos_enemdu import build_bonos_hogar
from tesis_pobreza.models.config_m1 import COHORT, INGPC
from tesis_pobreza.models.projection_m1 import (
    ANIO_PROYECCION,
    MODELO,
    assign_household_income,
    calibrate_lines_by_year,
    cohort_observed_ingpc,
    load_hogares,
)
from tesis_pobreza.paths import POLICY_M1_BONOS, POLICY_M1_PROJECTION, RUTA_BONOS_HOGAR, TABLES_DIR
from tesis_pobreza.utils.bonos import apply_bono_subtraction, poverty_gap, rates_with_line
from tesis_pobreza.utils.poverty import calibrate_poverty_line, extrapolate_poverty_line


def load_hogares_bonos(anio: int) -> pd.DataFrame:
    cols = ["id_hogar", COHORT, "cod_provincia", INGPC, "pobreza_linea", "fexp", "anio"]
    hog = load_hogares(anio)
    bon = pd.read_parquet(RUTA_BONOS_HOGAR)
    bon = bon[bon["anio"] == anio][
        [
            "id_hogar", "recibe_bono_nc", "bono_nc_hogar_mes", "bono_nc_pc",
            "bono_bdh_pc", "bono_jgl_pc", "hogar_num_miembros",
        ]
    ]
    out = hog.merge(bon, on="id_hogar", how="left")
    out["bono_nc_pc"] = out["bono_nc_pc"].fillna(0)
    out["recibe_bono_nc"] = out["recibe_bono_nc"].fillna(0).astype(int)
    return out


def run_validation_2025(df: pd.DataFrame, line: float) -> tuple[pd.DataFrame, pd.DataFrame]:
    obs = apply_bono_subtraction(df, ingpc_col=INGPC)

    nat_con = rates_with_line(obs, INGPC, line)
    nat_sin = rates_with_line(obs, "ingpc_sin_bono", line)
    nat = nat_con.rename(columns={"tasa_pobreza": "tasa_con_bonos"}).merge(
        nat_sin.rename(columns={"tasa_pobreza": "tasa_sin_bonos"}),
        on="grupo",
    )
    nat["delta_pp"] = (nat["tasa_sin_bonos"] - nat["tasa_con_bonos"]) * 100
    nat["linea_pobreza_usd"] = line

    prov_con = rates_with_line(obs, INGPC, line, group_col="cod_provincia")
    prov_sin = rates_with_line(obs, "ingpc_sin_bono", line, group_col="cod_provincia")
    prov = prov_con.rename(columns={"tasa_pobreza": "tasa_con_bonos"}).merge(
        prov_sin.rename(columns={"tasa_pobreza": "tasa_sin_bonos"}),
        on="cod_provincia",
    )
    prov["delta_pp"] = (prov["tasa_sin_bonos"] - prov["tasa_con_bonos"]) * 100
    prov["linea_pobreza_usd"] = line

    gap_con = poverty_gap(obs[INGPC].values, line, obs["fexp"].values)
    gap_sin = poverty_gap(obs["ingpc_sin_bono"].values, line, obs["fexp"].values)
    nat["brecha_con_bonos"] = gap_con["brecha_media_ponderada"]
    nat["brecha_sin_bonos"] = gap_sin["brecha_media_ponderada"]
    nat["delta_brecha"] = gap_sin["brecha_media_ponderada"] - gap_con["brecha_media_ponderada"]

    return nat, prov


def run_contrafactual_2026(
    hog_2025: pd.DataFrame,
    line_2026: float,
    *,
    pred_2026_path: Path,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    pred = pd.read_csv(pred_2026_path)
    cohort_ref = cohort_observed_ingpc(hog_2025)
    hog = assign_household_income(
        hog_2025, pred, ANIO_PROYECCION, cohort_obs_ingpc=cohort_ref
    )
    hog = apply_bono_subtraction(hog, ingpc_col=f"{INGPC}_pred", out_col="ingpc_cf_2026")

    nat_con = rates_with_line(hog, f"{INGPC}_pred", line_2026)
    nat_sin = rates_with_line(hog, "ingpc_cf_2026", line_2026)
    nat = nat_con.rename(columns={"tasa_pobreza": "tasa_con_bonos_2026"}).merge(
        nat_sin.rename(columns={"tasa_pobreza": "tasa_sin_bonos_2026"}),
        on="grupo",
    )
    nat["delta_pp"] = (nat["tasa_sin_bonos_2026"] - nat["tasa_con_bonos_2026"]) * 100
    nat["linea_pobreza_usd"] = line_2026

    prov_con = rates_with_line(hog, f"{INGPC}_pred", line_2026, group_col="cod_provincia")
    prov_sin = rates_with_line(hog, "ingpc_cf_2026", line_2026, group_col="cod_provincia")
    prov = prov_con.rename(columns={"tasa_pobreza": "tasa_con_bonos_2026"}).merge(
        prov_sin.rename(columns={"tasa_pobreza": "tasa_sin_bonos_2026"}),
        on="cod_provincia",
    )
    prov["delta_pp"] = (prov["tasa_sin_bonos_2026"] - prov["tasa_con_bonos_2026"]) * 100
    prov["linea_pobreza_usd"] = line_2026

    gap_con = poverty_gap(hog[f"{INGPC}_pred"].values, line_2026, hog["fexp"].values)
    gap_sin = poverty_gap(hog["ingpc_cf_2026"].values, line_2026, hog["fexp"].values)
    nat["brecha_con_bonos"] = gap_con["brecha_media_ponderada"]
    nat["brecha_sin_bonos"] = gap_sin["brecha_media_ponderada"]
    nat["delta_brecha"] = gap_sin["brecha_media_ponderada"] - gap_con["brecha_media_ponderada"]

    hog["nuevo_pobre"] = (
        (hog[f"{INGPC}_pred"] >= line_2026) & (hog["ingpc_cf_2026"] < line_2026)
    ).astype(int)
    return nat, prov, hog


def dependencia_por_cohorte(df: pd.DataFrame) -> pd.DataFrame:
    tmp = df.copy()
    tmp["dependencia_bono"] = tmp["bono_nc_pc"] / tmp[INGPC].clip(lower=1e-6)
    rows = []
    for cohort, g in tmp.groupby(COHORT):
        w = g["fexp"].values
        rows.append({
            COHORT: cohort,
            "tasa_beneficiarios": float(np.average(g["recibe_bono_nc"].values, weights=w)),
            "bono_pc_prom": float(np.average(g["bono_nc_pc"].values, weights=w)),
            "dependencia_media": float(np.average(g["dependencia_bono"].values, weights=w)),
            "n_hogares": len(g),
        })
    return pd.DataFrame(rows).sort_values("dependencia_media", ascending=False)


def run_bonos_scenario(*, out_dir: Path | None = None) -> dict[str, Any]:
    """Ejecuta validación 2025 y contrafactual 2026 sin bonos."""
    if not RUTA_BONOS_HOGAR.exists():
        build_bonos_hogar()

    pred_path = POLICY_M1_PROJECTION / "predicciones_cohorte_2026.csv"
    if not pred_path.exists():
        raise FileNotFoundError(
            f"Ejecute primero scripts/09_proyeccion_2026.py -> {pred_path}"
        )

    out_dir = out_dir or POLICY_M1_BONOS
    out_dir.mkdir(parents=True, exist_ok=True)

    hog25 = load_hogares_bonos(2025)
    line_2025 = calibrate_poverty_line(
        hog25[INGPC].values, hog25["pobreza_linea"].values, hog25["fexp"].values
    )
    lines_hist = calibrate_lines_by_year()
    line_2026 = extrapolate_poverty_line(lines_hist, ANIO_PROYECCION)

    val_nat, val_prov = run_validation_2025(hog25, line_2025)
    val_nat.to_csv(out_dir / "pobreza_validacion_2025_nacional.csv", index=False)
    val_prov.to_csv(out_dir / "pobreza_validacion_2025_provincial.csv", index=False)

    cf_nat, cf_prov, hog_cf = run_contrafactual_2026(hog25, line_2026, pred_2026_path=pred_path)
    cf_nat.to_csv(out_dir / "pobreza_contrafactual_2026_nacional.csv", index=False)
    cf_prov.to_csv(out_dir / "pobreza_contrafactual_2026_provincial.csv", index=False)
    hog_cf.to_csv(out_dir / "hogares_contrafactual_2026.csv", index=False)

    dep = dependencia_por_cohorte(hog25)
    dep.to_csv(out_dir / "dependencia_bonos_por_cohorte.csv", index=False)

    t_con_25 = val_nat["tasa_con_bonos"].iloc[0] * 100
    t_sin_25 = val_nat["tasa_sin_bonos"].iloc[0] * 100
    t_con_26 = cf_nat["tasa_con_bonos_2026"].iloc[0] * 100
    t_sin_26 = cf_nat["tasa_sin_bonos_2026"].iloc[0] * 100

    summary = {
        "modelo_ingreso_2026": MODELO,
        "linea_2025": line_2025,
        "linea_2026": line_2026,
        "pobreza_2025_con_bonos_pct": t_con_25,
        "pobreza_2025_sin_bonos_pct": t_sin_25,
        "impacto_bonos_2025_pp": t_sin_25 - t_con_25,
        "pobreza_2026_con_bonos_pct": t_con_26,
        "pobreza_2026_sin_bonos_pct": t_sin_26,
        "impacto_bonos_2026_pp": t_sin_26 - t_con_26,
        "brecha_2025_con_bonos": val_nat["brecha_con_bonos"].iloc[0],
        "brecha_2025_sin_bonos": val_nat["brecha_sin_bonos"].iloc[0],
        "brecha_2026_con_bonos": cf_nat["brecha_con_bonos"].iloc[0],
        "brecha_2026_sin_bonos": cf_nat["brecha_sin_bonos"].iloc[0],
        "pct_hogares_reciben_bono": float(hog25["recibe_bono_nc"].mean() * 100),
        "bono_pc_mediana_beneficiarios": float(
            hog25.loc[hog25["recibe_bono_nc"] == 1, "bono_nc_pc"].median()
        ),
        "fecha": datetime.now().isoformat(),
    }
    (out_dir / "resumen_sensibilidad.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8"
    )

    TABLES_DIR.mkdir(parents=True, exist_ok=True)
    with pd.ExcelWriter(TABLES_DIR / "m1_sensibilidad_bonos.xlsx", engine="openpyxl") as xl:
        val_nat.to_excel(xl, sheet_name="validacion_2025", index=False)
        cf_nat.to_excel(xl, sheet_name="contrafactual_2026", index=False)
        dep.head(30).to_excel(xl, sheet_name="dependencia_top30", index=False)

    print(
        f"Bonos 2025: {t_con_25:.1f}% -> {t_sin_25:.1f}% (+{t_sin_25 - t_con_25:.1f} pp); "
        f"2026: {t_con_26:.1f}% -> {t_sin_26:.1f}% (+{t_sin_26 - t_con_26:.1f} pp)"
    )
    return summary
