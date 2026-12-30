"""
Builders de codebooks por capa del pipeline de datos.

Solo lectura de parquets/CSVs y metadatos del repo; no modifica bases.
"""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

from tesis_pobreza.data.variable_construction import list_construction_variables, lookup_construction
from tesis_pobreza.data.variable_metadata import (
    M1_DYNAMIC,
    enemdu_campo,
    lookup_variable_metadata,
    metadata_to_row,
)
from tesis_pobreza.features.aggregate import _META as PP_META
from tesis_pobreza.models.config_m1 import METADATA_COLS as M1_META, SEL_EXCLUDE as M1_EXCLUDE
from tesis_pobreza.models.config_m2 import METADATA_COLS as M2_META, SEL_EXCLUDE as M2_EXCLUDE
from tesis_pobreza.paths import (
    METRICS_DIR,
    RAW_DIR,
    RUTA_BASE_ENTRENAMIENTO,
    RUTA_CPV_HOGAR,
    RUTA_ENEMDU_PERSONAS,
    RUTA_ENEMDU_VIVIENDAS,
    RUTA_PANEL_HOGAR,
    RUTA_PRED_M1_ECON,
    RUTA_PRED_M1_ML,
    RUTA_PRED_M2,
    RUTA_PSEUDOPANEL,
)

SYNC_SCRIPT = "scripts/01_sync_processed.py"
MODELO_FIJADO = "XGBoost"

_AGG_CONTINUA = (
    "Promedio ponderado cohorte × periodo: sum(x_i × n_hogares_poblacion_i) / sum(n_hogares_poblacion_i)."
)
_AGG_BINARIA = "Proporción ponderada en la celda (0–1)."
_AGG_ANUAL = (
    "Colapso cohorte × mes → cohorte × año con la misma ponderación por n_hogares_poblacion."
)

# Campos microbase → rol documental
_PERSONA_ROLES: dict[str, str] = {
    "id_hogar": "llave",
    "id_vivienda": "llave",
    "periodo": "llave",
    "p02": "crudo",
    "p03": "crudo",
    "p04": "crudo",
    "p10a": "crudo",
    "p10b": "crudo",
    "condact": "crudo",
    "p42": "crudo",
    "p15": "crudo",
    "p36": "crudo",
    "p61b1": "crudo",
    "empleo": "crudo",
    "ingpc": "objetivo",
    "fexp": "ponderacion",
    "area": "crudo",
}

_VIVIENDA_ROLES: dict[str, str] = {
    "id_hogar": "llave",
    "id_vivienda": "llave",
    "periodo": "llave",
    "area": "crudo",
    "vi01": "crudo",
    "vi02": "crudo",
    "vi03a": "crudo",
    "vi03b": "crudo",
    "vi04a": "crudo",
    "vi04b": "crudo",
    "vi05a": "crudo",
    "vi05b": "crudo",
    "vi06": "crudo",
    "vi07": "crudo",
    "vi07b": "crudo",
    "vi08": "crudo",
    "vi09": "crudo",
    "vi10": "crudo",
    "vi10a": "crudo",
    "vi11": "crudo",
    "vi12": "crudo",
    "vi13": "crudo",
    "vi14": "crudo",
    "fexp": "ponderacion",
}

# Variables representativas para hoja trazabilidad
_TRAZA_VARS = [
    "nbi_total",
    "deficit_total",
    "hogar_escolaridad_prom",
    "tipo_via",
    "tipo_via_3",
    "jefe_etnia",
    "jefe_etnia_6",
    "prop_formalidad_hogar",
    "ln_ingpc_lag1",
    "cohort_te",
    "ingpc",
    "ipm_priv_count",
]


def _parquet_columns(path: Path) -> list[str]:
    if not path.exists():
        return []
    import pyarrow.parquet as pq

    return list(pq.read_schema(path).names)


def _sync_note(path: Path) -> str:
    if path.exists():
        return "disponible"
    return f"requiere sync ({SYNC_SCRIPT})"


def _hogar_row(variable: str, *, nota_cpv: str = "") -> dict[str, str]:
    meta = lookup_variable_metadata(variable)
    row = metadata_to_row(meta, variable=variable)
    constr = lookup_construction(variable)
    row["variables_insumo"] = constr.variables_insumo
    row["formula_construccion"] = constr.formula_construccion
    if nota_cpv:
        row["notas"] = f"{row['notas']} {nota_cpv}".strip()
    return row


