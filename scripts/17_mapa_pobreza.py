"""
Script 17 — Pipeline del mapa de pobreza (Observatorio).

Ejecuta en orden:
  1) score_cpv       -> tablas de pobreza por nivel (artifacts/policy/m2_mapa_pobreza)
  2) build_geometrias-> GeoJSON de provincia/cantón/parroquia + GeoJSON de sector
  3) export_capas    -> PMTiles de sector (requiere Docker)

Uso:
  python scripts/17_mapa_pobreza.py            # todo
  python scripts/17_mapa_pobreza.py --skip-tiles
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from tesis_pobreza.geo.build_geometrias import build_geometrias
from tesis_pobreza.geo.export_capas import export_pmtiles_sector
from tesis_pobreza.geo.score_cpv import score_cpv


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--skip-score", action="store_true", help="No re-puntuar el CPV")
    ap.add_argument("--skip-geo", action="store_true", help="No reconstruir geometrías")
    ap.add_argument("--skip-tiles", action="store_true", help="No generar PMTiles")
    args = ap.parse_args()

    print("=== Script 17: mapa de pobreza (Observatorio) ===")
    if not args.skip_score:
        print("\n[1/3] Scoring CPV -> pobreza por nivel")
        score_cpv()
    if not args.skip_geo:
        print("\n[2/3] Construyendo geometrías")
        build_geometrias()
    if not args.skip_tiles:
        print("\n[3/3] Generando PMTiles de sector")
        export_pmtiles_sector()
    print("\nListo.")


if __name__ == "__main__":
    main()
