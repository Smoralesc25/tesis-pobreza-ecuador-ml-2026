"""
05_generar_base_cpv.py — Base hogar CPV 2022 homologada a ENEMDU (M2).
Replica 05_generar_base_cpv.R + f_cpv_harmonizar + f_enemdu_* en Python.
"""
from __future__ import annotations

import gc
import json
import os
import re
import shutil
import sys
import time
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd
import pyreadstat

ROOT = Path(__file__).resolve().parents[1]
CPV_DIRS = [
    ROOT / "01_datos/cpv2022/2.3 BDD_CPV_2022_MANLOC_SPSS",
    ROOT / "01_datos/cpv2022",
    ROOT / "01_datos/cpv",
]
OUT = ROOT / "02_procesamiento/outputs/04_base_cpv_hogar.parquet"
TEMP_DIR = ROOT / "02_procesamiento/outputs/_cpv_temp"
CHUNKS_DIR = TEMP_DIR / "chunks_parroquia"
PROGRESS_FILE = TEMP_DIR / "progress_cpv.json"
PERIODO = "2022"
CHUNK_WRITE_RETRIES = 15
CHUNK_WRITE_RETRY_BASE_SEC = 1.5

HOG_USECOLS = [
    "ID_HOG", "ID_VIV", "PARROQ", "I01", "I02", "I04", "I05",
    "INH", "H01", "H02", "H04", "H05", "H09",
]
VIV_USECOLS = [
    "ID_VIV", "PARROQ", "D01", "V01", "V03", "V04", "V05", "V06", "V07", "V08",
    "V09", "V10", "V11", "V12", "V13", "V14", "V15", "V16", "AUR",
]


def find_cpv_dir() -> Path:
    for d in CPV_DIRS:
        if d.is_dir():
            return d
    raise FileNotFoundError("No se encontro carpeta CPV")


def find_sav(folder: Path, patterns: list[str]) -> Path:
    files = list(folder.rglob("*.sav"))
    for pat in patterns:
        for f in files:
            if re.search(pat, f.name, re.I):
                return f
    raise FileNotFoundError(f"No SAV para {patterns} en {folder}")


def f_escolaridad(p10a: pd.Series, p10b: pd.Series) -> pd.Series:
    a, b = p10a.fillna(0).astype(int), p10b.fillna(0).astype(int)
    out = np.zeros(len(a))
    out = np.where(a == 1, 0, out)
    out = np.where((a == 2) & (b == 0), 0, out)
    out = np.where((a == 2) & (b.between(1, 9)), b + 1, out)
    out = np.where(a == 3, 1, out)
    out = np.where(a == 4, 1 + b, out)
    out = np.where(a == 5, b, out)
    out = np.where(a == 6, 7 + b, out)
    out = np.where(a == 7, 10 + b, out)
    out = np.where(a.isin([8, 9]), 13 + b, out)
    out = np.where(a == 10, 18 + b, out)
    return pd.Series(out, index=a.index)


def p17r_to_p10(p17r: pd.Series, p18r: pd.Series) -> tuple[pd.Series, pd.Series]:
    a = p17r.fillna(99).astype(int)
    b = p18r.fillna(0).astype(int)
    p10a = np.select(
        [a <= 3, a == 4, a == 5, a == 6, a == 7, a.isin([8, 9]), a >= 10],
        [a, 2, 5, 6, 7, 8, 10],
        default=1,
    )
    p10b = np.where(a == 4, np.minimum(b, 9), np.where(a >= 5, b, 0))
    return pd.Series(p10a, index=a.index), pd.Series(p10b, index=a.index)


def harmonize_persona(df: pd.DataFrame) -> pd.DataFrame:
    p = df.copy()
    p.columns = [c.upper() for c in p.columns]
    p10a, p10b = p17r_to_p10(p["P17R"], p["P18R"])
    p29 = p["P29"].astype(float)
    p42 = np.select(
        [p29 == 1, p29 == 2, p29 == 3, p29 == 4, p29 == 5, p29 == 6, p29 == 8],
        [2, 1, 4, 10, 5, 6, 7],
        default=np.nan,
    )
    p30 = p["P30"].astype(float)
    p61b1 = np.select(
        [p30 <= 3, p30.isin([4, 5]), p30.isin([6, 7])],
        [p30, 4, 5],
        default=5,
    )
    p22 = p["P22"].astype(float)
    empleo = (p22 <= 6).astype(int)
    condact = np.where(p22 <= 6, 1, np.where(p22.isin([7, 8]), 2, 4))
    p31 = p["P31"].astype(float)
    p06 = np.where(p31 == 1, 5, np.where(p31 == 5, 1, p31))
    p20 = p["P20"].astype(float) if "P20" in p.columns else pd.Series(np.nan, index=p.index)
    p21 = np.where(p20 == 1, 1, np.where(p20 == 2, 12, np.nan))
    p15col = "P11R" if "P11R" in p.columns else "P15"
    return pd.DataFrame({
        "id_hogar": p["ID_HOG"].astype(str),
        "periodo": PERIODO,
        "p02": p["P02"].astype(float),
        "p03": p["P03"].astype(float),
        "p04": p["P01"].astype(float),
        "p06": p06,
        "p10a": p10a,
        "p10b": p10b,
        "p11": np.where(p["P19"].astype(float) == 1, 1, 2),
        "p15": p[p15col].astype(float),
        "p21": p21,
        "p36": p["P26"].astype(float),
        "p42": p42,
        "p45": 40,
        "p47a": 0,
        "p61b1": p61b1,
        "empleo": empleo,
        "condact": condact,
    })