def build_capa00_referencia() -> pd.DataFrame:
    rows = [
        {
            "capa": "0",
            "nombre": "ENEMDU cruda (INEC)",
            "ruta": str(RAW_DIR / "enemdu*"),
            "unidad": "persona / vivienda-hogar",
            "catalogo": "Catálogo oficial de variables INEC (externo al repo)",
            "notas": "Fuente primaria; no se versiona en git por tamaño.",
        },
        {
            "capa": "0",
            "nombre": "CPV 2022 crudo",
            "ruta": str(RAW_DIR / "cpv*"),
            "unidad": "hogar censal",
            "catalogo": "Documentación INEC Censo 2022",
            "notas": "Homologado en capa 2b.",
        },
        {
            "capa": "0",
            "nombre": "Bonos MDH",
            "ruta": str(RAW_DIR / "bonos"),
            "unidad": "beneficiario / hogar",
            "catalogo": "Metadatos MDH / INEC según archivo",
            "notas": "Escenarios de política (scripts 09–11).",
        },
    ]
    return pd.DataFrame(rows)


def build_capa01_microbases() -> pd.DataFrame:
    rows: list[dict[str, str]] = []
    specs = [
        ("personas", RUTA_ENEMDU_PERSONAS, _PERSONA_ROLES, "02_hogar_armonizado"),
        ("viviendas", RUTA_ENEMDU_VIVIENDAS, _VIVIENDA_ROLES, "02_hogar_armonizado"),
    ]
    for base, path, roles, dest in specs:
        cols = _parquet_columns(path)
        estado = _sync_note(path)
        if not cols:
            rows.append(
                {
                    "microbase": base,
                    "archivo": path.name,
                    "estado_archivo": estado,
                    "variable": "—",
                    "rol": "—",
                    "campo_enemdu": "—",
                    "capa_destino": dest,
                    "notas": f"Ejecute {SYNC_SCRIPT} para inventariar columnas.",
                }
            )
            continue
        for col in cols:
            rows.append(
                {
                    "microbase": base,
                    "archivo": path.name,
                    "estado_archivo": estado,
                    "variable": col,
                    "rol": roles.get(col, "otro"),
                    "campo_enemdu": col if col.startswith(("p", "vi", "condact", "empleo")) or col in {"area", "ingpc", "fexp"} else "",
                    "capa_destino": dest,
                    "notas": "Apilado 2021–2025; merge persona + vivienda → hogar.",
                }
            )
    return pd.DataFrame(rows)


def _build_capa_hogar(path: Path, *, capa_id: str, nota_extra: str = "") -> pd.DataFrame:
    cols = _parquet_columns(path)
    estado = _sync_note(path)
    registered = set(list_construction_variables())
    rows: list[dict[str, object]] = []

    if not cols:
        return pd.DataFrame(
            [
                {
                    "capa": capa_id,
                    "archivo": path.name,
                    "estado_archivo": estado,
                    "variable": "—",
                    "indicador": "—",
                    "notas": f"Ejecute {SYNC_SCRIPT}. Metadatos parciales en variable_metadata.py ({len(registered)} vars).",
                }
            ]
        )

    skip = {"id_hogar", "periodo", "ingpc", "ln_ingpc", "fexp", "split", "muestra"}
    skip |= M1_EXCLUDE | M2_EXCLUDE

    for i, var in enumerate(cols, start=1):
        if var in M1_META | M2_META:
            rows.append(
                {
                    "capa": capa_id,
                    "archivo": path.name,
                    "estado_archivo": estado,
                    "orden": i,
                    "variable": var,
                    "indicador": var,
                    "categoria": "Metadato",
                    "tipo_dato": "identificador / ponderación",
                    "variables_insumo": "",
                    "formula_construccion": "Columna de identificación, tiempo o diseño muestral.",
                    "campo_enemdu": "",
                    "compatible_cpv": "No aplica",
                    "notas": nota_extra,
                }
            )
            continue
        if var in skip or var.startswith("pobreza_") or var.startswith("ln_ingpc_lag"):
            continue
        try:
            base = _hogar_row(var, nota_cpv=nota_extra)
        except Exception:
            base = {
                "indicador": var,
                "variable_utilizada": var,
                "categoria": "Otro",
                "modulo": "—",
                "descripcion": f"Columna `{var}` en {path.name}.",
                "tipo_dato": "—",
                "fuente": "Derivado",
                "campo_enemdu": "",
                "variables_insumo": "",
                "formula_construccion": "",
                "compatible_cpv": "Parcial",
                "notas": nota_extra,
            }
        rows.append(
            {
                "capa": capa_id,
                "archivo": path.name,
                "estado_archivo": estado,
                "orden": i,
                "variable": var,
                "indicador": base.get("indicador", var),
                "categoria": base.get("categoria", ""),
                "modulo": base.get("modulo", ""),
                "descripcion": base.get("descripcion", ""),
                "tipo_dato": base.get("tipo_dato", ""),
                "variables_insumo": base.get("variables_insumo", ""),
                "formula_construccion": base.get("formula_construccion", ""),
                "campo_enemdu": base.get("campo_enemdu", enemdu_campo(var)),
                "compatible_cpv": base.get("compatible_cpv", ""),
                "notas": base.get("notas", nota_extra),
            }
        )
    return pd.DataFrame(rows)


