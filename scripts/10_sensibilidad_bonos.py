"""Script 10 — Sensibilidad bonos no contributivos (escenario sin bonos)."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from tesis_pobreza.models.bonos_scenario import run_bonos_scenario


def main() -> None:
    print("=== Script 10: sensibilidad bonos (M1, XGBoost) ===")
    run_bonos_scenario()


if __name__ == "__main__":
    main()