def harmonize_vivienda_hogar(hog: pd.DataFrame, viv: pd.DataFrame) -> pd.DataFrame:
    h = hog.copy()
    v = viv.copy()
    h.columns = [c.upper() for c in h.columns]
    v.columns = [c.upper() for c in v.columns]
    h["ID_VIV"] = h["ID_VIV"].astype(str)
    v["ID_VIV"] = v["ID_VIV"].astype(str)
    h["ID_HOG"] = h["ID_HOG"].astype(str)
    m = h.merge(v, on="ID_VIV", how="left", suffixes=("_H", "_V"))
    aur = m["AUR"].astype(float) if "AUR" in m.columns else (
        m["AUR_V"].astype(float) if "AUR_V" in m.columns else 1
    )
    area = np.where(aur == 2, 2, 1)
    d01 = m["D01"].astype(float)
    vi01 = np.select([d01 <= 3, d01 == 4, d01.isin([5, 7]), d01 == 6], [1, 2, 2, 3], default=4)
    v01 = m["V01"].astype(float)
    vi02 = np.select([v01 == 6, v01 == 7, v01 == 8], [5, 6, 7], default=v01)
    v05 = m["V05"].astype(float)
    vi05a = np.select(
        [v05 == 2, v05 == 3, v05 == 4, v05 == 5, v05 == 6, v05 == 7, v05 == 8],
        [1, 2, 3, 4, 5, 6, 7],
        default=v05,
    )
    v11 = m["V11"].astype(float)
    vi09 = np.select([v11 == 3, v11 == 4, v11.isin([5, 6]), v11 == 7], [2, 3, 4, 5], default=v11)
    vi11 = vi09.copy()
    h05 = m["H05"].astype(float)
    vi08 = np.select([h05 <= 2, h05 == 4, h05 == 3], [1, 2, 3], default=4)
    v14 = m["V14"].astype(float)
    vi13 = np.select([v14 <= 2, v14.isin([3, 6]), v14.isin([4, 5])], [2, 1, 3], default=v14)
    h09 = m["H09"].astype(float)
    vi14 = np.select([h09 <= 2, h09 == 3, h09 == 4, h09 == 5], [1, 2, 3, 4], default=h09)
    v10 = m["V10"].astype(float)
    vi101 = np.select([v10 == 1, v10 == 2], [2, 1], default=0)
    parroq = m["PARROQ"].astype(str) if "PARROQ" in m.columns else m.get("PARROQ_H", "").astype(str)
    i04 = m["I04"].astype(str) if "I04" in m.columns else m.get("I04_H", "").astype(str)
    i05 = m["I05"].astype(str) if "I05" in m.columns else m.get("I05_H", "").astype(str)
    i01 = m["I01"].astype(float) if "I01" in m.columns else m.get("I01_H", np.nan)
    return pd.DataFrame({
        "id_hogar": m["ID_HOG"].astype(str),
        "periodo": PERIODO,
        "id_vivienda": m["ID_VIV"].astype(str),
        "area": area,
        "vi01": vi01, "vi02": vi02,
        "vi03a": m["V03"].astype(float), "vi03b": m["V04"].astype(float),
        "vi04a": m["V07"].astype(float), "vi04b": m["V08"].astype(float),
        "vi05a": vi05a, "vi05b": m["V06"].astype(float),
        "vi06": m["V15"].astype(float), "vi07": m["H01"].astype(float),
        "vi07b": np.where(m["H02"].astype(float) == 1, 1, 0),
        "vi08": vi08, "vi09": vi09, "vi10": v10, "vi10a": m["V09"].astype(float),
        "vi11": vi11, "vi12": np.where(m["V12"].astype(float) == 1, 1, 2),
        "vi13": vi13, "vi14": vi14, "vi101": vi101,
        "vi20": np.where(m["V16"].astype(float) == 1, 1, 2) if "V16" in m.columns else np.nan,
        "cod_provincia": pd.Series(i01).apply(lambda x: f"{int(x):02d}" if pd.notna(x) else ""),
        "cod_parroquia": parroq,
        "id_sector": parroq + i04 + i05,
        "fexp_censo": 1.0,
    })


def deficit_habitacional(viv: pd.DataFrame) -> pd.DataFrame:
    vi03a, vi03b = viv["vi03a"], viv["vi03b"]
    vi05a, vi05b = viv["vi05a"], viv["vi05b"]
    vi04a, vi04b = viv["vi04a"], viv["vi04b"]
    techo = np.select(
        [((vi03a == 1) & vi03b.isin([1, 2])) | ((vi03b == 1) & vi03a.isin([2, 3, 4])),
         ((vi03a == 1) & (vi03b == 3)) | ((vi03b == 2) & vi03a.isin([2, 3, 4])),
         ((vi03b == 3) & vi03a.isin([2, 3, 4])) | vi03a.isin([5, 6])],
        [1, 2, 3], default=0,
    )
    pared = np.select(
        [((vi05a == 1) & vi05b.isin([1, 2])) | ((vi05a == 2) & (vi05b == 1)),
         ((vi05a == 1) & (vi05b == 3)) | ((vi05a == 2) & (vi05b == 2)) | ((vi05a.isin([3, 4, 5])) & vi05b.isin([1, 2])),
         ((vi05b == 3) & vi05a.isin([2, 3, 4, 5])) | vi05a.isin([6, 7])],
        [1, 2, 3], default=0,
    )
    piso = np.select(
        [((vi04a <= 3) & vi04b.isin([1, 2])) | ((vi04b == 1) & vi04a.isin([4, 5])),
         ((vi04a <= 3) & (vi04b == 3)) | ((vi04b == 2) & vi04a.isin([4, 5])) | ((vi04a == 6) & (vi04b == 1)),
         ((vi04b == 3) & vi04a.isin([4, 5, 6])) | ((vi04a == 6) & (vi04b == 2)) | vi04a.isin([7, 8])],
        [1, 2, 3], default=0,
    )
    def_hab = np.select(
        [(techo == 1) & (pared == 1) & (piso == 1),
         (techo == 3) | (pared == 3) | (piso == 3)],
        [1, 3], default=2,
    )
    return pd.DataFrame({
        "id_hogar": viv["id_hogar"], "periodo": viv["periodo"],
        "techo": techo, "pared": pared, "piso": piso, "def_hab": def_hab,
        "deficit_total": np.where(np.isin(def_hab, [2, 3]), 1, 0),
        "deficit_cualitativo": (def_hab == 2).astype(int),
        "deficit_cuantitativo": (def_hab == 3).astype(int),
    })


def asb(viv: pd.DataFrame) -> pd.DataFrame:
    area = viv["area"]
    elec = viv["vi12"] == 1
    cocina = viv["vi08"].isin([1, 3])
    basura = viv["vi13"] == 2
    saneamiento = ((area == 1) & (viv["vi09"] == 1)) | ((area == 2) & viv["vi09"].isin([1, 2]))
    agua = np.where(
        area == 1, (viv["vi10"] == 1) & viv["vi10a"].isin([1, 2]),
        viv["vi10"].isin([1, 2, 3]) & viv["vi10a"].isin([1, 2]),
    )
    n_serv = elec.astype(int) + cocina.astype(int) + basura.astype(int) + saneamiento.astype(int) + pd.Series(agua).astype(int)
    return pd.DataFrame({
        "id_hogar": viv["id_hogar"], "periodo": viv["periodo"],
        "elec": elec, "cocina": cocina, "basura": basura,
        "saneamiento": saneamiento, "agua_adecuada": agua, "n_servicios": n_serv,
    })


def vivienda_original(viv: pd.DataFrame) -> pd.DataFrame:
    cp = viv["cod_provincia"].astype(str).str.zfill(2)
    cod_region = np.select(
        [cp.isin(["01", "02", "03", "04", "05", "06", "07", "11", "17", "18"]),
         cp.isin(["08", "09", "10", "12", "13", "23", "24"]),
         cp.isin(["14", "15", "16", "19", "21", "22"]),
         cp == "20"],
        [1, 2, 3, 4], default=np.nan,
    )
    return pd.DataFrame({
        "id_hogar": viv["id_hogar"], "periodo": viv["periodo"],
        "cod_provincia": cp, "cod_region": cod_region,
        "area_urbano": np.where(viv["area"] == 1, 1, 0),
        "tipo_via": viv["vi01"], "tipo_vivienda": viv["vi02"],
        "num_cuartos": viv["vi06"], "num_dormitorios": viv["vi07"],
        "cocina_exclusiva": np.where(viv["vi07b"] == 1, 1, 0),
        "tenencia_vivienda": np.select([viv["vi14"].isin([1, 2]), viv["vi14"] == 3, viv["vi14"] == 4], [4, 2, 1], default=viv["vi14"]),
        "procedencia_agua": np.select([viv["vi101"] == 1, viv["vi101"] == 2], [2, 1], default=0),
        "servicio_higienico": viv["vi11"],
        "estado_techo": viv["vi03b"], "estado_piso": viv["vi04b"], "estado_pared": viv["vi05b"],
        "id_sector": viv["id_sector"], "cod_parroquia": viv["cod_parroquia"], "fexp_censo": viv["fexp_censo"],
    })