def build_capa02_hogar_armonizado() -> pd.DataFrame:
    return _build_capa_hogar(
        RUTA_BASE_ENTRENAMIENTO,
        capa_id="2",
        nota_extra="Base ENEMDU armonizada ~520 mil hogares 2021–2025.",
    )


def build_capa02b_cpv_hogar() -> pd.DataFrame:
    return _build_capa_hogar(
        RUTA_CPV_HOGAR,
        capa_id="2b",
        nota_extra="Misma armonización; unidad hogar CPV 2022 para scoring M2.",
    )


def _agg_rule(variable: str) -> str:
    meta = lookup_variable_metadata(variable)
    if meta.tipo_dato.startswith("binario"):
        return _AGG_BINARIA
    return _AGG_CONTINUA


def build_capa03_pseudopanel() -> pd.DataFrame:
    cols = _parquet_columns(RUTA_PSEUDOPANEL)
    estado = _sync_note(RUTA_PSEUDOPANEL)
    rows: list[dict[str, str]] = []

    if not cols:
        return pd.DataFrame(
            [
                {
                    "capa": "3",
                    "archivo": RUTA_PSEUDOPANEL.name,
                    "estado_archivo": estado,
                    "variable_pseudopanel": "—",
                    "notas": f"Ejecute {SYNC_SCRIPT}.",
                }
            ]
        )

    meta_pp = PP_META | {"ln_ingpc", "ingpc", "id_cohorte", "quinque_label", "sexo", "cod_provincia"}
    for var in cols:
        if var in meta_pp or var.startswith("ln_ingpc_lag"):
            rol = "metadato / rezago" if var.startswith("ln_ingpc_lag") else "metadato / objetivo"
            rows.append(
                {
                    "capa": "3",
                    "archivo": RUTA_PSEUDOPANEL.name,
                    "estado_archivo": estado,
                    "variable_pseudopanel": var,
                    "variable_hogar_origen": "—",
                    "unidad": "cohorte × mes",
                    "regla_agregacion": "No agregada; identificador, objetivo o rezago mensual.",
                    "ponderacion": "n_hogares_poblacion (fexp agregado en celda)",
                    "rol": rol,
                }
            )
            continue
        rows.append(
            {
                "capa": "3",
                "archivo": RUTA_PSEUDOPANEL.name,
                "estado_archivo": estado,
                "variable_pseudopanel": var,
                "variable_hogar_origen": var,
                "unidad": "cohorte × mes",
                "regla_agregacion": _agg_rule(var),
                "ponderacion": "n_hogares_poblacion",
                "rol": "predictor estructural agregado",
            }
        )
    return pd.DataFrame(rows)


