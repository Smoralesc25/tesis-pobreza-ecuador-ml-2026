"""Genera el resumen consolidado de M1 y M2 (MD + xlsx)."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from tesis_pobreza.reporting import build_model_summary


if __name__ == "__main__":
    build_model_summary()
