"""Codebooks de variables finales en modelos M1 y M2 fijados."""
from __future__ import annotations

import json

import pandas as pd

from tesis_pobreza.data.variable_construction import lookup_construction
from tesis_pobreza.data.variable_metadata import (
    M1_DYNAMIC,
    codificacion_m2,
    lookup_variable_metadata,
    metadata_to_row,
)
from tesis_pobreza.paths import METRICS_DIR, RUTA_PRED_M1_ML

MODELO_FIJADO = "XGBoost"

_M1_AGG_CONTINUA = (
    "Promedio ponderado en la celda cohorte × año: sum(x_i × fexp_i) / sum(fexp_i)."
)
_M1_AGG_BINARIA = (
    "Proporción ponderada en la celda: sum(x_i × fexp_i) / sum(fexp_i), rango [0, 1]."
)
_M1_AGG_DINAMICA = "Rezago anual o target encoding de la celda cohorte × año."

MODEL_SHEET_COLUMNS = [
    "orden",
    "indicador",
    "variable_utilizada",
    "variables_insumo",
    "formula_construccion",
    "categoria",
    "modulo",
    "descripcion",
    "tipo_dato",
    "fuente",
    "campo_enemdu",
    "variable_origen",
    "codigo_categoria",
    "codificacion_en_modelo",
    "construccion_nivel_hogar",
    "compatible_cpv",
    "rol_en_modelo",
    "agregacion_m1",
    "interpretacion_m1",
    "correlacion_abs_ln_ingpc",
    "criterio_seleccion",
    "modelo",
    "modelo_fijado",
    "notas",
]


def load_m1_structural_predictors() -> list[str]:
    if not RUTA_PRED_M1_ML.exists():
        raise FileNotFoundError(
            f"No se encontró {RUTA_PRED_M1_ML}. "
            "Ejecute scripts/01_sync_processed.py para traer 12_predictores_ml.csv al repo."
        )
    df = pd.read_csv(RUTA_PRED_M1_ML)
    if "seleccionada" not in df.columns:
        raise ValueError(f"{RUTA_PRED_M1_ML} debe incluir columna 'seleccionada'.")
    cols = df.loc[df["seleccionada"] == True, "variable"].tolist()  # noqa: E712
    if not cols:
        raise ValueError(f"Ninguna variable con seleccionada=True en {RUTA_PRED_M1_ML}.")
    return cols


def load_m1_selection_stats() -> dict[str, dict[str, object]]:
    df = pd.read_csv(RUTA_PRED_M1_ML)
    out: dict[str, dict[str, object]] = {}
    for _, row in df.iterrows():
        var = str(row["variable"])
        out[var] = {
            "correlacion_abs_ln_ingpc": round(float(row["abs_cor"]), 4),
            "criterio_seleccion": str(row.get("criterio", "")),
        }
    return out


def load_m2_predictors() -> list[str]:
    path = METRICS_DIR / "m2_resumen.json"
    if not path.exists():
        raise FileNotFoundError(f"Falta {path}. Ejecute scripts/03_train_m2.py.")
    meta = json.loads(path.read_text(encoding="utf-8"))
    preds = meta.get("predictors") or []
    if not preds:
        raise ValueError("m2_resumen.json no contiene la lista 'predictors'.")
    return preds


def _codificacion_m1(variable: str, meta_row: dict[str, str]) -> str:
    if variable in M1_DYNAMIC:
        return "Dinámica de la celda (rezago o target encoding)"
    if meta_row.get("tipo_dato", "").startswith("binario"):
        return "Dummy k−1 agregada como proporción cohorte × año"
    return "Promedio/proporción ponderada (fexp) en cohorte × año"


def _agregacion_m1(variable: str, meta_row: dict[str, str]) -> str:
    if variable in M1_DYNAMIC:
        return _M1_AGG_DINAMICA
    if meta_row.get("tipo_dato", "").startswith("binario"):
        return _M1_AGG_BINARIA
    return _M1_AGG_CONTINUA


def _interpretacion_m1(variable: str, meta_row: dict[str, str]) -> str:
    if variable in M1_DYNAMIC:
        return meta_row["descripcion"]
    if meta_row.get("tipo_dato", "").startswith("binario"):
        return (
            f"Proporción de hogares de la cohorte con `{variable}` = 1 "
            f"(promedio de la dummy a nivel hogar)."
        )
    return (
        f"Promedio de `{meta_row['indicador']}` entre los hogares de la cohorte en el año."
    )


def build_model_sheet(
    variables: list[str],
    *,
    modelo: str,
    m1_mode: bool = False,
    m1_stats: dict[str, dict[str, object]] | None = None,
) -> pd.DataFrame:
    rows: list[dict[str, object]] = []
    for i, var in enumerate(variables, start=1):
        meta = lookup_variable_metadata(var)
        row = metadata_to_row(meta, variable=var)
        constr = lookup_construction(var)
        row["variables_insumo"] = constr.variables_insumo
        row["formula_construccion"] = constr.formula_construccion
        row["modelo"] = modelo
        row["orden"] = i
        row["modelo_fijado"] = MODELO_FIJADO
        row["rol_en_modelo"] = {
            "ln_ingpc_lag1": "Rezago de ingreso (t−1)",
            "ln_ingpc_lag2": "Rezago de ingreso (t−2)",
            "cohort_te": "Target encoding de cohorte",
        }.get(var, "Predictor estructural")
        row["codificacion_en_modelo"] = (
            _codificacion_m1(var, row) if m1_mode else codificacion_m2(var)
        )
        if m1_mode:
            row["agregacion_m1"] = _agregacion_m1(var, row)
            row["interpretacion_m1"] = _interpretacion_m1(var, row)
            stats = (m1_stats or {}).get(var, {})
            row["correlacion_abs_ln_ingpc"] = stats.get("correlacion_abs_ln_ingpc", "")
            row["criterio_seleccion"] = stats.get("criterio_seleccion", "")
        else:
            row["agregacion_m1"] = ""
            row["interpretacion_m1"] = ""
            row["correlacion_abs_ln_ingpc"] = ""
            row["criterio_seleccion"] = ""
        rows.append(row)
    return pd.DataFrame(rows)[MODEL_SHEET_COLUMNS]


def build_modelo_m1_sheet() -> pd.DataFrame:
    m1_struct = load_m1_structural_predictors()
    m1_stats = load_m1_selection_stats()
    features = m1_struct + list(M1_DYNAMIC)
    return build_model_sheet(features, modelo="M1", m1_mode=True, m1_stats=m1_stats)


def build_modelo_m2_sheet() -> pd.DataFrame:
    return build_model_sheet(load_m2_predictors(), modelo="M2", m1_mode=False)
