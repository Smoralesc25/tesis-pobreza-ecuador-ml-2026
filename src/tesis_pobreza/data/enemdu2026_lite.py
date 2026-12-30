"""Armonización lite ENEMDU 2026 (persona+vivienda → hogar) para sandbox M1."""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
import pyreadstat

RAW_2026 = Path(__file__).resolve().parents[3] / "data" / "raw" / "enemdu2026"
LINEA_POBREZA_2026 = 94.08  # referencia tesis / proyección


def _escolaridad(p10a: pd.Series, p10b: pd.Series) -> pd.Series:
    a = pd.to_numeric(p10a, errors="coerce").fillna(0).astype(int)
    b = pd.to_numeric(p10b, errors="coerce").fillna(0).astype(int)
    out = np.zeros(len(a), dtype=float)
    out = np.where(a == 1, 0, out)
    out = np.where((a == 2) & (b == 0), 0, out)
    out = np.where((a == 2) & b.between(1, 9), b + 1, out)
    out = np.where(a == 3, 1, out)
    out = np.where(a == 4, 1 + b, out)
    out = np.where(a == 5, b, out)
    out = np.where(a == 6, 7 + b, out)
    out = np.where(a == 7, 10 + b, out)
    out = np.where(a.isin([8, 9]), 13 + b, out)
    out = np.where(a == 10, 18 + b, out)
    return pd.Series(out, index=a.index)


def _techo_pared_piso(v: pd.DataFrame) -> pd.DataFrame:
    a3, b3 = v["vi03a"], v["vi03b"]
    a5, b5 = v["vi05a"], v["vi05b"]
    a4, b4 = v["vi04a"], v["vi04b"]
    techo = np.select(
        [
            a3.isna() | b3.isna(),
            ((a3 == 1) & b3.isin([1, 2])) | ((b3 == 1) & a3.isin([2, 3, 4])),
            ((a3 == 1) & (b3 == 3)) | ((b3 == 2) & a3.isin([2, 3, 4])),
            ((b3 == 3) & a3.isin([2, 3, 4])) | a3.isin([5, 6]),
        ],
        [np.nan, 1, 2, 3],
        default=0,
    )
    pared = np.select(
        [
            a5.isna() | b5.isna(),
            ((a5 == 1) & b5.isin([1, 2])) | ((a5 == 2) & (b5 == 1)),
            ((a5 == 1) & (b5 == 3))
            | ((a5 == 2) & (b5 == 2))
            | (a5.isin([3, 4, 5]) & b5.isin([1, 2])),
            ((b5 == 3) & a5.isin([2, 3, 4, 5])) | a5.isin([6, 7]),
        ],
        [np.nan, 1, 2, 3],
        default=0,
    )
    piso = np.select(
        [
            a4.isna() | b4.isna(),
            ((a4 <= 3) & b4.isin([1, 2])) | ((b4 == 1) & a4.isin([4, 5])),
            ((a4 <= 3) & (b4 == 3))
            | ((b4 == 2) & a4.isin([4, 5]))
            | ((a4 == 6) & (b4 == 1)),
            ((b4 == 3) & a4.isin([4, 5, 6])) | ((a4 == 6) & (b4 == 2)) | a4.isin([7, 8]),
        ],
        [np.nan, 1, 2, 3],
        default=0,
    )
    def_hab = np.select(
        [
            np.isnan(techo) | np.isnan(pared) | np.isnan(piso),
            (techo == 1) & (pared == 1) & (piso == 1),
            (techo == 3) | (pared == 3) | (piso == 3),
        ],
        [np.nan, 1, 3],
        default=2,
    )
    return pd.DataFrame(
        {
            "techo": techo,
            "pared": pared,
            "piso": piso,
            "def_hab": def_hab,
            "deficit_total": np.where(np.isnan(def_hab), np.nan, (def_hab >= 2).astype(float)),
            "deficit_cualitativo": np.where(def_hab == 2, 1.0, 0.0),
            "deficit_cuantitativo": np.where(def_hab == 3, 1.0, 0.0),
            "estado_techo": b3,
            "estado_piso": b4,
            "estado_pared": b5,
        },
        index=v.index,
    )


