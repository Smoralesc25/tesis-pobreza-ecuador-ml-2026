"""
Genera las teselas vectoriales PMTiles del nivel de sector censal a partir del
GeoJSON producido por build_geometrias, usando tippecanoe vía Docker.

Los niveles provincia/cantón/parroquia se sirven como GeoJSON directo (ligeros),
así que este paso solo teselas el sector (52k polígonos).

Requiere Docker. Imagen: ghcr.io/felt/tippecanoe
"""
from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

from tesis_pobreza.paths import GEO_DIR, GEO_TILES_DIR, PROJECT_ROOT, WEB_PUBLIC_DATA_DIR

# Imagen local compilada desde infra/tippecanoe.Dockerfile (ghcr.io está
# bloqueado en este entorno, así que no se usa la imagen oficial felt/tippecanoe).
TIPPECANOE_IMAGE = "tippecanoe-local:latest"
DOCKERFILE = PROJECT_ROOT / "infra" / "tippecanoe.Dockerfile"


def _docker_disponible() -> bool:
    return shutil.which("docker") is not None


def _imagen_existe() -> bool:
    r = subprocess.run(
        ["docker", "image", "inspect", TIPPECANOE_IMAGE],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    return r.returncode == 0


def _construir_imagen() -> None:
    print(f"Construyendo imagen {TIPPECANOE_IMAGE} (compila tippecanoe)...")
    cmd = [
        "docker", "build", "-t", TIPPECANOE_IMAGE,
        "-f", str(DOCKERFILE), str(DOCKERFILE.parent),
    ]
    print("  " + " ".join(cmd))
    subprocess.run(cmd, check=True)


def export_pmtiles_sector() -> Path | None:
    """Construye web/public/data/sectores.pmtiles desde data/geo/sector.geojson."""
    src = GEO_DIR / "sector.geojson"
    if not src.exists():
        raise FileNotFoundError(
            f"No existe {src}. Ejecute build_geometrias primero."
        )

    GEO_TILES_DIR.mkdir(parents=True, exist_ok=True)
    WEB_PUBLIC_DATA_DIR.mkdir(parents=True, exist_ok=True)
    out_tiles = GEO_TILES_DIR / "sectores.pmtiles"

    if not _docker_disponible():
        print(
            "[AVISO] Docker no está disponible. Instala tippecanoe o Docker para "
            "generar las teselas de sector. Los niveles provincia/cantón/parroquia "
            "ya funcionan como GeoJSON."
        )
        return None

    if not _imagen_existe():
        _construir_imagen()

    mount = str(GEO_DIR.resolve())
    cmd = [
        "docker", "run", "--rm",
        "-v", f"{mount}:/data",
        TIPPECANOE_IMAGE,
        "tippecanoe",
        "-o", "/data/tiles/sectores.pmtiles",
        "-l", "sectores",
        # z12 es suficiente para distinguir sectores en un choropleth; subir a
        # z13/z14 dispara el número de teselas y, con el I/O del bind-mount de
        # Docker en Windows, la generación se vuelve inviable (>40 min).
        "-Z5", "-z12",
        "--drop-densest-as-needed",
        "--coalesce-densest-as-needed",
        "--force",
        "/data/sector.geojson",
    ]
    print("Ejecutando tippecanoe (Docker)...\n  " + " ".join(cmd))
    subprocess.run(cmd, check=True)

    # Copia a la carpeta pública de la app para servir en local
    dest = WEB_PUBLIC_DATA_DIR / "sectores.pmtiles"
    shutil.copy2(out_tiles, dest)
    print(f"PMTiles generado: {out_tiles}\n  copiado a: {dest}")
    return dest


if __name__ == "__main__":
    export_pmtiles_sector()
