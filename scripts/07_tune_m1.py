"""Búsqueda de hiperparámetros M1 (validación temporal 2024)."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from tesis_pobreza.models.tune_m1 import tune_m1


if __name__ == "__main__":
    tune_m1()
