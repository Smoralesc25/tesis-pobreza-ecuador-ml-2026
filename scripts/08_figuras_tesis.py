"""
Figuras nuevas para la tesis, generadas desde los artefactos del repo.

Salida: docs/tesis/figuras/ (prefijo rep_ para distinguirlas de las históricas).
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import matplotlib

# Como script se usa el backend Agg (no abre ventanas).
# Línea por línea en la consola de Positron se conserva el backend interactivo,
# para poder ver y ajustar las figuras en el panel Plots.
EN_SCRIPT = "__file__" in globals()
if EN_SCRIPT:
    matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

# %% Rutas del proyecto
if EN_SCRIPT:
    ROOT = Path(__file__).resolve().parents[1]
else:
    # En la consola se parte del directorio de trabajo: scripts/ o la raíz.
    _cwd = Path.cwd().resolve()
    ROOT = _cwd.parent if _cwd.name == "scripts" else _cwd

sys.path.insert(0, str(ROOT / "src"))

FIG_DIR = ROOT / "docs" / "tesis" / "figuras"
FIG_DIR.mkdir(parents=True, exist_ok=True)

METRICS = ROOT / "artifacts" / "metrics"
MODELS = ROOT / "artifacts" / "models"
TABLES = ROOT / "reports" / "tables"

# %% Estilo y colores
plt.rcParams.update({
    "figure.dpi": 150,
    "font.size": 10,
    "axes.spines.top": False,
    "axes.spines.right": False,
    # Espacio entre el título y el área de datos: da margen para recortar el
    # título al incrustar la figura sin perder información del gráfico.
    "axes.titlepad": 24,
})

AZUL = "#2c6fbb"
NARANJA = "#e8842c"
GRIS = "#7f8c8d"
VERDE = "#2e8b57"


# %% Utilidades
def _save(fig, name: str):
    fig.tight_layout()
    fig.savefig(FIG_DIR / name, bbox_inches="tight")
    if EN_SCRIPT:
        plt.close(fig)
    else:
        # En la consola se muestra la figura para poder revisarla y ajustarla.
        plt.show()
    print(f"[fig] {name}")
    return fig


# %% M1: observado vs. predicho
def fig_m1_obs_pred():
    m1 = json.loads((METRICS / "m1_resumen.json").read_text(encoding="utf-8"))
    best = m1["mejor_modelo"]
    pred = pd.read_excel(MODELS / "m1" / best / "predicciones_test.xlsx")
    r2 = m1["metricas_test"][best]["log"]["r2"]

    fig, ax = plt.subplots(figsize=(5.5, 5))
    ax.scatter(pred["ln_ingpc"], pred["y_pred"], s=12, alpha=0.45, color=AZUL, edgecolors="none")
    lims = [
        min(pred["ln_ingpc"].min(), pred["y_pred"].min()),
        max(pred["ln_ingpc"].max(), pred["y_pred"].max()),
    ]
    ax.plot(lims, lims, color=GRIS, lw=1, ls="--", label="Predicción perfecta")
    ax.set_xlabel("ln(ingreso per cápita) observado — cohortes 2025")
    ax.set_ylabel("ln(ingreso per cápita) predicho")
    ax.set_title(f"M1 · Observado vs. predicho en 2025 (R² = {r2:.3f})")
    ax.legend(frameon=False)
    return _save(fig, "rep_m1_obs_pred.png")


# %% M1: robustez rolling-origin
def fig_m1_robustez():
    rob = pd.read_excel(TABLES / "m1_robustez.xlsx", sheet_name="ventanas")
    fig, ax = plt.subplots(figsize=(6.5, 4))
    for modelo, color, label in (
        ("random_forest", AZUL, "Random Forest"),
        ("xgboost", NARANJA, "XGBoost"),
    ):
        sub = rob[rob["modelo"] == modelo]
        ax.plot(sub["anio_test"], sub["r2_log"], marker="o", color=color, label=label)
        for _, r in sub.iterrows():
            ax.annotate(f"{r['r2_log']:.2f}", (r["anio_test"], r["r2_log"]),
                        textcoords="offset points", xytext=(0, 8), ha="center", fontsize=8)
    ax.set_xticks(sorted(rob["anio_test"].unique()))
    ax.set_ylim(0.5, 1.0)
    ax.set_xlabel("Año de prueba (entrenando solo con años anteriores)")
    ax.set_ylabel("R² fuera de muestra (escala log)")
    ax.legend(frameon=False)
    return _save(fig, "rep_m1_robustez.png")


# %% M1: tamaño de las celdas
def fig_m1_celdas():
    celdas = pd.read_excel(TABLES / "m1_robustez.xlsx", sheet_name="celdas")
    fig, ax1 = plt.subplots(figsize=(6.5, 4))
    x = celdas["anio"].astype(int)
    ax1.bar(x, celdas["hogares_mediana"], color=AZUL, alpha=0.75, label="Mediana de hogares por celda")
    ax1.set_ylabel("Hogares por celda (mediana)", color=AZUL)
    ax1.set_xlabel("Año")
    ax2 = ax1.twinx()
    ax2.plot(x, celdas["pct_celdas_30_o_mas"], color=NARANJA, marker="o",
             label="% de celdas con ≥ 30 hogares")
    ax2.set_ylabel("% de celdas con ≥ 30 hogares", color=NARANJA)
    ax2.set_ylim(0, 100)
    ax2.spines["right"].set_visible(True)
    ax1.set_title("M1 · Tamaño muestral de las celdas cohorte × año")
    return _save(fig, "rep_m1_celdas.png")


# %% M1: importancias
def fig_m1_importancias():
    m1 = json.loads((METRICS / "m1_resumen.json").read_text(encoding="utf-8"))
    best = m1["mejor_modelo"]
    imp = pd.read_excel(MODELS / "m1" / best / "importancias.xlsx").head(12).iloc[::-1]
    fig, ax = plt.subplots(figsize=(6.5, 4.5))
    ax.barh(imp["variable"], imp["importance"], color=AZUL)
    ax.set_xlabel("Importancia relativa")
    ax.set_title(f"M1 · Variables más influyentes ({best.replace('_', ' ').title()})")
    return _save(fig, "rep_m1_importancias.png")


# %% M2: observado vs. predicho
def fig_m2_obs_pred():
    pred = pd.read_parquet(MODELS / "m2" / "predicciones_test.parquet")
    m2 = json.loads((METRICS / "m2_resumen.json").read_text(encoding="utf-8"))
    r2 = m2["metricas_test"][m2["modelo_fijado"]]["log"]["r2"]

    fig, ax = plt.subplots(figsize=(5.8, 5))
    hb = ax.hexbin(pred["ln_ingpc"], pred["y_pred"], gridsize=60, cmap="Blues", mincnt=1)
    lims = [pred["ln_ingpc"].quantile(0.001), pred["ln_ingpc"].quantile(0.999)]
    ax.plot(lims, lims, color=NARANJA, lw=1.2, ls="--", label="Predicción perfecta")
    ax.set_xlim(lims)
    ax.set_ylim(lims)
    fig.colorbar(hb, ax=ax, label="Número de hogares")
    ax.set_xlabel("ln(ingreso per cápita) observado — hogares 2025")
    ax.set_ylabel("ln(ingreso per cápita) predicho")
    ax.set_title(f"M2 · Observado vs. predicho en 2025 (R² = {r2:.3f})")
    ax.legend(frameon=False, loc="upper left")
    return _save(fig, "rep_m2_obs_pred.png")


# %% M2: pobreza observada vs. predicha
def fig_m2_pobreza():
    m2 = json.loads((METRICS / "m2_resumen.json").read_text(encoding="utf-8"))
    obs = 100 * m2["pobreza_test_obs"]
    naive = 100 * m2["pobreza_test_pred"]["naive"]
    smear = 100 * m2["pobreza_test_pred"]["smearing"]
    recal = 100 * m2.get("recalibracion_umbral", {}).get(
        "pobreza_test_pred_recalibrada", float("nan")
    )

    fig, ax = plt.subplots(figsize=(7, 4))
    labels = [
        "Observada\n(ENEMDU 2025)",
        "Predicha\n(sin corrección)",
        "Predicha\n(con factor de Duan)",
        "Predicha\n(umbral recalibrado)",
    ]
    vals = [obs, naive, smear, recal]
    colors = [GRIS, AZUL, NARANJA, VERDE if "VERDE" in globals() else "#2ca02c"]
    bars = ax.bar(labels, vals, color=colors, width=0.6)
    for b, v in zip(bars, vals):
        ax.annotate(f"{v:.1f}%", (b.get_x() + b.get_width() / 2, v),
                    textcoords="offset points", xytext=(0, 4), ha="center", fontweight="bold")
    ax.set_ylabel("Tasa de pobreza (%)")
    ax.set_title("M2 · Pobreza en 2025: observada vs. predicha")
    ax.set_ylim(0, max(vals) * 1.25)
    return _save(fig, "rep_m2_pobreza.png")


# %% M2: clasificación de pobreza
def fig_m2_clasificacion():
    m2 = json.loads((METRICS / "m2_resumen.json").read_text(encoding="utf-8"))
    cl = m2["clasificacion_pobreza_test"]
    metricas = ["accuracy", "precision", "recall", "f1"]
    nombres = ["Exactitud", "Precisión", "Sensibilidad", "F1"]

    x = np.arange(len(metricas))
    w = 0.26
    verde = VERDE if "VERDE" in globals() else "#2ca02c"
    fig, ax = plt.subplots(figsize=(7.2, 4))
    ax.bar(x - w, [cl["naive"][m] for m in metricas], w, color=AZUL, label="Sin corrección (naive)")
    ax.bar(x, [cl["smearing"][m] for m in metricas], w, color=NARANJA, label="Con factor de Duan")
    if "smearing_recalibrado" in cl:
        ax.bar(x + w, [cl["smearing_recalibrado"][m] for m in metricas], w,
               color=verde, label="Duan + umbral recalibrado")
    ax.set_xticks(x, nombres)
    ax.set_ylim(0, 1)
    ax.set_ylabel("Valor (ponderado por fexp)")
    ax.set_title("M2 · Clasificación de hogares pobres en 2025")
    ax.legend(frameon=False)
    return _save(fig, "rep_m2_clasificacion.png")


# %% Comparación M1 vs M2
def fig_comparacion_modelos():
    m1 = json.loads((METRICS / "m1_resumen.json").read_text(encoding="utf-8"))
    m2 = json.loads((METRICS / "m2_resumen.json").read_text(encoding="utf-8"))

    fig, axes = plt.subplots(1, 2, figsize=(9, 4), sharey=True)
    for ax, meta, titulo in ((axes[0], m1, "M1 · Cohortes"), (axes[1], m2, "M2 · Hogares")):
        res = meta["metricas_test"]
        modelos = ["random_forest", "xgboost"]
        nombres = ["Random Forest", "XGBoost"]
        vals = [res[m]["log"]["r2"] for m in modelos]
        best = meta.get("mejor_modelo") or meta.get("modelo_fijado")
        colors = [NARANJA if m == best else AZUL for m in modelos]
        bars = ax.bar(nombres, vals, color=colors, width=0.5)
        for b, v in zip(bars, vals):
            ax.annotate(f"{v:.3f}", (b.get_x() + b.get_width() / 2, v),
                        textcoords="offset points", xytext=(0, 4), ha="center")
        ax.set_title(titulo)
        ax.set_ylim(0, 1)
    axes[0].set_ylabel("R² en prueba 2025 (escala log)")
    fig.suptitle("Comparación de algoritmos (naranja = modelo fijado)", y=1.02)
    return _save(fig, "rep_comparacion_modelos.png")


# %% Generar todas las figuras
if __name__ == "__main__":
    fig_m1_obs_pred()
    fig_m1_robustez()
    fig_m1_celdas()
    fig_m1_importancias()
    fig_m2_obs_pred()
    fig_m2_pobreza()
    fig_m2_clasificacion()
    fig_comparacion_modelos()
    print("Figuras nuevas en", FIG_DIR)
