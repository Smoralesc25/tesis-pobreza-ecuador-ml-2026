"""
Resumen consolidado de los modelos M1 y M2.

Genera, a partir de los JSON de artifacts/metrics:
- reports/RESUMEN_MODELOS.md   (documento legible para la tesis)
- reports/tables/resumen_modelos.xlsx (tablas de métricas, una hoja por bloque)

Convención de formatos del proyecto:
- parquet → bases grandes (paneles, predicciones a nivel hogar)
- xlsx    → tablas pequeñas (métricas, comparaciones, importancias)
"""
from __future__ import annotations

import json
import shutil
from datetime import datetime

import pandas as pd

from tesis_pobreza.paths import METRICS_DIR, REPORTS_DIR, TABLES_DIR

NOMBRES = {"random_forest": "Random Forest", "xgboost": "XGBoost"}


def _load_json(name: str) -> dict | None:
    path = METRICS_DIR / name
    if not path.exists():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


def _metrics_table(metricas_test: dict) -> pd.DataFrame:
    """Aplana {modelo: {log: {...}, usd: {...}, usd_smearing: {...}}} a una tabla."""
    rows = []
    for modelo, res in metricas_test.items():
        row = {"modelo": NOMBRES.get(modelo, modelo)}
        for scale in ("log", "usd", "usd_smearing"):
            if scale in res:
                for m in ("rmse", "mae", "r2"):
                    row[f"{m}_{scale}"] = res[scale][m]
        row["n_test"] = res["log"]["n"]
        rows.append(row)
    df = pd.DataFrame(rows)
    sort_col = "rmse_usd_smearing" if "rmse_usd_smearing" in df.columns else "rmse_log"
    return df.sort_values(sort_col).reset_index(drop=True)


def _md_table(df: pd.DataFrame, floatfmt: int = 4) -> str:
    show = df.copy()
    for c in show.columns:
        if show[c].dtype.kind == "f":
            show[c] = show[c].map(lambda v: f"{v:.{floatfmt}f}")
    header = "| " + " | ".join(show.columns) + " |"
    sep = "|" + "|".join("---" for _ in show.columns) + "|"
    body = "\n".join("| " + " | ".join(str(v) for v in r) + " |" for r in show.values)
    return "\n".join([header, sep, body])


