"""Entrena modelos M1 (cohortes)."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from tesis_pobreza.models.train_m1 import train_m1


if __name__ == "__main__":
    train_m1()