def _asb(v: pd.DataFrame) -> pd.DataFrame:
    area = v["area"]
    elec = (v["vi12"] == 1).astype(float)
    cocina = v["vi08"].isin([1, 3]).astype(float)
    basura = (v["vi13"] == 2).astype(float)
    saneamiento = (
        ((area == 1) & (v["vi09"] == 1)) | ((area == 2) & v["vi09"].isin([1, 2]))
    ).astype(float)
    agua = np.where(
        area == 1,
        (v["vi10"] == 1) & v["vi10a"].isin([1, 2]),
        np.where(
            area == 2,
            v["vi10"].isin([1, 2, 3]) & v["vi10a"].isin([1, 2]),
            False,
        ),
    ).astype(float)
    return pd.DataFrame(
        {
            "elec": elec,
            "cocina_exclusiva": (v["vi07b"] == 1).astype(float),
            "basura": basura,
            "saneamiento": saneamiento,
            "agua_adecuada": agua,
            "n_servicios": elec + cocina + basura + saneamiento + agua,
        },
        index=v.index,
    )


def _read_sav(path: Path) -> pd.DataFrame:
    df, _ = pyreadstat.read_sav(str(path))
    df.columns = [c.lower() for c in df.columns]
    return df


def build_hogar_mes(periodo: str, folder: Path) -> pd.DataFrame:
    """Construye base hogar armonizada lite para un mes YYYYMM."""
    pers = _read_sav(folder / f"enemdu_persona_2026_{periodo[4:]}.sav")
    viv = _read_sav(folder / f"enemdu_vivienda_hogar_2026_{periodo[4:]}.sav")
    for df in (pers, viv):
        df["periodo"] = str(int(float(df["periodo"].iloc[0]))) if "periodo" in df.columns else periodo
        df["periodo"] = df["periodo"].astype(str).str.replace(r"\.0$", "", regex=True)
        df["id_hogar"] = df["id_hogar"].astype(str)
        df["id_vivienda"] = df["id_vivienda"].astype(str)

    for c in (
        "p02", "p03", "p04", "p10a", "p10b", "p21", "p36", "p42", "p45", "p47a",
        "p61b1", "condact", "empleo", "ingpc", "fexp", "area",
    ):
        if c in pers.columns:
            pers[c] = pd.to_numeric(pers[c], errors="coerce")

    viv_num = [
        "area", "vi01", "vi02", "vi03a", "vi03b", "vi04a", "vi04b", "vi05a", "vi05b",
        "vi06", "vi07", "vi07b", "vi08", "vi09", "vi10", "vi10a", "vi11", "vi12", "vi13", "vi14",
    ]
    for c in viv_num:
        if c in viv.columns:
            viv[c] = pd.to_numeric(viv[c], errors="coerce")

    # Cohortes (jefe)
    jefe = pers[pers["p04"] == 1].copy()
    anio = int(periodo[:4])
    jefe["anio_nacimiento"] = anio - jefe["p03"]
    jefe["quinque_nac"] = (np.floor(jefe["anio_nacimiento"] / 5) * 5).astype(int)
    jefe["quinque_label"] = jefe["quinque_nac"].astype(str) + "-" + (jefe["quinque_nac"] + 4).astype(str)
    jefe["sexo"] = jefe["p02"]
    jefe["cod_provincia"] = jefe["id_vivienda"].str[:2].str.zfill(2)
    jefe["id_cohorte"] = (
        jefe["quinque_label"].astype(str)
        + "_"
        + jefe["sexo"].fillna(0).astype(int).astype(str)
        + "_"
        + jefe["cod_provincia"]
    )
    cohort = jefe[["id_hogar", "periodo", "id_cohorte", "quinque_label", "sexo", "cod_provincia"]].drop_duplicates(
        "id_hogar"
    )

    # Agregados personas
    esc = _escolaridad(pers["p10a"], pers["p10b"])
    pers = pers.assign(
        escolaridad=esc,
        es_profesional=(pers["p10a"] >= 8).astype(float),
        alfabetizado=((pers["p10a"] >= 4) & (pers["p03"] >= 15)).astype(float),
        niv_inst_num=np.select(
            [pers["p10a"] <= 4, pers["p10a"].isin([5, 6]), pers["p10a"] >= 7],
            [1, 2, 3],
            default=np.nan,
        ),
        es_nini=(
            (pers["p03"].between(15, 24)) & (pers["empleo"] != 1) & (pers["p10a"] <= 4)
        ).astype(float),
        pea=pers["condact"].isin([1, 2, 3]).astype(float),
        desocupado=pers["condact"].isin([2, 3]).astype(float),
        subocupado=((pers["condact"] == 1) & (pers["p45"] < 40) & (pers["p47a"] == 1)).astype(float),
        informal_inec=((pers["condact"] == 1) & (pers["p61b1"] == 5)).astype(float),
        informal_oit=(
            (pers["condact"] == 1)
            & ((pers["p61b1"] == 5) | pers["p42"].isin([6, 7, 8, 9, 10]))
        ).astype(float),
        es_empleado_gobierno=((pers["empleo"] == 1) & (pers["p42"] == 1)).astype(float),
        es_empleado_privado=((pers["empleo"] == 1) & pers["p42"].isin([2, 3])).astype(float),
        es_jornalero=((pers["empleo"] == 1) & (pers["p42"] == 4)).astype(float),
        es_patrono=((pers["empleo"] == 1) & (pers["p42"] == 5)).astype(float),
        es_cuenta_propia=((pers["empleo"] == 1) & (pers["p42"] == 6)).astype(float),
        es_trab_hogar_no_rem=((pers["empleo"] == 1) & pers["p42"].isin([7, 8, 9])).astype(float),
        es_empleado_domestico=((pers["empleo"] == 1) & (pers["p42"] == 10)).astype(float),
    )

    g = pers.groupby(["id_hogar", "periodo"], sort=False)
    agg = g.agg(
        hogar_num_miembros=("p03", "size"),
        hogar_num_infantes=("p03", lambda s: (s < 5).sum()),
        hogar_num_ninos=("p03", lambda s: ((s >= 5) & (s < 12)).sum()),
        hogar_num_adolescentes=("p03", lambda s: ((s >= 12) & (s < 19)).sum()),
        hogar_num_adultos_mayores=("p03", lambda s: (s > 64).sum()),
        hogar_escolaridad_prom=("escolaridad", "mean"),
        hogar_max_escolaridad=("escolaridad", "max"),
        hogar_tiene_profesional=("es_profesional", "max"),
        hogar_total_ocupados=("empleo", lambda s: (s == 1).sum()),
        hogar_num_con_seguridad=("p61b1", lambda s: s.isin([1, 2, 3, 4]).sum()),
        hogar_num_rentistas=("p36", lambda s: (s == 1).sum()),
        hogar_num_jubilados=("p36", lambda s: (s == 2).sum()),
        hogar_num_estudiantes=("p36", lambda s: (s == 3).sum()),
        hogar_num_amas_casa=("p36", lambda s: (s == 4).sum()),
        hogar_num_discapacidad=("p36", lambda s: (s == 5).sum()),
        hogar_num_otra_actividad=("p36", lambda s: (s == 6).sum()),
        hogar_tasa_alfabetismo=("alfabetizado", "mean"),
        hogar_ocup_gobierno=("es_empleado_gobierno", "sum"),
        hogar_ocup_privado=("es_empleado_privado", "sum"),
        hogar_ocup_jornalero=("es_jornalero", "sum"),
        hogar_ocup_patrono=("es_patrono", "sum"),
        hogar_ocup_cuenta_propia=("es_cuenta_propia", "sum"),
        hogar_ocup_hogar_no_rem=("es_trab_hogar_no_rem", "sum"),
        hogar_ocup_domestico=("es_empleado_domestico", "sum"),
        ingpc=("ingpc", "first"),
        fexp=("fexp", "first"),
    ).reset_index()

    # Optimizado: agregados laborales vectorizados
    pers["_dep"] = ((pers["p03"] < 15) | (pers["p03"] > 64)).astype(float)
    pers["_young"] = ((pers["p03"] >= 15) & (pers["p03"] <= 24)).astype(float)
    pers["_emp"] = (pers["empleo"] == 1).astype(float)
    pers["_form"] = ((pers["empleo"] == 1) & pers["p61b1"].isin([1, 2, 3, 4])).astype(float)
    pers["_cond1"] = (pers["condact"] == 1).astype(float)
    g = pers.groupby(["id_hogar", "periodo"], sort=False)
    lab_df = g.agg(
        tasa_dependencia_ratio=("_dep", "mean"),
        prop_miembros_ocupados=("_emp", "mean"),
        hogar_tasa_ninis=("es_nini", "sum"),
        _young=("_young", "sum"),
        hogar_tasa_desempleo=("desocupado", "sum"),
        _pea=("pea", "sum"),
        hogar_tasa_informalidad=("informal_inec", "sum"),
        hogar_tasa_informalidad_oit=("informal_oit", "sum"),
        hogar_tasa_subocupacion=("subocupado", "sum"),
        _cond1=("_cond1", "sum"),
        _form_sum=("_form", "sum"),
        _emp_sum=("_emp", "sum"),
        hogar_nivel_predominante=("niv_inst_num", lambda s: s.mode(dropna=True).iloc[0] if s.notna().any() else 1),
    ).reset_index()
    lab_df["hogar_tasa_ninis"] = lab_df["hogar_tasa_ninis"] / lab_df["_young"].clip(lower=1)
    lab_df["hogar_tasa_desempleo"] = np.where(
        lab_df["_pea"] > 0, lab_df["hogar_tasa_desempleo"] / lab_df["_pea"], 0
    )
    lab_df["hogar_tasa_informalidad"] = np.where(
        lab_df["_cond1"] > 0, lab_df["hogar_tasa_informalidad"] / lab_df["_cond1"], 0
    )
    lab_df["hogar_tasa_informalidad_oit"] = np.where(
        lab_df["_cond1"] > 0, lab_df["hogar_tasa_informalidad_oit"] / lab_df["_cond1"], 0
    )
    lab_df["hogar_tasa_subocupacion"] = np.where(
        lab_df["_cond1"] > 0, lab_df["hogar_tasa_subocupacion"] / lab_df["_cond1"], 0
    )
    lab_df["prop_formalidad_hogar"] = np.where(
        lab_df["_emp_sum"] > 0, lab_df["_form_sum"] / lab_df["_emp_sum"], 0
    )
    esc_occ = (
        pers.loc[pers["empleo"] == 1]
        .groupby(["id_hogar", "periodo"])["escolaridad"]
        .mean()
        .rename("hogar_escolaridad_prom_ocupados")
        .reset_index()
    )
    lab_df = lab_df.merge(esc_occ, how="left")
    lab_df["hogar_escolaridad_prom_ocupados"] = lab_df["hogar_escolaridad_prom_ocupados"].fillna(0)
    div = (
        pers.loc[pers["empleo"] == 1]
        .groupby(["id_hogar", "periodo"])["p42"]
        .nunique()
        .rename("hogar_diversidad_laboral")
        .reset_index()
    )
    lab_df = lab_df.merge(div, how="left")
    lab_df["hogar_diversidad_laboral"] = lab_df["hogar_diversidad_laboral"].fillna(0)
    lab_df = lab_df.drop(
        columns=["_young", "_pea", "_cond1", "_form_sum", "_emp_sum"], errors="ignore"
    )
    agg = agg.merge(lab_df, on=["id_hogar", "periodo"], how="left")

    # Jefe
    j2 = pers[pers["p04"] == 1][
        ["id_hogar", "periodo", "p02", "p03", "p10a", "p10b", "condact", "p42", "p15"]
        if "p15" in pers.columns
        else ["id_hogar", "periodo", "p02", "p03", "p10a", "p10b", "condact", "p42"]
    ].copy()
    j2["jefe_edad"] = j2["p03"]
    j2["jefe_sexo"] = j2["p02"]
    j2["jefe_escolaridad"] = _escolaridad(j2["p10a"], j2["p10b"])
    j2["jefe_condact"] = j2["condact"]
    j2["jefe_categoria_ocup"] = j2["p42"]
    if "p15" in j2.columns:
        j2["jefe_etnia"] = j2["p15"]
    else:
        j2["jefe_etnia"] = np.nan
    j2 = j2[
        [
            "id_hogar", "periodo", "jefe_edad", "jefe_sexo", "jefe_escolaridad",
            "jefe_condact", "jefe_categoria_ocup", "jefe_etnia",
        ]
    ]

    # Vivienda
    mat = _techo_pared_piso(viv)
    asb = _asb(viv)
    viv_out = pd.concat(
        [
            viv[["id_hogar", "periodo"]].reset_index(drop=True),
            mat.reset_index(drop=True),
            asb.reset_index(drop=True),
            pd.DataFrame(
                {
                    "area_urbano": (viv["area"] == 1).astype(float).values,
                    "tipo_via": viv["vi01"].values,
                    "tipo_vivienda": viv["vi02"].values,
                    "num_cuartos": viv["vi06"].values,
                    "num_dormitorios": viv["vi07"].values,
                    "servicio_higienico": viv["vi11"].values,
                    "tenencia_vivienda": viv["vi14"].values,
                }
            ),
        ],
        axis=1,
    )

    hog = (
        agg.merge(cohort, on=["id_hogar", "periodo"], how="left")
        .merge(j2, on=["id_hogar", "periodo"], how="left")
        .merge(viv_out, on=["id_hogar", "periodo"], how="left")
    )
    hog["anio"] = int(periodo[:4])
    hog["mes"] = int(periodo[4:])
    hog["ingpc"] = pd.to_numeric(hog["ingpc"], errors="coerce").fillna(0)
    hog["pobreza_linea"] = (hog["ingpc"] < LINEA_POBREZA_2026).astype(float)
    hog["pobreza_extrema"] = (hog["ingpc"] < LINEA_POBREZA_2026 * 0.5).astype(float)
    hog["total_dependientes"] = (
        hog["hogar_num_infantes"] + hog["hogar_num_ninos"] + hog["hogar_num_adolescentes"]
        + hog["hogar_num_adultos_mayores"]
    )
    hog["indice_hacinamiento"] = hog["hogar_num_miembros"] / hog["num_dormitorios"].clip(lower=1)
    hog["hacinamiento_critico"] = (hog["indice_hacinamiento"] > 3).astype(float)
    hog["hogar_priv_educacion"] = (hog["hogar_tasa_alfabetismo"] < 0.9).astype(float)
    hog["hogar_sin_seg_social"] = (hog["prop_formalidad_hogar"] < 0.5).astype(float)
    hog["hogar_priv_trabajo"] = (hog["hogar_tasa_desempleo"] > 0).astype(float)
    hog["nbi_priv_servicios"] = (hog["n_servicios"] < 3).astype(float)
    hog["nbi_total"] = (
        hog["nbi_priv_servicios"]
        + hog["deficit_total"].fillna(0)
        + hog["hacinamiento_critico"]
        + hog["hogar_priv_educacion"]
    )
    hog["ipm_priv_count"] = hog["nbi_total"]
    hog["ipm_basura_inadecuada"] = 1 - hog["basura"]
    hog["nbi_saneamiento_inadecuado"] = 1 - hog["saneamiento"]
    hog["interac_educ_formalidad"] = hog["hogar_escolaridad_prom"] * hog["prop_formalidad_hogar"]
    hog["total_hijos_hogar"] = hog["hogar_num_infantes"] + hog["hogar_num_ninos"]
    # dummies frecuentes en M1
    hog["tipo_via_3"] = (hog["tipo_via"] == 3).astype(float)
    hog["tipo_vivienda_2"] = (hog["tipo_vivienda"] == 2).astype(float)
    hog["tipo_vivienda_5"] = (hog["tipo_vivienda"] == 5).astype(float)
    hog["jefe_etnia_6"] = (hog["jefe_etnia"] == 6).astype(float)
    hog["jefe_categoria_ocup_3"] = (hog["jefe_categoria_ocup"] == 3).astype(float)
    hog["jefe_condact_1"] = (hog["jefe_condact"] == 1).astype(float)
    return hog


def build_all_2026(raw_root: Path | None = None) -> pd.DataFrame:
    root = raw_root or RAW_2026
    frames = []
    for folder in sorted(root.iterdir()):
        if not folder.is_dir():
            continue
        periodo = folder.name
        if not periodo.isdigit() or len(periodo) != 6:
            continue
        print(f"  armonizando {periodo}...", flush=True)
        frames.append(build_hogar_mes(periodo, folder))
    if not frames:
        raise FileNotFoundError(f"No hay carpetas YYYYMM en {root}")
    out = pd.concat(frames, ignore_index=True)
    out["periodo"] = out["periodo"].astype(str)
    return out
