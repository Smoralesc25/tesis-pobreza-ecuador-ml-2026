"""Smoke test: imports y existencia de rutas clave."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))


def test_paths_exist():
    from tesis_pobreza.paths import PROCESSED_DIR, PROJECT_ROOT, RAW_DIR

    assert PROJECT_ROOT.is_dir()
    assert (PROJECT_ROOT / "src" / "tesis_pobreza").is_dir()
    assert RAW_DIR.exists()
    assert PROCESSED_DIR.exists()


def test_package_import():
    import tesis_pobreza

    assert tesis_pobreza.__version__
