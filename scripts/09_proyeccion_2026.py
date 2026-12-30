"""Script 09 — Proyección de pobreza M1 a 2026 (XGBoost)."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from tesis_pobreza.models.projection_m1 import run_projection


def main() -> None:
    print("=== Script 09: proyeccion pobreza 2026 (M1, XGBoost) ===")
    run_projection()


if __name__ == "__main__":
    main()
