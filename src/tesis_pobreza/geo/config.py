"""Configuración del pipeline geoestadístico (mapa de pobreza)."""
from __future__ import annotations

from dataclasses import dataclass

# Línea de pobreza del censo 2022 (USD/mes per cápita), calibrada en la tesis.
from tesis_pobreza.models.config_m2 import LINEA_POBREZA_2022  # noqa: F401

# --- Enmascaramiento (secreto estadístico) ---
# Se suprime todo sector con menos de este número de hogares censados: la tasa
# no se publica (se muestra "sin dato suficiente"). Parametrizable.
UMBRAL_HOGARES_SUPRESION = 50

# CRS de salida para web (lat/lon).
CRS_WEB = "EPSG:4326"

# Retransformación usada para clasificar pobreza en el mapa.
# 'naive' = exp(pred): reproduce mejor la tasa observada de pobreza (la
# corrección de Duan sube todos los ingresos y subestima la pobreza).
RETRANSFORM_MAPA = "naive"


@dataclass(frozen=True)
class Nivel:
    """Definición de un nivel geográfico del mapa."""

    name: str          # nombre lógico del nivel
    code_cpv: str      # columna de código en el scoring (base CPV)
    gpkg_code: str     # columna de código en el GeoPackage
    gpkg_name: str | None  # columna de nombre en el GeoPackage (si existe)
    simplify_m: float  # tolerancia de simplificación en metros (UTM 17S)
    formato: str       # 'geojson' o 'pmtiles'


# Orden de menor a mayor detalle. El sector censal va a PMTiles (52k polígonos);
# el resto a GeoJSON (ligeros).
NIVELES: tuple[Nivel, ...] = (
    Nivel("provincia", "cod_provincia", "provincia", "nom_pro", 400.0, "geojson"),
    Nivel("canton", "cod_canton", "canton", "nom_can", 200.0, "geojson"),
    Nivel("parroquia", "cod_parroquia", "parroquia", "nom_par", 100.0, "geojson"),
    Nivel("sector", "id_sector", "sec_anm", None, 20.0, "pmtiles"),
)

NIVELES_POR_NOMBRE = {n.name: n for n in NIVELES}
