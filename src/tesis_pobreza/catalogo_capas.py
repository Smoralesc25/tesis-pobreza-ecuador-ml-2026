"""
Generador de catálogos por capa + guía Word.

Solo escribe en reports/tables/ y reports/GUIA_CATALOGOS.docx.
"""
from __future__ import annotations

from pathlib import Path

import pandas as pd

from tesis_pobreza.catalogo_modelo import build_modelo_m1_sheet, build_modelo_m2_sheet
from tesis_pobreza.data.catalog_layers import all_layer_sheets, build_indice_capas
from tesis_pobreza.paths import PROJECT_ROOT, REPORTS_DIR, TABLES_DIR

OUTPUT_XLSX = TABLES_DIR / "catalogos_por_capa.xlsx"
OUTPUT_DOCX = REPORTS_DIR / "GUIA_CATALOGOS.docx"
REGEN_CMD = "python scripts/22_catalogos_por_capa.py"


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


def build_catalogos_por_capa() -> Path:
    """Genera catalogos_por_capa.xlsx con una hoja por capa."""
    sheets = all_layer_sheets()
    TABLES_DIR.mkdir(parents=True, exist_ok=True)
    with pd.ExcelWriter(OUTPUT_XLSX, engine="openpyxl") as xw:
        for name, df in sheets.items():
            sheet = name[:31]
            df.to_excel(xw, sheet_name=sheet, index=False)
    _format_workbook(OUTPUT_XLSX)
    print(f"Catálogos por capa: {OUTPUT_XLSX}")
    for name, df in sheets.items():
        print(f"  {name}: {len(df)} filas")
    return OUTPUT_XLSX