def build_capa03a_pseudopanel_anual() -> pd.DataFrame:
    rows = [
        {
            "capa": "3a",
            "variable": "id_cohorte",
            "tipo": "metadato",
            "regla": "Quinquenio nacimiento jefe × sexo × provincia.",
            "capa_origen": "3",
            "notas": "Definición cohorte Deaton.",
        },
        {
            "capa": "3a",
            "variable": "anio",
            "tipo": "metadato",
            "regla": "Año calendario; colapso de periodos mensuales.",
            "capa_origen": "3",
            "notas": _AGG_ANUAL,
        },
        {
            "capa": "3a",
            "variable": "n_hogares_muestra",
            "tipo": "ponderación",
            "regla": "Suma de n_hogares_muestra en cohorte × año.",
            "capa_origen": "3",
            "notas": "Peso M1 en entrenamiento (config_m1.WEIGHT).",
        },
        {
            "capa": "3a",
            "variable": "ln_ingpc",
            "tipo": "objetivo",
            "regla": "log(ingpc) del promedio anual de la cohorte.",
            "capa_origen": "3 → ingpc",
            "notas": "Target M1.",
        },
        {
            "capa": "3a",
            "variable": "ln_ingpc_lag1",
            "tipo": "dinámica",
            "regla": "shift(1) de ln_ingpc por id_cohorte.",
            "capa_origen": "3a",
            "notas": "Feature M1; excluye primera observación de cada cohorte.",
        },
        {
            "capa": "3a",
            "variable": "ln_ingpc_lag2",
            "tipo": "dinámica",
            "regla": "shift(2) de ln_ingpc por id_cohorte.",
            "capa_origen": "3a",
            "notas": "Feature M1.",
        },
        {
            "capa": "3a",
            "variable": "cohort_te",
            "tipo": "dinámica",
            "regla": "Media de ln(ingpc) por id_cohorte en train (FeatureBuilderM1).",
            "capa_origen": "3a",
            "notas": "Target encoding; no duplica provincia/sexo/quinquenio.",
        },
        {
            "capa": "3a",
            "variable": "(predictores estructurales)",
            "tipo": "predictor",
            "regla": _AGG_ANUAL,
            "capa_origen": "3",
            "notas": "Promedio/proporción ponderada de variables hogar en la celda.",
        },
    ]
    return pd.DataFrame(rows)


def build_capa04_seleccion_m1() -> pd.DataFrame:
    rows: list[dict[str, object]] = []
    for label, path in (("econométrica", RUTA_PRED_M1_ECON), ("ML relajado", RUTA_PRED_M1_ML)):
        if not path.exists():
            rows.append(
                {
                    "lista": label,
                    "archivo": path.name,
                    "estado": _sync_note(path),
                    "variable": "—",
                    "notas": f"Ejecute {SYNC_SCRIPT}.",
                }
            )
            continue
        df = pd.read_csv(path)
        for _, r in df.iterrows():
            rows.append(
                {
                    "lista": label,
                    "archivo": path.name,
                    "estado": "disponible",
                    "variable": r.get("variable", r.iloc[0]),
                    "correlacion_ln_ingpc": r.get("cor_ln_ingpc", r.get("correlacion", "")),
                    "correlacion_abs": r.get("abs_cor", ""),
                    "seleccionada": r.get("seleccionada", ""),
                    "criterio": r.get("criterio", label),
                    "notas": "Universo candidato pseudopanel anual; ver select_features.py.",
                }
            )
    return pd.DataFrame(rows)


def build_capa04_panel_m2() -> pd.DataFrame:
    cols = _parquet_columns(RUTA_PANEL_HOGAR)
    estado = _sync_note(RUTA_PANEL_HOGAR)
    if not cols:
        return pd.DataFrame([{"archivo": RUTA_PANEL_HOGAR.name, "estado": estado, "variable": "—"}])

    rows = []
    for i, var in enumerate(cols, start=1):
        meta = lookup_variable_metadata(var) if var not in M2_META else None
        rows.append(
            {
                "capa": "4-M2",
                "archivo": RUTA_PANEL_HOGAR.name,
                "estado_archivo": estado,
                "orden": i,
                "variable": var,
                "indicador": meta.indicador if meta else var,
                "categoria": meta.categoria if meta else ("Metadato" if var in M2_META else "Otro"),
                "unidad": "hogar × año",
                "en_modelo_m2": var in _load_m2_predictors_set(),
                "notas": "Panel ENEMDU para entrenamiento M2.",
            }
        )
    return pd.DataFrame(rows)


