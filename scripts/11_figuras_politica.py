"""Figuras de productos de política (proyección 2026 y bonos)."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from tesis_pobreza.paths import POLICY_M1_BONOS, POLICY_M1_PROJECTION

FIG_DIR = ROOT / "docs" / "tesis" / "figuras"
FIG_DIR.mkdir(parents=True, exist_ok=True)

# Mismo espaciado título–datos que en 08_figuras_tesis.py.
plt.rcParams.update({"axes.titlepad": 24})

AZUL = "#2c6fbb"
NARANJA = "#e8842c"
GRIS = "#7f8c8d"


def _save(fig, name: str) -> None:
    fig.tight_layout()
    fig.savefig(FIG_DIR / name, bbox_inches="tight", dpi=150)
    plt.close(fig)
    print(f"[fig] {name}")


def fig_trayectoria() -> None:
    proj = json.loads(
        (POLICY_M1_PROJECTION / "resumen_proyeccion.json").read_text(encoding="utf-8")
    )
    lines = {int(k): v for k, v in proj["lineas_pobreza"].items()}
    # Tasas observadas históricas aproximadas desde calibración (proxy: usar obs 2025)
    years = sorted(lines.keys()) + [2026]
    # Leer tasas si existen en validación
    obs_rates = {}
    for yr in range(2021, 2026):
        h = pd.read_parquet(
            ROOT / "data/processed/03_base_entrenamiento.parquet",
            columns=["pobreza_linea", "fexp", "anio"],
        )
        h = h[h["anio"] == yr]
        if len(h):
            obs_rates[yr] = float((h["pobreza_linea"] * h["fexp"]).sum() / h["fexp"].sum() * 100)

    obs_rates[2025] = proj["pobreza_2025_obs_pct"]
    proj_rate = proj["pobreza_2026_proyectada_pct"]

    fig, ax = plt.subplots(figsize=(7, 4))
    xs_obs = [y for y in years if y <= 2025]
    ys_obs = [obs_rates[y] for y in xs_obs]
    ax.plot(xs_obs, ys_obs, marker="o", color=AZUL, lw=2, label="Observada (ENEMDU)")
    ax.plot([2025, 2026], [obs_rates[2025], proj_rate], marker="s", color=NARANJA,
            lw=2, ls="--", label="Proyectada (M1, XGBoost)")
    ax.set_xlabel("Año")
    ax.set_ylabel("Tasa de pobreza nacional (%)")
    ax.set_title("Trayectoria de pobreza 2021–2026")
    ax.legend(frameon=False)
    ax.set_xticks(years)
    _save(fig, "rep_trayectoria_pobreza.png")


def fig_bonos_impacto() -> None:
    bon = json.loads(
        (POLICY_M1_BONOS / "resumen_sensibilidad.json").read_text(encoding="utf-8")
    )
    labels = ["2025 con bonos", "2025 sin bonos", "2026 con bonos", "2026 sin bonos"]
    vals = [
        bon["pobreza_2025_con_bonos_pct"],
        bon["pobreza_2025_sin_bonos_pct"],
        bon["pobreza_2026_con_bonos_pct"],
        bon["pobreza_2026_sin_bonos_pct"],
    ]
    colors = [AZUL, NARANJA, AZUL, NARANJA]

    fig, ax = plt.subplots(figsize=(7, 4))
    bars = ax.bar(labels, vals, color=colors, edgecolor="white")
    for b, v in zip(bars, vals):
        ax.text(b.get_x() + b.get_width() / 2, v + 0.3, f"{v:.1f}%", ha="center", fontsize=9)
    ax.set_ylabel("Tasa de pobreza nacional (%)")
    ax.set_title("Impacto de bonos no contributivos (M1, XGBoost)")
    ax.set_ylim(0, max(vals) * 1.15)
    plt.xticks(rotation=15, ha="right")
    _save(fig, "rep_bonos_impacto.png")


def fig_brecha() -> None:
    bon = json.loads(
        (POLICY_M1_BONOS / "resumen_sensibilidad.json").read_text(encoding="utf-8")
    )
    labels = ["2025 con", "2025 sin", "2026 con", "2026 sin"]
    vals = [
        bon["brecha_2025_con_bonos"],
        bon["brecha_2025_sin_bonos"],
        bon["brecha_2026_con_bonos"],
        bon["brecha_2026_sin_bonos"],
    ]
    fig, ax = plt.subplots(figsize=(6, 4))
    bars = ax.bar(labels, vals, color=[AZUL, NARANJA, AZUL, NARANJA])
    # Etiqueta con el valor sobre cada barra. El desplazamiento se calcula desde
    # el rango de los datos (y no un valor fijo) para que la separación siga
    # siendo razonable si los montos cambian de escala.
    margen = (max(vals) - min(vals)) * 0.04
    for b, v in zip(bars, vals):
        ax.text(b.get_x() + b.get_width() / 2, v + margen, f"{v:.2f}",
                ha="center", fontsize=9)
    ax.set_ylabel("Brecha media (USD/mes per cápita)")
    ax.set_title("Brecha de pobreza con y sin bonos")
    ax.set_ylim(0, max(vals) * 1.12)
    _save(fig, "rep_brecha_bonos.png")


def main() -> None:
    fig_trayectoria()
    fig_bonos_impacto()
    fig_brecha()
    print(f"Figuras en {FIG_DIR}")


if __name__ == "__main__":
    main()