def build_guia_catalogos_word() -> Path:
    """Genera reports/GUIA_CATALOGOS.docx explicando cada capa."""
    from docx import Document
    from docx.enum.text import WD_PARAGRAPH_ALIGNMENT
    from docx.shared import Pt

    doc = Document()
    style = doc.styles["Normal"]
    style.font.name = "Calibri"
    style.font.size = Pt(11)

    doc.add_heading("Guía de catálogos de variables por capa", 0)
    doc.add_paragraph(
        "Este documento describe el sistema de codebooks del proyecto de tesis "
        "(estimación de ingreso y pobreza con ENEMDU 2021–2025 y CPV 2022). "
        "Cada capa del pipeline de datos tiene su propio diccionario en el archivo "
        f"Excel {OUTPUT_XLSX.relative_to(PROJECT_ROOT)}."
    )

    doc.add_heading("1. Resumen del pipeline", 1)
    doc.add_paragraph(
        "Los microdatos ENEMDU se apilan (capa 1), se armonizan a indicadores comparables "
        "entre olas y con el censo (capa 2), y alimentan dos líneas: el pseudopanel de "
        "cohortes para el modelo M1 (capas 3–3a–5-M1) y el panel de hogares para el "
        "modelo M2 y el scoring censal (capas 4-M2–5-M2 y 2b)."
    )

    doc.add_heading("2. Índice de capas y hojas Excel", 1)
    indice = build_indice_capas()
    table = doc.add_table(rows=1, cols=4)
    table.style = "Table Grid"
    hdr = table.rows[0].cells
    for i, label in enumerate(["Hoja Excel", "Capa", "Archivo de datos", "Propósito"]):
        hdr[i].text = label
    for _, row in indice.iterrows():
        cells = table.add_row().cells
        cells[0].text = str(row["hoja_excel"])
        cells[1].text = str(row["capa"])
        cells[2].text = str(row["archivo_datos"])
        cells[3].text = str(row["proposito"])

    capas_texto = [
        (
            "Capa 0 — Referencia ENEMDU/CPV",
            "La hoja 00_referencia indica que el catálogo oficial de preguntas y códigos "
            "pertenece al INEC. El repo no duplica ese documento; documenta rutas en data/raw/.",
        ),
        (
            "Capa 1 — Microbases apiladas",
            "01_microbases inventaria columnas de persona y vivienda antes de la armonización. "
            "Las llaves id_hogar y periodo permiten el merge hacia hogar.",
        ),
        (
            "Capa 2 — Hogar armonizado",
            "02_hogar_armonizado es el codebook central: indicador, variable, insumos de "
            "construcción (variables_insumo), fórmula y campo ENEMDU. Unidad: hogar × periodo.",
        ),
        (
            "Capa 2b — CPV armonizado",
            "02b_cpv_hogar repite la lógica de indicadores sobre el censo 2022 para el scoring M2.",
        ),
        (
            "Capa 3 — Pseudopanel mensual",
            "03_pseudopanel documenta cómo cada variable hogar se agrega a cohorte × mes "
            "(promedio o proporción ponderada por n_hogares_poblacion).",
        ),
        (
            "Capa 3a — Pseudopanel anual",
            "03a_pseudopanel_anual explica el colapso mes→año, los rezagos ln_ingpc_lag1/2 "
            "y el target encoding cohort_te usados solo en M1.",
        ),
        (
            "Capa 4 — Selección M1 y panel M2",
            "04_seleccion_M1 registra las listas econométrica y ML (correlación, criterio). "
            "04_panel_M2 inventaria el panel hogar × año.",
        ),
        (
            "Capa 5 — Modelos fijados",
            "05_modelo_M1 (43 features) y 05_modelo_M2 (58 predictores) documentan las "
            "variables que entran al XGBoost fijado, incluyendo codificación en modelo.",
        ),
        (
            "Trazabilidad",
            "La hoja trazabilidad sigue variables clave (p. ej. nbi_total, tipo_via vs tipo_via_3) "
            "capa por capa hasta el modelo.",
        ),
    ]
    doc.add_heading("3. Lectura por capa", 1)
    for titulo, texto in capas_texto:
        doc.add_heading(titulo, 2)
        doc.add_paragraph(texto)

    doc.add_heading("4. Ejemplo: nbi_total", 1)
    doc.add_paragraph(
        "En capa 2, nbi_total es la suma de privaciones NBI a nivel hogar; sus insumos "
        "inmediatos son nbi_priv_servicios, deficit_total, hacinamiento_critico y "
        "hogar_priv_educacion (ver variables_insumo en 02_hogar_armonizado). "
        "En capa 3, la misma variable es el promedio/proporción ponderada de esos "
        "indicadores en la celda cohorte × mes. En capa 3a se colapsa al año. "
        "En capa 5-M1 entra como predictor si fue seleccionada en 12_predictores_ml.csv."
    )

    doc.add_heading("5. Diferencia M1 vs M2 en variables nominales", 1)
    doc.add_paragraph(
        "M1 suele usar dummies agregadas (p. ej. tipo_via_3 = proporción de hogares con "
        "tipo_via = 3 en la cohorte). M2 usa el código ordinal crudo (tipo_via) sin "
        "expandir dummies, porque el mismo esquema debe aplicarse al CPV 2022."
    )

    doc.add_heading("6. Regeneración", 1)
    p = doc.add_paragraph("Desde la raíz del repo ejecute:")
    p.add_run(f"\n{REGEN_CMD}").bold = True
    doc.add_paragraph(
        "Requisitos: data/processed/ sincronizado (scripts/01_sync_processed.py) para "
        "inventarios completos de columnas; metadatos en src/tesis_pobreza/data/."
    )

    doc.add_heading("7. Limitaciones", 1)
    doc.add_paragraph(
        "La armonización histórica completa (NBI/IPM oficiales) se construyó en el pipeline R "
        "del proyecto de titulación. En este repo, las reglas de construcción documentadas "
        "provienen de enemdu2026_lite.py, variable_metadata.py y variable_construction.py. "
        "El catálogo único diccionario_indicadores_m1_m2.xlsx corresponde a la capa 5; "
        "catalogos_por_capa.xlsx es el documento maestro por capas."
    )

    doc.add_paragraph("")
    footer = doc.add_paragraph(f"Generado automáticamente — {PROJECT_ROOT.name}")
    footer.alignment = WD_PARAGRAPH_ALIGNMENT.CENTER

    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    doc.save(OUTPUT_DOCX)
    print(f"Guía Word: {OUTPUT_DOCX}")
    return OUTPUT_DOCX


def build_all_catalogos() -> dict[str, Path]:
    xlsx = build_catalogos_por_capa()
    docx = build_guia_catalogos_word()
    return {"xlsx": xlsx, "docx": docx}


def get_capa5_sheets() -> tuple[pd.DataFrame, pd.DataFrame]:
    """Hojas M1/M2 para compatibilidad con script 21."""
    return build_modelo_m1_sheet(), build_modelo_m2_sheet()
