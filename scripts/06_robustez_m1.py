"""Robustez M1: validación rolling-origin + diagnóstico de celdas."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from tesis_pobreza.models.robustness_m1 import run_robustness


if __name__ == "__main__":
    run_robustness()