def agregar_personas(pers: pd.DataFrame) -> pd.DataFrame:
    p = pers.copy()
    p["escolaridad"] = f_escolaridad(p["p10a"], p["p10b"])
    p["es_prof"] = (p["p10a"] >= 8).astype(int)
    p["alfab"] = ((p["p10a"] >= 4) & (p["p03"] >= 15)).astype(int)
    p["niv_inst"] = np.select([p["p10a"] <= 4, p["p10a"].between(5, 6), p["p10a"] >= 7], [1, 2, 3], default=np.nan)
    p["es_nini"] = ((p["p03"].between(15, 24)) & (p["empleo"] != 1) & (p["p10a"] <= 4)).astype(int)
    p["pea"] = p["condact"].isin([1, 2, 3]).astype(int)
    p["desocupado"] = p["condact"].isin([2, 3]).astype(int)
    p["subocupado"] = ((p["condact"] == 1) & (p["p45"] < 40) & (p["p47a"] == 1)).astype(int)
    p["informal_inec"] = ((p["condact"] == 1) & (p["p61b1"] == 5)).astype(int)
    p["informal_oit"] = ((p["condact"] == 1) & ((p["p61b1"] == 5) | p["p42"].isin([6, 7, 8, 9, 10]))).astype(int)
    g = p.groupby(["id_hogar", "periodo"], as_index=False).agg(
        hogar_num_miembros=("p03", "count"),
        hogar_num_infantes=("p03", lambda s: (s < 5).sum()),
        hogar_num_ninos=("p03", lambda s: ((s >= 5) & (s < 12)).sum()),
        hogar_num_adolescentes=("p03", lambda s: ((s >= 12) & (s < 19)).sum()),
        hogar_escolaridad_prom=("escolaridad", "mean"),
        hogar_escolaridad_prom_ocupados=("escolaridad", lambda s: s[p["empleo"] == 1].mean() if (p["empleo"] == 1).any() else 0),
        hogar_max_escolaridad=("escolaridad", "max"),
        hogar_tiene_profesional=("es_prof", "max"),
        hogar_total_ocupados=("empleo", lambda s: (s == 1).sum()),
        hogar_num_con_seguridad=("p61b1", lambda s: s.isin([1, 2, 3, 4]).sum()),
        hogar_num_rentistas=("p36", lambda s: (s == 1).sum()),
        hogar_num_jubilados=("p36", lambda s: (s == 2).sum()),
        hogar_num_estudiantes=("p36", lambda s: (s == 3).sum()),
        hogar_tasa_alfabetismo=("alfab", "mean"),
        hogar_tasa_ninis=("es_nini", "sum"),
        hogar_tasa_desempleo=("desocupado", "sum"),
        hogar_tasa_informalidad=("informal_inec", "sum"),
        hogar_ocup_gobierno=("p42", lambda s: ((p["empleo"] == 1) & (s == 1)).sum()),
    )
    g["tasa_dependencia_ratio"] = p.groupby("id_hogar")["p03"].apply(
        lambda s: ((s < 15) | (s > 64)).sum() / len(s)
    ).values
    g["prop_miembros_ocupados"] = g["hogar_total_ocupados"] / g["hogar_num_miembros"].clip(lower=1)
    g["prop_formalidad_hogar"] = 0.0  # simplificado
    g["hogar_nivel_predominante"] = 1
    g["hogar_tasa_desempleo"] = g["hogar_tasa_desempleo"] / g["hogar_num_miembros"].clip(lower=1)
    g["hogar_tasa_ninis"] = g["hogar_tasa_ninis"] / g["hogar_num_miembros"].clip(lower=1)
    return g


def jefe_hogar(pers: pd.DataFrame) -> pd.DataFrame:
    j = pers[pers["p04"] == 1].copy()
    j["escolaridad"] = f_escolaridad(j["p10a"], j["p10b"])
    return j.groupby("id_hogar", as_index=False).first().assign(
        jefe_edad=lambda d: d["p03"],
        jefe_sexo=lambda d: np.where(d["p02"] == 1, 1, 0),
        jefe_etnia=lambda d: d["p15"],
        jefe_escolaridad=lambda d: d["escolaridad"],
        jefe_condact=lambda d: d["condact"],
        jefe_experiencia_pot=lambda d: np.maximum(0, d["p03"] - d["escolaridad"] - 6),
        jefe_estado_civil=lambda d: d["p06"],
        jefe_categoria_ocup=lambda d: np.select(
            [d["empleo"] != 1, d["p42"] == 1, d["p42"].isin([2, 3]), d["p42"] == 4, d["p42"] == 5, d["p42"] == 6, d["p42"].isin([7, 8, 9]), d["p42"] == 10],
            [8, 1, 2, 5, 3, 4, 6, 7], default=8,
        ),
    )[["id_hogar", "jefe_edad", "jefe_sexo", "jefe_etnia", "jefe_escolaridad",
       "jefe_condact", "jefe_experiencia_pot", "jefe_estado_civil", "jefe_categoria_ocup"]]