def _load_m2_predictors_set() -> set[str]:
    path = METRICS_DIR / "m2_resumen.json"
    if not path.exists():
        if RUTA_PRED_M2.exists():
            return set(pd.read_csv(RUTA_PRED_M2)["variable"].astype(str))
        return set()
    meta = json.loads(path.read_text(encoding="utf-8"))
    return set(meta.get("predictors") or [])


def build_capa05_modelo_m1() -> pd.DataFrame:
    from tesis_pobreza.catalogo_modelo import build_modelo_m1_sheet

    return build_modelo_m1_sheet()


def build_capa05_modelo_m2() -> pd.DataFrame:
    from tesis_pobreza.catalogo_modelo import build_modelo_m2_sheet

    return build_modelo_m2_sheet()


def build_trazabilidad() -> pd.DataFrame:
    rows: list[dict[str, str]] = []
    for var in _TRAZA_VARS:
        chain = _trace_variable(var)
        rows.extend(chain)
    return pd.DataFrame(rows)


_DUMMY_PARENTS = (
    "tipo_via", "tipo_vivienda", "tenencia_vivienda", "servicio_higienico",
    "jefe_etnia", "jefe_condact", "jefe_categoria_ocup",
)


def _is_dummy(var: str) -> tuple[str, str] | None:
    for parent in _DUMMY_PARENTS:
        prefix = f"{parent}_"
        if var.startswith(prefix):
            return parent, var[len(prefix):]
    return None


def _trace_variable(var: str) -> list[dict[str, str]]:
    """Cadena capa → capa para una variable representativa."""
    out: list[dict[str, str]] = []
    constr = lookup_construction(var)

    if var == "ingpc":
        out.append(_traza_row("2", "ingpc", "hogar × periodo", "ENEMDU ingreso per cápita", "3", "ingpc"))
        out.append(_traza_row("3", "ingpc", "cohorte × mes", _AGG_CONTINUA, "3a", "ingpc"))
        out.append(_traza_row("3a", "ln_ingpc", "cohorte × año", "log(ingpc)", "5-M1", "ln(ingpc)", es_objetivo="Sí"))
        return out

    if var in M1_DYNAMIC:
        out.append(_traza_row("3a", var, "cohorte × año", constr.formula_construccion, "5-M1", var, es_modelo="Sí"))
        return out

    dummy = _is_dummy(var)
    if dummy:
        parent, _code = dummy
        out.append(_traza_row("2", parent, "hogar", f"Código ENEMDU ({enemdu_campo(parent) or parent})", "3", parent, _AGG_CONTINUA))
        out.append(_traza_row("2", var, "hogar", constr.formula_construccion, "3", var, _AGG_BINARIA))
        out.append(_traza_row("3", var, "cohorte × mes", _AGG_BINARIA, "3a", var, _AGG_ANUAL))
        if var in _m1_selected_set():
            out.append(_traza_row("4", var, "lista selección", "Correlación ML", "5-M1", var, es_modelo="Sí"))
        out.append(_traza_row("2", parent, "hogar", "Código ordinal", "5-M2", parent, "Sin dummy", es_modelo="parcial"))
        return out

    out.append(
        _traza_row("2", var, "hogar × periodo", constr.formula_construccion, "3", var, _agg_rule(var))
    )
    out.append(_traza_row("3", var, "cohorte × mes", _agg_rule(var), "3a", var, _AGG_ANUAL))
    in_m1 = var in _m1_selected_set()
    in_m2 = var in _load_m2_predictors_set()
    if in_m1:
        out.append(_traza_row("4", var, "lista selección", "Correlación + colinealidad", "5-M1", var, es_modelo="Sí"))
    if in_m2:
        out.append(_traza_row("2", var, "hogar × año", "Panel M2", "5-M2", var, "Nivel hogar", es_modelo="Sí"))
    if not in_m1 and not in_m2:
        out.append(_traza_row("3a", var, "cohorte × año", "No incluida en modelos fijados", "—", "—", ""))
    return out


def _traza_row(
    capa: str,
    variable: str,
    unidad: str,
    transformacion: str,
    capa_destino: str,
    variable_destino: str,
    regla_destino: str = "",
    *,
    es_modelo: str = "",
    es_objetivo: str = "",
) -> dict[str, str]:
    return {
        "capa_origen": capa,
        "variable_origen": variable,
        "unidad_origen": unidad,
        "transformacion": transformacion,
        "capa_destino": capa_destino,
        "variable_destino": variable_destino,
        "regla_en_destino": regla_destino,
        "en_modelo_fijado": es_modelo,
        "es_objetivo": es_objetivo,
    }


