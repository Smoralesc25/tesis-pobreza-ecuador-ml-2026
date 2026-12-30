"""
Excel de indicadores con descripción detallada de construcción y ENEMDU.

Columnas: indicador, variable_utilizada, descripcion.
"""
from __future__ import annotations

from pathlib import Path

import pandas as pd

from tesis_pobreza.catalogo_modelo import load_m1_structural_predictors, load_m2_predictors
from tesis_pobreza.data.catalog_layers import build_capa02_hogar_armonizado, _parquet_columns
from tesis_pobreza.data.descripcion_indicador import preview_rows
from tesis_pobreza.data.variable_metadata import M1_DYNAMIC
from tesis_pobreza.paths import RUTA_BASE_ENTRENAMIENTO, TABLES_DIR

OUTPUT_XLSX = TABLES_DIR / "diccionario_indicadores_construccion.xlsx"
EJEMPLO_VARS = ["nbi_total", "estado_pared", "tipo_via_3"]


def _format_workbook(path: Path) -> None:
    from openpyxl import load_workbook
    from openpyxl.utils import get_column_letter

    wb = load_workbook(path)
    for ws in wb.worksheets:
        ws.freeze_panes = "A2"
        for col_cells in ws.columns:
            letter = get_column_letter(col_cells[0].column)
            max_len = max(len(str(cell.value or "")) for cell in col_cells)
            width = 120 if letter == "C" else min(max(max_len + 2, 12), 50)
            ws.column_dimensions[letter].width = width
    wb.save(path)


def _model_sets() -> tuple[set[str], set[str]]:
    m1 = set(load_m1_structural_predictors()) | set(M1_DYNAMIC)
    m2 = set(load_m2_predictors())
    return m1, m2


def _sheet_for_variables(
    variables: list[str],
    *,
    m1: set[str],
    m2: set[str],
) -> pd.DataFrame:
    rows = preview_rows(variables, m1_vars=m1, m2_vars=m2)
    return pd.DataFrame(rows)[["indicador", "variable_utilizada", "descripcion"]]


def _hogar_armonizado_variables() -> list[str]:
    df = build_capa02_hogar_armonizado()
    if "variable" in df.columns and len(df) > 1:
        return df["variable"].astype(str).tolist()
    return _parquet_columns(RUTA_BASE_ENTRENAMIENTO)


def build_diccionario_construccion() -> Path:
    """Genera diccionario_indicadores_construccion.xlsx."""
    m1_set, m2_set = _model_sets()
    hogar_vars = _hogar_armonizado_variables()
    m1_list = load_m1_structural_predictors() + list(M1_DYNAMIC)
    m2_list = load_m2_predictors()

    df_ejemplo = _sheet_for_variables(EJEMPLO_VARS, m1=m1_set, m2=m2_set)
    df_hogar = _sheet_for_variables(hogar_vars, m1=m1_set, m2=m2_set)
    df_m1 = _sheet_for_variables(m1_list, m1=m1_set, m2=m2_set)
    df_m2 = _sheet_for_variables(m2_list, m1=m1_set, m2=m2_set)

    TABLES_DIR.mkdir(parents=True, exist_ok=True)
    with pd.ExcelWriter(OUTPUT_XLSX, engine="openpyxl") as xw:
        df_ejemplo.to_excel(xw, sheet_name="ejemplo", index=False)
        df_hogar.to_excel(xw, sheet_name="hogar_armonizado", index=False)
        df_m1.to_excel(xw, sheet_name="modelo_M1", index=False)
        df_m2.to_excel(xw, sheet_name="modelo_M2", index=False)

    _format_workbook(OUTPUT_XLSX)
    print(f"Diccionario construcción: {OUTPUT_XLSX}")
    print(f"  hogar_armonizado: {len(df_hogar)} | M1: {len(df_m1)} | M2: {len(df_m2)}")
    return OUTPUT_XLSX