def ipm_nbi(pers: pd.DataFrame, viv: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    p = pers.copy()
    p["no_asiste"] = ((p["p03"].between(5, 14)) & (pd.isna(p["p21"]) | (p["p21"] == 12))).astype(int)
    p["rezago"] = ((p["p03"].between(12, 18)) & (p["p10a"] <= 4)).astype(int)
    p["analfabeto"] = ((p["p03"] >= 15) & (p["p11"] == 2)).astype(int)
    p["priv_educ"] = ((p["no_asiste"] == 1) | (p["rezago"] == 1) | (p["analfabeto"] == 1)).astype(int)
    p["desempleado"] = p["condact"].isin([2, 3]).astype(int)
    p["sin_seg"] = ((p["p61b1"] == 5) | p["p61b1"].isna()).astype(int)
    p["priv_trabajo"] = ((p["desempleado"] == 1) | (p["sin_seg"] == 1)).astype(int)
    p["es_dep"] = ((p["p03"] < 15) | (p["p03"] > 64)).astype(int)
    p["es_ocup"] = (p["empleo"] == 1).astype(int)
    p["no_asiste_6_11"] = ((p["p03"].between(6, 11)) & (pd.isna(p["p21"]) | (p["p21"] == 12))).astype(int)

    hog_ipm = p.groupby("id_hogar", as_index=False).agg(
        hogar_no_asiste_escuela=("no_asiste", "max"),
        hogar_rezago_escolar=("rezago", "max"),
        hogar_analfabeto=("analfabeto", "max"),
        hogar_priv_educacion=("priv_educ", "max"),
        hogar_priv_trabajo=("priv_trabajo", "max"),
        hogar_sin_seg_salud=("sin_seg", "max"),
        hogar_priv_salud=("sin_seg", "max"),
        total_miembros=("p03", "count"),
        total_ocupados=("es_ocup", "sum"),
        total_dependientes=("es_dep", "sum"),
        hogar_ninos_no_escuela=("no_asiste_6_11", "max"),
        jefe_escolaridad_baja=("p10a", lambda s: int((s <= 2).any()) if len(s) else 0),
    )
    hog_nbi = hog_ipm.copy()
    hog_nbi["razon_dependencia"] = np.where(
        hog_nbi["total_ocupados"] > 0,
        hog_nbi["total_dependientes"] / hog_nbi["total_ocupados"],
        np.inf,
    )
    hog_nbi["nbi_priv_dependencia"] = (
        (hog_nbi["razon_dependencia"] > 3) & (hog_nbi["jefe_escolaridad_baja"] == 1)
    ).astype(int)
    hog_nbi["nbi_priv_asistencia"] = hog_nbi["hogar_ninos_no_escuela"]

    v = viv.copy()
    v["nbi_priv_servicios"] = (
        (v["vi10"] != 1) | (v["vi09"] >= 3) | (v["vi12"] != 1)
    ).astype(int)
    v["ipm_saneamiento_inadecuado"] = (v["vi09"] >= 4).astype(int)
    v["ipm_basura_inadecuada"] = (v["vi13"] != 2).astype(int)
    v["ipm_sin_internet"] = np.where(v["vi20"] == 2, 1, 0)

    hog_ipm = hog_ipm.merge(
        v[["id_hogar", "ipm_saneamiento_inadecuado", "ipm_basura_inadecuada", "ipm_sin_internet"]],
        on="id_hogar", how="left",
    )
    hog_nbi = hog_nbi.merge(v[["id_hogar", "nbi_priv_servicios"]], on="id_hogar", how="left")
    hog_nbi["periodo"] = PERIODO
    hog_ipm["periodo"] = PERIODO
    return hog_ipm, hog_nbi


def madre_soltera(pers: pd.DataFrame) -> pd.DataFrame:
    g = pers.groupby("id_hogar", as_index=False).agg(
        jefe_mujer=("p04", lambda s: ((pers.loc[s.index, "p04"] == 1) & (pers.loc[s.index, "p02"] == 2)).any()),
        tiene_conyugue=("p04", lambda s: (s == 2).any()),
        total_hijos_hogar=("p04", lambda s: s.isin([3, 4]).sum()),
    )
    g["madre_soltera"] = (g["jefe_mujer"] & ~g["tiene_conyugue"] & (g["total_hijos_hogar"] > 0)).astype(int)
    g["madre_soltera_hijos"] = np.where(g["madre_soltera"] == 1, g["total_hijos_hogar"], 0)
    g["periodo"] = PERIODO
    return g[["id_hogar", "periodo", "madre_soltera", "madre_soltera_hijos", "total_hijos_hogar"]]


def stream_persona_parquet(f_per: Path, ids: set[str], temp_dir: Path) -> Path:
    """Harmoniza poblacion por chunks y escribe parquet temporal."""
    import pyarrow as pa
    import pyarrow.parquet as pq

    out_path = temp_dir / "pers_stream.parquet"
    if out_path.exists() and out_path.stat().st_size > 1_000_000:
        print("Reutilizando persona harmonizada:", out_path, flush=True)
        return out_path

    temp_dir.mkdir(parents=True, exist_ok=True)
    for old in temp_dir.glob("pers_*.parquet"):
        old.unlink()

    pcols = ["ID_HOG", "P01", "P02", "P03", "P17R", "P18R", "P19", "P15", "P20", "P26", "P29", "P30", "P22", "P31"]
    writer = None
    offset = 0
    chunk_size = 400_000
    total = 0
    while True:
        part, _ = pyreadstat.read_sav(
            str(f_per), usecols=pcols, row_offset=offset, row_limit=chunk_size
        )
        if part.empty:
            break
        part.columns = [c.upper() for c in part.columns]
        part = part[part["ID_HOG"].astype(str).isin(ids)]
        if len(part):
            h = harmonize_persona(part)
            h["escolaridad"] = f_escolaridad(h["p10a"], h["p10b"])
            table = pa.Table.from_pandas(h, preserve_index=False)
            if writer is None:
                writer = pq.ParquetWriter(temp_dir / "pers_stream.parquet", table.schema)
            writer.write_table(table)
            total += len(h)
        offset += chunk_size
        print(f"  poblacion {offset:,} leidas | guardadas {total:,}", flush=True)
    if writer:
        writer.close()
    print("Personas en hogares particulares:", total, flush=True)
    return temp_dir / "pers_stream.parquet"


def aggregate_persona_duckdb(pers_path: Path, temp_dir: Path) -> None:
    """Agrega personas a hogar con DuckDB y guarda parquet (sin cargar todo a RAM)."""
    import duckdb

    hog_agg = temp_dir / "hog_agg.parquet"
    if hog_agg.exists() and hog_agg.stat().st_size > 1_000_000:
        print("Reutilizando agregados persona:", hog_agg, flush=True)
        return

    con = duckdb.connect()
    p = str(pers_path).replace("\\", "/")

    con.sql(f"""
        COPY (
            WITH hog AS (
                SELECT
                    id_hogar,
                    COUNT(*)::INT AS hogar_num_miembros,
                    SUM(CASE WHEN p03 < 5 THEN 1 ELSE 0 END)::INT AS hogar_num_infantes,
                    SUM(CASE WHEN p03 >= 5 AND p03 < 12 THEN 1 ELSE 0 END)::INT AS hogar_num_ninos,
                    SUM(CASE WHEN p03 >= 12 AND p03 < 19 THEN 1 ELSE 0 END)::INT AS hogar_num_adolescentes,
                    AVG(escolaridad) AS hogar_escolaridad_prom,
                    MAX(escolaridad) AS hogar_max_escolaridad,
                    MAX(CASE WHEN p10a >= 8 THEN 1 ELSE 0 END)::INT AS hogar_tiene_profesional,
                    SUM(CASE WHEN empleo = 1 THEN 1 ELSE 0 END)::INT AS hogar_total_ocupados,
                    SUM(CASE WHEN p61b1 IN (1,2,3,4) THEN 1 ELSE 0 END)::INT AS hogar_num_con_seguridad,
                    SUM(CASE WHEN p36 = 3 THEN 1 ELSE 0 END)::INT AS hogar_num_estudiantes,
                    AVG(CASE WHEN p10a >= 4 AND p03 >= 15 THEN 1.0 ELSE 0.0 END) AS hogar_tasa_alfabetismo,
                    SUM(CASE WHEN condact IN (2,3) THEN 1 ELSE 0 END)::DOUBLE / GREATEST(COUNT(*),1) AS hogar_tasa_desempleo,
                    SUM(CASE WHEN empleo = 1 AND p42 = 1 THEN 1 ELSE 0 END)::INT AS hogar_ocup_gobierno,
                    SUM(CASE WHEN p04 IN (3,4) THEN 1 ELSE 0 END)::INT AS total_hijos_hogar,
                    AVG(CASE WHEN p03 < 15 OR p03 > 64 THEN 1.0 ELSE 0.0 END) AS tasa_dependencia_ratio,
                    SUM(CASE WHEN p03 < 15 OR p03 > 64 THEN 1 ELSE 0 END)::INT AS total_dependientes,
                    SUM(CASE WHEN empleo = 1 THEN 1 ELSE 0 END)::DOUBLE / GREATEST(COUNT(*),1) AS prop_miembros_ocupados,
                    MAX(CASE WHEN (p03 BETWEEN 5 AND 14) AND (p21 IS NULL OR p21 = 12) THEN 1 ELSE 0 END)::INT AS hogar_no_asiste_escuela,
                    MAX(CASE WHEN p03 BETWEEN 12 AND 18 AND p10a <= 4 THEN 1 ELSE 0 END)::INT AS hogar_rezago_escolar,
                    MAX(CASE WHEN p03 >= 15 AND p11 = 2 THEN 1 ELSE 0 END)::INT AS hogar_analfabeto,
                    MAX(CASE WHEN (p03 BETWEEN 5 AND 14 AND (p21 IS NULL OR p21 = 12))
                          OR (p03 BETWEEN 12 AND 18 AND p10a <= 4)
                          OR (p03 >= 15 AND p11 = 2) THEN 1 ELSE 0 END)::INT AS hogar_priv_educacion,
                    MAX(CASE WHEN condact IN (2,3) OR p61b1 = 5 OR p61b1 IS NULL THEN 1 ELSE 0 END)::INT AS hogar_priv_trabajo,
                    MAX(CASE WHEN p61b1 = 5 OR p61b1 IS NULL THEN 1 ELSE 0 END)::INT AS hogar_sin_seg_salud,
                    MAX(CASE WHEN p61b1 = 5 OR p61b1 IS NULL THEN 1 ELSE 0 END)::INT AS hogar_priv_salud,
                    MAX(CASE WHEN p03 BETWEEN 6 AND 11 AND (p21 IS NULL OR p21 = 12) THEN 1 ELSE 0 END)::INT AS hogar_ninos_no_escuela,
                    MAX(CASE WHEN p04 = 1 AND p10a <= 2 THEN 1 ELSE 0 END)::INT AS jefe_escolaridad_baja
                FROM read_parquet('{p}')
                GROUP BY id_hogar
            ),
            occ AS (
                SELECT id_hogar, AVG(escolaridad) AS hogar_escolaridad_prom_ocupados
                FROM read_parquet('{p}') WHERE empleo = 1 GROUP BY id_hogar
            )
            SELECT
                h.*,
                COALESCE(o.hogar_escolaridad_prom_ocupados, 0) AS hogar_escolaridad_prom_ocupados,
                COALESCE(h.hogar_num_con_seguridad::DOUBLE / NULLIF(h.hogar_total_ocupados, 0), 0) AS prop_formalidad_hogar,
                1 AS hogar_nivel_predominante,
                '{PERIODO}' AS periodo
            FROM hog h
            LEFT JOIN occ o USING (id_hogar)
        ) TO '{str(hog_agg).replace(chr(92), "/")}' (FORMAT PARQUET, COMPRESSION ZSTD)
    """)

    jefe_path = temp_dir / "jefe_agg.parquet"
    con.sql(f"""
        COPY (
            SELECT id_hogar,
                FIRST(p03) AS jefe_edad,
                FIRST(CASE WHEN p02 = 1 THEN 1 ELSE 0 END) AS jefe_sexo,
                FIRST(p15) AS jefe_etnia,
                FIRST(escolaridad) AS jefe_escolaridad,
                FIRST(condact) AS jefe_condact,
                GREATEST(FIRST(p03) - FIRST(escolaridad) - 6, 0) AS jefe_experiencia_pot,
                FIRST(p06) AS jefe_estado_civil,
                FIRST(CASE WHEN empleo != 1 THEN 8 WHEN p42 = 1 THEN 1 WHEN p42 IN (2,3) THEN 2
                    WHEN p42 = 4 THEN 5 WHEN p42 = 5 THEN 3 WHEN p42 = 6 THEN 4
                    WHEN p42 IN (7,8,9) THEN 6 WHEN p42 = 10 THEN 7 ELSE 8 END) AS jefe_categoria_ocup
            FROM read_parquet('{p}') WHERE p04 = 1 GROUP BY id_hogar
        ) TO '{str(jefe_path).replace(chr(92), "/")}' (FORMAT PARQUET, COMPRESSION ZSTD)
    """)

    madre_path = temp_dir / "madre_agg.parquet"
    con.sql(f"""
        COPY (
            SELECT id_hogar,
                CASE WHEN MAX(CASE WHEN p04 = 1 AND p02 = 2 THEN 1 ELSE 0 END) = 1
                     AND MAX(CASE WHEN p04 = 2 THEN 1 ELSE 0 END) = 0
                     AND SUM(CASE WHEN p04 IN (3,4) THEN 1 ELSE 0 END) > 0 THEN 1 ELSE 0 END AS madre_soltera,
                CASE WHEN MAX(CASE WHEN p04 = 1 AND p02 = 2 THEN 1 ELSE 0 END) = 1
                     AND MAX(CASE WHEN p04 = 2 THEN 1 ELSE 0 END) = 0
                     AND SUM(CASE WHEN p04 IN (3,4) THEN 1 ELSE 0 END) > 0
                     THEN SUM(CASE WHEN p04 IN (3,4) THEN 1 ELSE 0 END) ELSE 0 END AS madre_soltera_hijos,
                SUM(CASE WHEN p04 IN (3,4) THEN 1 ELSE 0 END)::INT AS total_hijos_hogar,
                '{PERIODO}' AS periodo
            FROM read_parquet('{p}') GROUP BY id_hogar
        ) TO '{str(madre_path).replace(chr(92), "/")}' (FORMAT PARQUET, COMPRESSION ZSTD)
    """)

    ipm_path = temp_dir / "ipm_agg.parquet"
    nbi_path = temp_dir / "nbi_agg.parquet"
    ha = str(hog_agg).replace("\\", "/")
    con.sql(f"""
        COPY (
            SELECT id_hogar, periodo,
                hogar_no_asiste_escuela, hogar_rezago_escolar, hogar_analfabeto,
                hogar_priv_educacion, hogar_priv_trabajo, hogar_sin_seg_salud, hogar_priv_salud
            FROM read_parquet('{ha}')
        ) TO '{str(ipm_path).replace(chr(92), "/")}' (FORMAT PARQUET, COMPRESSION ZSTD)
    """)
    con.sql(f"""
        COPY (
            SELECT id_hogar, periodo, total_dependientes,
                CASE WHEN hogar_total_ocupados > 0
                     AND total_dependientes::DOUBLE / hogar_total_ocupados > 3
                     AND jefe_escolaridad_baja = 1 THEN 1 ELSE 0 END AS nbi_priv_dependencia,
                hogar_ninos_no_escuela AS nbi_priv_asistencia
            FROM read_parquet('{ha}')
        ) TO '{str(nbi_path).replace(chr(92), "/")}' (FORMAT PARQUET, COMPRESSION ZSTD)
    """)
    print("Agregados persona exportados a", temp_dir, flush=True)


def prepare_hog_viv_slim(f_hog: Path, f_viv: Path, temp_dir: Path) -> tuple[Path, Path]:
    """Lee hogar/vivienda con columnas minimas y guarda parquet slim."""
    hog_slim = temp_dir / "hog_slim.parquet"
    viv_slim = temp_dir / "viv_slim.parquet"
    if hog_slim.exists() and viv_slim.exists():
        print("Reutilizando hog_slim / viv_slim", flush=True)
        return hog_slim, viv_slim

    print("Leyendo hogar (columnas minimas)...", flush=True)
    hog, _ = pyreadstat.read_sav(str(f_hog), usecols=HOG_USECOLS)
    hog.columns = [c.upper() for c in hog.columns]
    hog = hog[hog["INH"].astype(str) != "00"].copy()
    hog["ID_HOG"] = hog["ID_HOG"].astype(str)
    hog["ID_VIV"] = hog["ID_VIV"].astype(str)
    hog["PARROQ"] = hog["PARROQ"].astype(str)
    hog.to_parquet(hog_slim, index=False)
    print(f"  hog_slim: {len(hog):,} hogares", flush=True)
    del hog
    gc.collect()

    print("Leyendo vivienda (columnas minimas)...", flush=True)
    viv, _ = pyreadstat.read_sav(str(f_viv), usecols=VIV_USECOLS)
    viv.columns = [c.upper() for c in viv.columns]
    viv["ID_VIV"] = viv["ID_VIV"].astype(str)
    viv["PARROQ"] = viv["PARROQ"].astype(str)
    viv.to_parquet(viv_slim, index=False)
    print(f"  viv_slim: {len(viv):,} viviendas", flush=True)
    del viv
    gc.collect()
    return hog_slim, viv_slim


def load_parroquia_aggs(temp_dir: Path, id_hogares: list[str]):
    """Carga agregados persona solo para los hogares de una parroquia."""
    import duckdb

    if not id_hogares:
        empty = pd.DataFrame({"id_hogar": pd.Series(dtype=str)})
        return empty, empty, empty, empty, empty

    con = duckdb.connect()
    ids_df = pd.DataFrame({"id_hogar": id_hogares})
    con.register("ids_p", ids_df)
    base = str(temp_dir).replace("\\", "/")

    def _q(name: str) -> pd.DataFrame:
        return con.sql(f"""
            SELECT a.* FROM read_parquet('{base}/{name}') a
            INNER JOIN ids_p USING (id_hogar)
        """).df()

    hog = _q("hog_agg.parquet")
    if not hog.empty:
        hog = hog.merge(_q("jefe_agg.parquet")[["id_hogar", "jefe_escolaridad"]], on="id_hogar", how="left")
    return hog, _q("jefe_agg.parquet"), _q("madre_agg.parquet"), _q("ipm_agg.parquet"), _q("nbi_agg.parquet")


def parroquia_safe_name(parroq: str) -> str:
    return re.sub(r"[^\w\-]", "_", str(parroq))


def chunk_path_for(parroq: str) -> Path:
    return CHUNKS_DIR / f"{parroquia_safe_name(parroq)}.parquet"


def _parquet_row_count(path: Path) -> int | None:
    if not path.exists() or path.stat().st_size < 1000:
        return None
    try:
        import duckdb
        p = str(path).replace("\\", "/")
        return int(duckdb.connect().sql(f"SELECT COUNT(*) FROM read_parquet('{p}')").fetchone()[0])
    except Exception:
        return None


def chunk_is_done(path: Path, expected_rows: int | None = None) -> bool:
    """True si el chunk existe y es valido (no corrupto / a medias)."""
    if not path.exists() or path.stat().st_size < 1000:
        return False
    if expected_rows is not None:
        n = _parquet_row_count(path)
        return n is not None and n == expected_rows
    return True


def _chunk_staging_dir() -> Path:
    """Escritura fuera de OneDrive: evita WinError 5 al renombrar."""
    d = Path(os.environ.get("LOCALAPPDATA", str(TEMP_DIR))) / "cpv_chunks_staging"
    d.mkdir(parents=True, exist_ok=True)
    return d


def _install_parquet_with_retries(src: Path, dest: Path) -> None:
    """Copia a destino con reintentos (OneDrive/antivirus suelen bloquear 1-5 s)."""
    last_err: OSError | None = None
    for attempt in range(1, CHUNK_WRITE_RETRIES + 1):
        try:
            dest.parent.mkdir(parents=True, exist_ok=True)
            if dest.exists():
                dest.unlink()
            shutil.copy2(src, dest)
            if dest.stat().st_size < 1000:
                raise OSError(f"destino invalido: {dest}")
            return
        except OSError as err:
            last_err = err
            if attempt < CHUNK_WRITE_RETRIES:
                time.sleep(CHUNK_WRITE_RETRY_BASE_SEC * attempt)
    raise last_err  # type: ignore[misc]


def _chunk_tmp_path(path: Path) -> Path:
    return path.with_name(path.name + ".tmp")


def try_finalize_chunk(path: Path, expected_rows: int | None = None) -> bool:
    """Promueve .parquet.tmp huerfano o limpia basura; True si el chunk ya esta listo."""
    tmp = _chunk_tmp_path(path)

    if chunk_is_done(path, expected_rows):
        if tmp.exists():
            try:
                tmp.unlink()
            except OSError:
                pass
        return True

    if tmp.exists() and tmp.stat().st_size >= 1000:
        n_tmp = _parquet_row_count(tmp)
        if expected_rows is None or n_tmp == expected_rows:
            try:
                _install_parquet_with_retries(tmp, path)
                try:
                    tmp.unlink()
                except OSError:
                    pass
                return chunk_is_done(path, expected_rows)
            except OSError as err:
                print(f"  AVISO: no se pudo promover {tmp.name}: {err}", flush=True)
        elif n_tmp is not None:
            print(f"  AVISO: {tmp.name} filas={n_tmp} meta={expected_rows}; se reprocesara", flush=True)
            try:
                tmp.unlink()
            except OSError:
                pass

    return chunk_is_done(path, expected_rows)


def cleanup_stale_tmp_files() -> int:
    """Elimina .parquet.tmp cuando ya existe el .parquet final."""
    removed = 0
    for tmp in CHUNKS_DIR.glob("*.parquet.tmp"):
        final = tmp.with_suffix("")
        if final.exists() and final.stat().st_size >= 1000:
            try:
                tmp.unlink()
                removed += 1
            except OSError:
                pass
    return removed


def save_chunk_atomic(part: pd.DataFrame, path: Path) -> None:
    """Escribe en LOCALAPPDATA y copia al destino (compatible con OneDrive)."""
    staging = _chunk_staging_dir() / f"{path.stem}_{os.getpid()}_{int(time.time())}.parquet"
    legacy_tmp = _chunk_tmp_path(path)
    try:
        part.to_parquet(staging, index=False)
        _install_parquet_with_retries(staging, path)
    finally:
        staging.unlink(missing_ok=True)
    if legacy_tmp.exists():
        try:
            legacy_tmp.unlink()
        except OSError:
            pass


def load_progress() -> dict:
    if PROGRESS_FILE.exists():
        return json.loads(PROGRESS_FILE.read_text(encoding="utf-8"))
    return {"completed": [], "last_parroq": None, "updated": None}


def mark_parroquia_done(parroq: str, n_hogares: int) -> None:
    prog = load_progress()
    done = set(prog.get("completed", []))
    done.add(parroq)
    prog["completed"] = sorted(done)
    prog["last_parroq"] = parroq
    prog["updated"] = datetime.now().isoformat(timespec="seconds")
    prog["n_completed"] = len(done)
    PROGRESS_FILE.write_text(json.dumps(prog, indent=2), encoding="utf-8")


def count_done_parroquias(parroquias_df: pd.DataFrame) -> int:
    n = 0
    for row in parroquias_df.itertuples(index=False):
        if chunk_is_done(chunk_path_for(str(row.PARROQ)), int(row.n_hogares)):
            n += 1
    return n


def merge_parroquia_chunks(chunks_dir: Path, out_path: Path) -> int:
    import duckdb

    pattern = str(chunks_dir / "*.parquet").replace("\\", "/")
    out = str(out_path).replace("\\", "/")
    con = duckdb.connect()
    n = con.sql(f"SELECT COUNT(*) FROM read_parquet('{pattern}')").fetchone()[0]
    con.sql(f"COPY (SELECT * FROM read_parquet('{pattern}')) TO '{out}' (FORMAT PARQUET, COMPRESSION ZSTD)")
    return int(n)


def build_cpv_chunk(
    hog: pd.DataFrame,
    viv: pd.DataFrame,
    base_pers: pd.DataFrame,
    jefe: pd.DataFrame,
    base_madre: pd.DataFrame,
    base_ipm: pd.DataFrame,
    base_nbi: pd.DataFrame,
) -> pd.DataFrame:
    viv_h = harmonize_vivienda_hogar(hog, viv)
    base_asb = asb(viv_h)
    base_def = deficit_habitacional(viv_h)
    base_viv_orig = vivienda_original(viv_h)

    v = viv_h
    v_flags = pd.DataFrame({
        "id_hogar": v["id_hogar"],
        "nbi_priv_servicios": ((v["vi10"] != 1) | (v["vi09"] >= 3) | (v["vi12"] != 1)).astype(int),
        "ipm_saneamiento_inadecuado": (v["vi09"] >= 4).astype(int),
        "ipm_basura_inadecuada": (v["vi13"] != 2).astype(int),
        "ipm_sin_internet": np.where(v["vi20"] == 2, 1, 0),
    })
    ipm = base_ipm.merge(v_flags, on="id_hogar", how="left")
    nbi = base_nbi.merge(v_flags[["id_hogar", "nbi_priv_servicios"]], on="id_hogar", how="left")
    nbi["periodo"] = PERIODO

    chunk = base_asb.merge(base_def, on=["id_hogar", "periodo"])
    chunk = chunk.merge(base_viv_orig, on=["id_hogar", "periodo"])
    chunk = chunk.merge(base_pers, on=["id_hogar", "periodo"])
    jefe_cols = [c for c in jefe.columns if c != "id_hogar" and c != "jefe_escolaridad"]
    chunk = chunk.merge(jefe[["id_hogar"] + jefe_cols], on="id_hogar", how="left")
    chunk = chunk.merge(ipm, on=["id_hogar", "periodo"], suffixes=("", "_dup"))
    chunk = chunk.merge(nbi, on=["id_hogar", "periodo"], suffixes=("", "_nbi"))
    madre_cols = [c for c in ["id_hogar", "periodo", "madre_soltera", "madre_soltera_hijos"] if c in base_madre.columns]
    chunk = chunk.merge(base_madre[madre_cols], on=["id_hogar", "periodo"])

    chunk["anio"] = int(PERIODO)
    chunk["fexp"] = chunk.get("fexp_censo", 1)
    chunk["indice_hacinamiento"] = chunk["hogar_num_miembros"] / chunk["num_dormitorios"].clip(lower=1)
    chunk["hacinamiento_critico"] = (chunk["indice_hacinamiento"] > 3).astype(int)
    chunk["interac_educ_formalidad"] = chunk["jefe_escolaridad"].fillna(0) * chunk["prop_formalidad_hogar"].fillna(0)
    chunk["ipm_priv_count"] = (
        chunk["hogar_priv_educacion"] * 1.0 + chunk["hogar_priv_trabajo"] * 1.0 + chunk["hogar_priv_salud"] * 1.0
        + np.where((chunk["hacinamiento_critico"] == 1) | (chunk["ipm_saneamiento_inadecuado"] == 1) | (chunk["deficit_total"] == 1), 1, 0) * 0.5
        + np.where((chunk["ipm_basura_inadecuada"] == 1) | (chunk["ipm_sin_internet"] == 1), 1, 0) * 0.5
    )
    chunk["ipm_pobre"] = (chunk["ipm_priv_count"] > 1.67).astype(int)
    chunk["nbi_total"] = (
        chunk["deficit_cuantitativo"] + chunk["hacinamiento_critico"]
        + chunk["nbi_priv_servicios"].fillna(0) + chunk["nbi_priv_dependencia"].fillna(0) + chunk["nbi_priv_asistencia"].fillna(0)
    )
    chunk["nbi_pobre"] = (chunk["nbi_total"] >= 1).astype(int)
    chunk["fuente"] = "CPV_2022"
    return chunk


def main() -> None:
    import duckdb

    folder = find_cpv_dir()
    f_hog = find_sav(folder, [r"Hogar.*Manloc"])
    f_viv = find_sav(folder, [r"Vivienda.*Manloc"])
    f_per = find_sav(folder, [r"Poblacion.*Manloc"])

    TEMP_DIR.mkdir(parents=True, exist_ok=True)
    CHUNKS_DIR.mkdir(parents=True, exist_ok=True)

    print("=" * 72, flush=True)
    print("CPV 2022 — procesamiento por PARROQUIA (bajo uso de RAM)", flush=True)
    print(datetime.now().strftime("%Y-%m-%d %H:%M:%S"), flush=True)
    print("=" * 72, flush=True)

    hog_slim, viv_slim = prepare_hog_viv_slim(f_hog, f_viv, TEMP_DIR)
    hs = str(hog_slim).replace("\\", "/")

    con = duckdb.connect()
    parroquias = con.sql(f"""
        SELECT PARROQ, COUNT(*)::INT AS n_hogares
        FROM read_parquet('{hs}')
        GROUP BY PARROQ
        ORDER BY PARROQ
    """).df()
    total_parroquias = len(parroquias)
    total_hogares_meta = int(parroquias["n_hogares"].sum())
    already = count_done_parroquias(parroquias)
    print(f"Parroquias: {total_parroquias:,} | Hogares meta: {total_hogares_meta:,}", flush=True)
    print(
        f"Reanudacion: {already:,}/{total_parroquias:,} parroquias ya en disco "
        f"({100*already/total_parroquias:.1f}%)",
        flush=True,
    )
    stale_tmp = cleanup_stale_tmp_files()
    if stale_tmp:
        print(f"  Limpieza: {stale_tmp} archivos .parquet.tmp obsoletos eliminados", flush=True)
    if already > 0:
        print(f"  Chunks: {CHUNKS_DIR}", flush=True)
        print("  (Re-ejecutar el mismo comando continua donde quedo)", flush=True)
    if "OneDrive" in str(ROOT):
        print("  Nota: chunks se escriben via disco local (AppData) por bloqueos de OneDrive", flush=True)

    ids_all = set(con.sql(f"SELECT DISTINCT ID_HOG FROM read_parquet('{hs}')").df()["ID_HOG"].astype(str))
    pers_path = stream_persona_parquet(f_per, ids_all, TEMP_DIR)
    aggregate_persona_duckdb(pers_path, TEMP_DIR)
    del ids_all, pers_path
    gc.collect()

    vs = str(viv_slim).replace("\\", "/")
    t0 = time.time()
    total_written = 0
    skipped = 0

    for i, row in enumerate(parroquias.itertuples(index=False), 1):
        parroq = str(row.PARROQ)
        n_meta = int(row.n_hogares)
        chunk_path = chunk_path_for(parroq)

        if try_finalize_chunk(chunk_path, n_meta):
            total_written += n_meta
            skipped += 1
            pct = 100.0 * i / total_parroquias
            print(
                f"[{i:4d}/{total_parroquias}] PARROQ={parroq} | "
                f"SKIP (ya existe) | acum {total_written:,} ({pct:.1f}%)",
                flush=True,
            )
            continue

        h = con.sql(f"""
            SELECT * FROM read_parquet('{hs}') WHERE PARROQ = '{parroq.replace("'", "''")}'
        """).df()
        v = con.sql(f"""
            SELECT * FROM read_parquet('{vs}') WHERE PARROQ = '{parroq.replace("'", "''")}'
        """).df()

        id_list = h["ID_HOG"].astype(str).tolist()
        bp, jf, bm, bi, bn = load_parroquia_aggs(TEMP_DIR, id_list)
        part = build_cpv_chunk(h, v, bp, jf, bm, bi, bn)
        if len(part) != n_meta:
            print(f"  AVISO: hogares chunk={len(part)} meta={n_meta}", flush=True)
        save_chunk_atomic(part, chunk_path)
        mark_parroquia_done(parroq, len(part))

        total_written += len(part)
        elapsed = time.time() - t0
        pct = 100.0 * i / total_parroquias
        rate = total_written / elapsed if elapsed > 0 else 0
        eta_min = (total_hogares_meta - total_written) / rate / 60 if rate > 0 else 0
        print(
            f"[{i:4d}/{total_parroquias}] PARROQ={parroq} | "
            f"+{len(part):,} hog | acum {total_written:,}/{total_hogares_meta:,} "
            f"({pct:.1f}%) | ETA ~{eta_min:.0f} min",
            flush=True,
        )
        del h, v, bp, jf, bm, bi, bn, part, id_list
        gc.collect()

    done_final = count_done_parroquias(parroquias)
    print("-" * 72, flush=True)
    print(f"Parroquias completadas: {done_final}/{total_parroquias} | Reutilizadas (SKIP): {skipped}", flush=True)

    if done_final < total_parroquias:
        print(
            f"\nPENDIENTE: faltan {total_parroquias - done_final} parroquias. "
            "Re-ejecute el mismo comando para continuar.\n"
            "NO se genero la base final hasta completar todas las parroquias.",
            flush=True,
        )
        return

    print("Todas las parroquias listas. Uniendo chunks en base final...", flush=True)
    if OUT.exists():
        OUT.unlink()
    n_final = merge_parroquia_chunks(CHUNKS_DIR, OUT)
    print("=" * 72, flush=True)
    print("LISTO:", OUT, flush=True)
    print(f"Hogares exportados: {n_final:,}", flush=True)
    print(f"Tiempo total: {(time.time()-t0)/60:.1f} min", flush=True)
    print("=" * 72, flush=True)


def agregar_persona_fix(pers_h: pd.DataFrame, jefe: pd.DataFrame) -> pd.DataFrame:
    """Agregacion personas corregida (groupby sin bug de indices)."""
    p = pers_h.copy()
    p["escolaridad"] = f_escolaridad(p["p10a"], p["p10b"])
    p["es_prof"] = (p["p10a"] >= 8).astype(int)
    p["alfab"] = ((p["p10a"] >= 4) & (p["p03"] >= 15)).astype(int)
    p["es_nini"] = ((p["p03"].between(15, 24)) & (p["empleo"] != 1) & (p["p10a"] <= 4)).astype(int)
    p["desocupado"] = p["condact"].isin([2, 3]).astype(int)
    p["informal_inec"] = ((p["condact"] == 1) & (p["p61b1"] == 5)).astype(int)
    p["es_ocup_gob"] = ((p["empleo"] == 1) & (p["p42"] == 1)).astype(int)
    p["es_dep"] = ((p["p03"] < 15) | (p["p03"] > 64)).astype(int)
    p["con_seg"] = p["p61b1"].isin([1, 2, 3, 4]).astype(int)

    g = p.groupby("id_hogar", as_index=False).agg(
        hogar_num_miembros=("p03", "count"),
        hogar_num_infantes=("p03", lambda s: (s < 5).sum()),
        hogar_num_ninos=("p03", lambda s: ((s >= 5) & (s < 12)).sum()),
        hogar_num_adolescentes=("p03", lambda s: ((s >= 12) & (s < 19)).sum()),
        hogar_escolaridad_prom=("escolaridad", "mean"),
        hogar_max_escolaridad=("escolaridad", "max"),
        hogar_tiene_profesional=("es_prof", "max"),
        hogar_total_ocupados=("empleo", lambda s: (s == 1).sum()),
        hogar_num_con_seguridad=("con_seg", "sum"),
        hogar_num_estudiantes=("p36", lambda s: (s == 3).sum()),
        hogar_tasa_alfabetismo=("alfab", "mean"),
        hogar_tasa_desempleo=("desocupado", "sum"),
        hogar_ocup_gobierno=("es_ocup_gob", "sum"),
        total_hijos_hogar=("p04", lambda s: s.isin([3, 4]).sum()),
        tasa_dependencia_ratio=("es_dep", "mean"),
    )
    occ = p[p["empleo"] == 1].groupby("id_hogar")["escolaridad"].mean().rename("hogar_escolaridad_prom_ocupados")
    g = g.merge(occ, on="id_hogar", how="left").fillna({"hogar_escolaridad_prom_ocupados": 0})
    g["prop_miembros_ocupados"] = g["hogar_total_ocupados"] / g["hogar_num_miembros"].clip(lower=1)
    g["prop_formalidad_hogar"] = g["hogar_num_con_seguridad"] / g["hogar_total_ocupados"].clip(lower=1).replace(0, np.nan)
    g["prop_formalidad_hogar"] = g["prop_formalidad_hogar"].fillna(0)
    g["hogar_nivel_predominante"] = 1
    g["hogar_tasa_desempleo"] = g["hogar_tasa_desempleo"] / g["hogar_num_miembros"].clip(lower=1)
    g["hogar_priv_trabajo"] = 0
    g["periodo"] = PERIODO
    g = g.merge(jefe[["id_hogar", "jefe_escolaridad"]], on="id_hogar", how="left")
    return g


if __name__ == "__main__":
    main()