def _m1_selected_set() -> set[str]:
    if not RUTA_PRED_M1_ML.exists():
        return set()
    df = pd.read_csv(RUTA_PRED_M1_ML)
    if "seleccionada" not in df.columns:
        return set(df["variable"].astype(str))
    return set(df.loc[df["seleccionada"] == True, "variable"].astype(str))  # noqa: E712


def build_indice_capas() -> pd.DataFrame:
    return pd.DataFrame(
        [
            {
                "hoja_excel": "00_referencia",
                "capa": "0",
                "archivo_datos": "data/raw/",
                "unidad": "—",
                "proposito": "Fuentes INEC y referencia externa",
            },
            {
                "hoja_excel": "01_microbases",
                "capa": "1",
                "archivo_datos": "01_enemdu_personas_*, 02_enemdu_viviendas_*",
                "unidad": "persona / vivienda",
                "proposito": "Microbases apiladas antes de armonizar",
            },
            {
                "hoja_excel": "02_hogar_armonizado",
                "capa": "2",
                "archivo_datos": "03_base_entrenamiento.parquet",
                "unidad": "hogar × periodo",
                "proposito": "Indicadores armonizados ENEMDU",
            },
            {
                "hoja_excel": "02b_cpv_hogar",
                "capa": "2b",
                "archivo_datos": "04_base_cpv_hogar.parquet",
                "unidad": "hogar CPV",
                "proposito": "Homologación censo para M2",
            },
            {
                "hoja_excel": "03_pseudopanel",
                "capa": "3",
                "archivo_datos": "11_pseudopanel_lags.parquet",
                "unidad": "cohorte × mes",
                "proposito": "Agregación cohorte con rezagos mensuales",
            },
            {
                "hoja_excel": "03a_pseudopanel_anual",
                "capa": "3a",
                "archivo_datos": "(derivado en aggregate.py)",
                "unidad": "cohorte × año",
                "proposito": "Colapso anual + lags interanuales + cohort_te",
            },
            {
                "hoja_excel": "04_seleccion_M1",
                "capa": "4",
                "archivo_datos": "09_predictores_M1.csv, 12_predictores_ml.csv",
                "unidad": "lista",
                "proposito": "Selección de predictoras M1",
            },
            {
                "hoja_excel": "04_panel_M2",
                "capa": "4-M2",
                "archivo_datos": "01_panel_hogar_enemdu.parquet",
                "unidad": "hogar × año",
                "proposito": "Panel de entrenamiento M2",
            },
            {
                "hoja_excel": "05_modelo_M1",
                "capa": "5-M1",
                "archivo_datos": "12_predictores_ml.csv + dinámicas",
                "unidad": "cohorte × año",
                "proposito": "43 features del XGBoost M1 fijado",
            },
            {
                "hoja_excel": "05_modelo_M2",
                "capa": "5-M2",
                "archivo_datos": "m2_resumen.json",
                "unidad": "hogar",
                "proposito": "58 predictores del XGBoost M2 fijado",
            },
            {
                "hoja_excel": "trazabilidad",
                "capa": "—",
                "archivo_datos": "—",
                "unidad": "—",
                "proposito": "Cadena capa → capa para variables clave",
            },
        ]
    )


def all_layer_sheets() -> dict[str, pd.DataFrame]:
    return {
        "indice_capas": build_indice_capas(),
        "00_referencia": build_capa00_referencia(),
        "01_microbases": build_capa01_microbases(),
        "02_hogar_armonizado": build_capa02_hogar_armonizado(),
        "02b_cpv_hogar": build_capa02b_cpv_hogar(),
        "03_pseudopanel": build_capa03_pseudopanel(),
        "03a_pseudopanel_anual": build_capa03a_pseudopanel_anual(),
        "04_seleccion_M1": build_capa04_seleccion_m1(),
        "04_panel_M2": build_capa04_panel_m2(),
        "05_modelo_M1": build_capa05_modelo_m1(),
        "05_modelo_M2": build_capa05_modelo_m2(),
        "trazabilidad": build_trazabilidad(),
    }
