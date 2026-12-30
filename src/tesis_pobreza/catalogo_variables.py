"""
Catálogo de variables de los modelos M1 y M2 fijados (XGBoost).

Vista parcial de la capa 5; el documento maestro es catalogos_por_capa.xlsx.
"""
from __future__ import annotations

import json

import pandas as pd

from tesis_pobreza.catalogo_capas import get_capa5_sheets
from tesis_pobreza.catalogo_modelo import (
    MODELO_FIJADO,
    load_m1_structural_predictors,
    load_m2_predictors,
)
from tesis_pobreza.paths import METRICS_DIR, PROJECT_ROOT, RUTA_PRED_M1_ML, TABLES_DIR

OUTPUT_XLSX = TABLES_DIR / "diccionario_indicadores_m1_m2.xlsx"


def _format_workbook(path: Path) -> None:
    from openpyxl import load_workbook
    from openpyxl.utils import get_column_letter

    wb = load_workbook(path)
    for ws in wb.worksheets:
        ws.freeze_panes = "A2"
        for col_cells in ws.columns:
            letter = get_column_letter(col_cells[0].column)
            max_len = max(len(str(cell.value or "")) for cell in col_cells)
            ws.column_dimensions[letter].width = min(max(max_len + 2, 10), 55)
    wb.save(path)


def build_catalogo_variables() -> Path:
    """Genera diccionario_indicadores_m1_m2.xlsx (capa 5 — modelos M1/M2)."""
    m1_resumen = json.loads((METRICS_DIR / "m1_resumen.json").read_text(encoding="utf-8"))
    m2_resumen = json.loads((METRICS_DIR / "m2_resumen.json").read_text(encoding="utf-8"))

    m1_struct = load_m1_structural_predictors()
    m2_vars = load_m2_predictors()
    df_m1, df_m2 = get_capa5_sheets()
    df_all = pd.concat([df_m1, df_m2], ignore_index=True)

    resumen = pd.DataFrame(
        [
            {
                "modelo": "M1 — Cohortes (pseudopanel Deaton)",
                "modelo_fijado": MODELO_FIJADO,
                "unidad_analisis": "cohorte × año",
                "n_variables_modelo": len(m1_struct) + 3,
                "documento_maestro": "reports/tables/catalogos_por_capa.xlsx → 05_modelo_M1",
                "fuente_lista": str(RUTA_PRED_M1_ML.relative_to(PROJECT_ROOT)),
                "criterio_seleccion_modelo": m1_resumen.get("criterio_seleccion", ""),
            },
            {
                "modelo": "M2 — Hogares (ENEMDU → CPV 2022)",
                "modelo_fijado": MODELO_FIJADO,
                "unidad_analisis": "hogar × año",
                "n_variables_modelo": len(m2_vars),
                "documento_maestro": "reports/tables/catalogos_por_capa.xlsx → 05_modelo_M2",
                "fuente_lista": "artifacts/metrics/m2_resumen.json → predictors",
                "criterio_seleccion_modelo": m2_resumen.get("criterio_seleccion", ""),
            },
        ]
    )

    TABLES_DIR.mkdir(parents=True, exist_ok=True)
    with pd.ExcelWriter(OUTPUT_XLSX, engine="openpyxl") as xw:
        resumen.to_excel(xw, sheet_name="resumen", index=False)
        df_m1.to_excel(xw, sheet_name="M1", index=False)
        df_m2.to_excel(xw, sheet_name="M2", index=False)
        df_all.to_excel(xw, sheet_name="catalogo_completo", index=False)

    _format_workbook(OUTPUT_XLSX)
    print(f"Catálogo capa 5 exportado: {OUTPUT_XLSX}")
    print(f"  Documento maestro: reports/tables/catalogos_por_capa.xlsx")
    return OUTPUT_XLSX


if __name__ == "__main__":
    build_catalogo_variables()
