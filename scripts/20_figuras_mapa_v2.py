"""
Figuras v2 del mapa de pobreza censal (M2 A1 + umbral recalibrado).

Genera, a partir de artifacts/policy/m2_mapa_pobreza/:
  - m2_04_pobreza_provincial_cpv_v2.png  (barras por provincia, con nombres)
  - m2_05_distribucion_sectores_v2.png   (histograma de tasas por sector)

No sobrescribe las figuras v1. Salida en docs/tesis/figuras/.
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from tesis_pobreza.paths import MAPA_POBREZA_DIR

# Espacio entre el título y el área de datos: da margen para recortar el título
# al incrustar la figura sin perder información del gráfico.
plt.rcParams.update({
    "axes.titlepad": 14,
})

FIG_DIR = ROOT / "docs" / "tesis" / "figuras"
AZUL, NARANJA, GRIS = "#1f4e79", "#e07b39", "#8a8f98"

PROVINCIAS = {
    "01": "Azuay", "02": "Bolívar", "03": "Cañar", "04": "Carchi",
    "05": "Cotopaxi", "06": "Chimborazo", "07": "El Oro", "08": "Esmeraldas",
    "09": "Guayas", "10": "Imbabura", "11": "Loja", "12": "Los Ríos",
    "13": "Manabí", "14": "Morona Santiago", "15": "Napo", "16": "Pastaza",
    "17": "Pichincha", "18": "Tungurahua", "19": "Zamora Chinchipe",
    "20": "Galápagos", "21": "Sucumbíos", "22": "Orellana",
    "23": "Santo Domingo", "24": "Santa Elena",
}


def _save(fig, name):
    FIG_DIR.mkdir(parents=True, exist_ok=True)
    fig.tight_layout()
    fig.savefig(FIG_DIR / name, dpi=150, bbox_inches="tight")
    plt.close(fig)
    print(f"[fig] {name}", flush=True)


def fig_provincial():
    df = pd.read_csv(MAPA_POBREZA_DIR / "pobreza_provincia.csv", dtype={"codigo": str})
    df["codigo"] = df["codigo"].str.zfill(2)
    df["provincia"] = df["codigo"].map(PROVINCIAS).fillna(df["codigo"])
    df = df.sort_values("tasa_pobreza")
    vals = 100 * df["tasa_pobreza"].values
    nacional = 100 * (
        (df["tasa_pobreza"] * df["n_personas"]).sum() / df["n_personas"].sum()
    )
    n = len(df)

    fig, ax = plt.subplots(figsize=(8.2, 8))
    colors = [NARANJA if v >= nacional else AZUL for v in vals]
    ax.barh(df["provincia"], vals, color=colors, height=0.72)

    # Holgura a la derecha para que la etiqueta de valor de la barra más larga
    # no quede pegada al borde ni se recorte.
    ax.set_xlim(0, vals.max() * 1.22)
    # Banda libre por encima de la barra más alta, reservada para la referencia
    # nacional: así la línea y su etiqueta no pisan ninguna barra.
    ax.set_ylim(-0.75, n - 1 + 0.25 + 1.0)

    ax.axvline(nacional, color=GRIS, ls="--", lw=1.2, zorder=1)
    ax.annotate(
        f"Nacional: {nacional:.1f}%",
        xy=(nacional, n - 1 + 0.55),
        ha="center", va="center", color=GRIS, fontweight="bold",
        bbox=dict(facecolor="white", edgecolor="none", pad=1.5), zorder=3,
    )
    for i, v in enumerate(vals):
        ax.annotate(f"{v:.1f}", (v, i), textcoords="offset points",
                    xytext=(4, 0), va="center", fontsize=8, zorder=3)
    ax.set_xlabel("Tasa de pobreza estructural predicha (%)")
    ax.set_title("M2 · Pobreza predicha en el Censo 2022 por provincia\n"
                 "(Duan + umbral recalibrado, ponderada por personas)")
    _save(fig, "m2_04_pobreza_provincial_cpv_v2.png")


def fig_sectores():
    df = pd.read_parquet(MAPA_POBREZA_DIR / "pobreza_sector.parquet")
    df = df[~df["suprimido"]]
    vals = 100 * df["tasa_pobreza"].dropna().clip(0, 1).values

    fig, ax = plt.subplots(figsize=(7.5, 4.2))
    ax.hist(vals, bins=60, color=AZUL, alpha=0.85)
    med = np.median(vals)
    ax.axvline(med, color=NARANJA, ls="--", lw=1.5)
    ax.annotate(f"Mediana sectorial: {med:.1f}%", (med, ax.get_ylim()[1] * 0.9),
                textcoords="offset points", xytext=(6, 0), color=NARANJA,
                fontweight="bold")
    ax.set_xlabel("Tasa de pobreza del sector censal (%)")
    ax.set_ylabel("Número de sectores")
    ax.set_title(f"M2 · Distribución de la pobreza en {len(df):,} sectores censales")
    _save(fig, "m2_05_distribucion_sectores_v2.png")


if __name__ == "__main__":
    fig_provincial()
    fig_sectores()