def build_model_summary() -> None:
    """Construye RESUMEN_MODELOS.md y resumen_modelos.xlsx desde las métricas."""
    m1 = _load_json("m1_resumen.json")
    m2 = _load_json("m2_resumen.json")
    if m1 is None or m2 is None:
        raise FileNotFoundError(
            "Faltan m1_resumen.json / m2_resumen.json en artifacts/metrics. "
            "Ejecute primero scripts/02_train_m1.py y scripts/03_train_m2.py."
        )

    t_m1 = _metrics_table(m1["metricas_test"])
    t_m2 = _metrics_table(m2["metricas_test"])

    obs = m2["pobreza_test_obs"]
    pobreza = pd.DataFrame([
        {
            "retransformacion": key,
            "linea_pobreza_usd_mes_pc": m2["linea_pobreza_test_usd"],
            "tasa_pobreza_observada": obs,
            "tasa_pobreza_predicha": tasa,
            "brecha_pp": 100 * (tasa - obs),
        }
        for key, tasa in m2["pobreza_test_pred"].items()
    ])

    clasif_df = pd.DataFrame(
        [{"retransformacion": k, **v} for k, v in m2["clasificacion_pobreza_test"].items()]
    ).drop(columns=["n"], errors="ignore")

    robustez_path = TABLES_DIR / "m1_robustez.xlsx"
    robustez = celdas = None
    if robustez_path.exists():
        robustez = pd.read_excel(robustez_path, sheet_name="ventanas")
        celdas = pd.read_excel(robustez_path, sheet_name="celdas")

    ficha = pd.DataFrame([
        {
            "modelo": "M1 — Cohortes",
            "unidad": "cohorte × año (pseudopanel Deaton)",
            "datos": "ENEMDU 2021-2025 agregada a cohortes",
            "target": "ln(ingpc) promedio de la cohorte",
            "ponderacion": "n_hogares_muestra",
            "splits": "train 2021-23 · val 2024 · test 2025",
            "n_predictoras": m1["n_predictors"],
            "algoritmos": "Random Forest vs XGBoost",
            "modelo_elegido": NOMBRES.get(m1["mejor_modelo"], m1["mejor_modelo"]),
            "criterio": m1.get("criterio_seleccion", "menor RMSE test (log)"),
        },
        {
            "modelo": "M2 — Hogares",
            "unidad": "hogar",
            "datos": "ENEMDU 2021-2025 (panel hogar) → scoring CPV 2022",
            "target": "ln(ingpc) del hogar",
            "ponderacion": "fexp (factor de expansión)",
            "splits": f"train 2021-24 (n={m2['n_train']:,}) · test 2025 (n={m2['n_test']:,})",
            "n_predictoras": m2["n_predictors"],
            "algoritmos": "Random Forest vs XGBoost",
            "modelo_elegido": NOMBRES.get(m2["modelo_fijado"], m2["modelo_fijado"]),
            "criterio": m2.get("criterio_seleccion", "mayor R² test (log)"),
        },
    ])

    TABLES_DIR.mkdir(parents=True, exist_ok=True)
    xlsx_path = TABLES_DIR / "resumen_modelos.xlsx"
    with pd.ExcelWriter(xlsx_path, engine="openpyxl") as xw:
        ficha.to_excel(xw, sheet_name="ficha_modelos", index=False)
        t_m1.to_excel(xw, sheet_name="m1_metricas_test", index=False)
        t_m2.to_excel(xw, sheet_name="m2_metricas_test", index=False)
        pobreza.to_excel(xw, sheet_name="m2_pobreza_test", index=False)
        if clasif_df is not None:
            clasif_df.to_excel(xw, sheet_name="m2_clasificacion_pobreza", index=False)
        if robustez is not None:
            robustez.to_excel(xw, sheet_name="m1_robustez_ventanas", index=False)
            celdas.to_excel(xw, sheet_name="m1_diagnostico_celdas", index=False)

    # Copias de las métricas crudas para la tesis
    for name in ("m1_resumen.json", "m2_resumen.json"):
        shutil.copy2(METRICS_DIR / name, TABLES_DIR / name)
    for name in ("m1_comparacion_modelos.xlsx", "m2_comparacion_modelos.xlsx"):
        src = METRICS_DIR / name
        if src.exists():
            shutil.copy2(src, TABLES_DIR / name)

    best_m1 = NOMBRES.get(m1["mejor_modelo"], m1["mejor_modelo"])
    best_m2 = NOMBRES.get(m2["modelo_fijado"], m2["modelo_fijado"])
    s_m1 = m1.get("smearing_factors", {})
    s_m2 = m2.get("smearing_factors", {})
    smear_txt = ", ".join(
        f"{NOMBRES.get(k, k)} = {v:.4f}" for k, v in {**s_m1}.items()
    )
    smear_txt2 = ", ".join(
        f"{NOMBRES.get(k, k)} = {v:.4f}" for k, v in {**s_m2}.items()
    )
    md = f"""# Resumen de modelos — M1 (cohortes) y M2 (hogares)

**Actualizado:** {datetime.now():%Y-%m-%d %H:%M}

Ambos modelos se entrenan **siempre sobre el logaritmo del ingreso per cápita**
(`ln_ingpc`), para controlar la asimetría de la distribución del ingreso, y se
evalúan fuera de muestra en el año **2025** (validación temporal, nunca
aleatoria). Las métricas se reportan en **tres escalas**:

- **log**: sobre `ln(ingpc)` — la escala en la que se entrena el modelo.
- **usd**: sobre el ingreso real en **USD/mes per cápita**, con la
  retransformación ingenua `exp(pred)`.
- **usd_smearing**: igual que "usd" pero corrigiendo el sesgo de
  retransformación con el **factor de Duan (1983)**, estimado con residuos de
  validación 2024 (por Jensen, `exp(pred_log)` subestima la media del ingreso).

Factores de Duan — M1: {smear_txt}. M2: {smear_txt2}.

Todas las métricas son ponderadas (M1: `n_hogares_muestra`; M2: `fexp`).

---

## Ficha comparativa

| | M1 — Cohortes | M2 — Hogares |
|---|---|---|
| Unidad de análisis | cohorte × año (pseudopanel Deaton) | hogar |
| Datos | ENEMDU 2021-2025 agregada a cohortes | ENEMDU 2021-2025 → scoring CPV 2022 |
| Target | ln(ingpc) promedio de cohorte | ln(ingpc) del hogar |
| Ponderación | n_hogares_muestra | fexp |
| Splits | train 2021-23 · val 2024 · test 2025 | train 2021-24 (n={m2['n_train']:,}) · test 2025 (n={m2['n_test']:,}) |
| Nº predictoras | {m1['n_predictors']} | {m2['n_predictors']} |
| Algoritmos comparados | Random Forest, XGBoost | Random Forest, XGBoost |
| **Modelo elegido** | **{best_m1}** | **{best_m2}** |
| Criterio de selección | {m1.get('criterio_seleccion', 'menor RMSE test (log)')} | {m2.get('criterio_seleccion', 'mayor R² test (log)')} |

---

## M1 — Métricas en test 2025

{_md_table(t_m1)}

## M2 — Métricas en test 2025

{_md_table(t_m2)}

## M2 — Pobreza en test 2025 (modelo fijado: {best_m2})

{_md_table(pobreza)}

La línea de pobreza está calibrada para reproducir la tasa observada de la
ENEMDU en test (clasificación `ingpc < línea`, ponderada con `fexp`). Se
reportan dos retransformaciones: `naive` (exp de la predicción) y `smearing`
(exp × factor de Duan). Duan corrige la *media* del ingreso, pero como la
predicción comprime la distribución (regresión a la media), elevar todos los
ingresos tiende a subestimar la tasa de pobreza; por eso conviene reportar
ambas y discutirlo en la tesis.
"""
    if clasif_df is not None:
        md += f"""
### Clasificación de pobreza a nivel hogar (ponderada por fexp)

{_md_table(clasif_df)}

La tasa agregada puede coincidir aunque se clasifiquen mal hogares
individuales; precisión y recall miden la calidad de la focalización.
"""
    if robustez is not None:
        md += f"""
---

## M1 — Robustez del pseudopanel

### Validación rolling-origin (entrenar hasta T-1, predecir T)

{_md_table(robustez)}

Si el desempeño es estable en varios años de test, el resultado no depende de
un solo corte temporal — evidencia de que el pseudopanel ENEMDU generaliza.

### Diagnóstico de celdas cohorte × año

{_md_table(celdas, floatfmt=1)}

La agregación anual controla el error de muestreo de las medias de cohorte
(Deaton 1985): la gran mayoría de celdas supera los 30 hogares.
"""
    md += """
---

## Archivos generados

| Archivo | Contenido | Formato |
|---|---|---|
| `reports/tables/resumen_modelos.xlsx` | Este resumen en tablas | xlsx (pequeño) |
| `artifacts/metrics/m1_comparacion_modelos.xlsx` | M1 por split (fit/val/full/test) | xlsx |
| `artifacts/metrics/m2_comparacion_modelos.xlsx` | M2 comparación en test | xlsx |
| `artifacts/models/m1/<modelo>/predicciones_test.xlsx` | Predicciones M1 (~800 filas) | xlsx |
| `artifacts/models/m2/predicciones_test.parquet` | Predicciones M2 (~100 mil filas) | parquet (grande) |
| `reports/tables/m1_robustez.xlsx` | Rolling-origin + diagnóstico de celdas | xlsx |
| `reports/tables/m1_tuning.xlsx` | Búsqueda de hiperparámetros (val 2024) | xlsx |
"""
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    (REPORTS_DIR / "RESUMEN_MODELOS.md").write_text(md, encoding="utf-8")
    print(f"Resumen escrito en {REPORTS_DIR / 'RESUMEN_MODELOS.md'}")
    print(f"Tablas en {xlsx_path}")
