"""
Construye las capas geográficas del mapa a partir del GeoPackage de sectores
(DPA 2022) y las tablas de pobreza del scoring.

- Sector: se usa la geometría del sector (una fila por sector).
- Parroquia / cantón / provincia: se derivan disolviendo los sectores por su
  código (misma fuente y año que el mapa de pobreza).

Simplificación TOPOLÓGICA de cobertura (shapely 2.1: coverage_simplify /
coverage_union_all): a diferencia de simplificar cada polígono por separado,
preserva los bordes compartidos entre unidades vecinas, así que NO genera
"slivers" (astillas) al disolver y produce archivos mucho más livianos.

Salidas:
- GeoJSON provincia/cantón/parroquia -> web/public/data/{nivel}.geojson
- GeoJSON de sectores -> data/geo/sector.geojson (insumo para PMTiles)
"""
from __future__ import annotations

import sys

import geopandas as gpd
import numpy as np
import pandas as pd
import shapely

from tesis_pobreza.geo.config import CRS_WEB, NIVELES, NIVELES_POR_NOMBRE
from tesis_pobreza.paths import (
    GEO_DIR,
    GPKG_LAYER_SECTORES,
    MAPA_POBREZA_DIR,
    RUTA_GPKG_SECTORES,
    WEB_PUBLIC_DATA_DIR,
)

# Precisión de coordenadas en el GeoJSON de salida (~1 m con 5 decimales).
COORD_PRECISION = 5

_COLS_GPKG = [
    "provincia", "nom_pro", "canton", "nom_can",
    "parroquia", "nom_par", "sec_anm", "geometry",
]


def _log(msg: str) -> None:
    print(msg, flush=True)
    sys.stdout.flush()


def _coverage_simplify(gseries: gpd.GeoSeries, tol: float) -> gpd.GeoSeries:
    """Simplificación topológica de una cobertura (bordes compartidos intactos)."""
    arr = np.asarray(gseries.values, dtype=object)
    try:
        simp = shapely.coverage_simplify(arr, tol, simplify_boundary=True)
    except Exception as e:  # noqa: BLE001
        _log(f"  [aviso] coverage_simplify falló ({e}); uso simplify clásico")
        simp = shapely.simplify(arr, tol, preserve_topology=True)
    return gpd.GeoSeries(simp, index=gseries.index, crs=gseries.crs)


def _dissolve_coverage(base: gpd.GeoDataFrame, code_col: str,
                       name_col: str | None) -> gpd.GeoDataFrame:
    """Disuelve por código uniendo la cobertura (sin slivers)."""
    recs = []
    for code, idx in base.groupby(code_col, sort=False).groups.items():
        sub = base.loc[idx]
        geoms = np.asarray(sub.geometry.values, dtype=object)
        try:
            g = shapely.coverage_union_all(geoms)
        except Exception:  # noqa: BLE001
            g = sub.geometry.union_all()
        nombre = sub[name_col].iloc[0] if name_col else code
        recs.append((code, nombre, g))
    return gpd.GeoDataFrame(
        recs, columns=[code_col, "nombre", "geometry"], crs=base.crs
    )


def _leer_sectores() -> gpd.GeoDataFrame:
    """Lee el GeoPackage de sectores (en su CRS original UTM 17S)."""
    gdf = gpd.read_file(
        RUTA_GPKG_SECTORES, layer=GPKG_LAYER_SECTORES,
        columns=_COLS_GPKG, engine="pyogrio",
    )
    gdf["provincia"] = gdf["provincia"].astype(str).str.zfill(2)
    gdf["canton"] = gdf["canton"].astype(str).str.zfill(4)
    gdf["parroquia"] = gdf["parroquia"].astype(str).str.zfill(6)
    gdf["sec_anm"] = gdf["sec_anm"].astype(str).str.zfill(12)
    return gdf


def _cargar_pobreza(nivel_name: str) -> pd.DataFrame:
    df = pd.read_parquet(MAPA_POBREZA_DIR / f"pobreza_{nivel_name}.parquet")
    df["codigo"] = df["codigo"].astype(str)
    return df


def _aplicar_pobreza(gdf: gpd.GeoDataFrame, pobreza: pd.DataFrame,
                     code_col: str) -> gpd.GeoDataFrame:
    """Une la tasa de pobreza y aplica enmascaramiento (secreto estadístico)."""
    gdf = gdf.merge(pobreza, left_on=code_col, right_on="codigo", how="left")
    gdf["tasa_pct"] = (gdf["tasa_pobreza"] * 100).round(1)
    gdf["ic_low_pct"] = (gdf["ic_low"] * 100).round(1)
    gdf["ic_high_pct"] = (gdf["ic_high"] * 100).round(1)

    mask = gdf["suprimido"].fillna(True)
    for col in ("tasa_pct", "ic_low_pct", "ic_high_pct", "ingpc_mediana"):
        gdf.loc[mask, col] = None
    gdf["suprimido"] = mask
    return gdf


def _construir_nivel(base: gpd.GeoDataFrame, nivel_name: str) -> gpd.GeoDataFrame:
    nivel = NIVELES_POR_NOMBRE[nivel_name]
    pobreza = _cargar_pobreza(nivel_name)

    if nivel.name == "sector":
        gdf = base.copy()  # base ya viene simplificada por cobertura
        code_col = "sec_anm"
        gdf["nombre"] = "Sector " + gdf["sec_anm"]
        keep_ctx = ["provincia", "nom_pro", "canton", "nom_can", "parroquia", "nom_par"]
    else:
        gdf = _dissolve_coverage(base, nivel.gpkg_code, nivel.gpkg_name)
        code_col = nivel.gpkg_code
        keep_ctx = []
        # Simplifica de nuevo por cobertura al nivel agregado (bordes vecinos ok)
        gdf["geometry"] = _coverage_simplify(gdf.geometry, nivel.simplify_m)

    gdf = gdf.to_crs(CRS_WEB)
    gdf = _aplicar_pobreza(gdf, pobreza, code_col)

    cols = [code_col, "nombre", "tasa_pct", "ic_low_pct", "ic_high_pct",
            "n_hogares", "n_personas", "suprimido", *keep_ctx, "geometry"]
    cols = [c for c in cols if c in gdf.columns]
    return gdf[cols].rename(columns={code_col: "codigo"})


def build_geometrias() -> dict[str, str]:
    """Construye y exporta todas las capas. Devuelve rutas de salida."""
    WEB_PUBLIC_DATA_DIR.mkdir(parents=True, exist_ok=True)
    GEO_DIR.mkdir(parents=True, exist_ok=True)

    _log("Leyendo GeoPackage de sectores (puede tardar)...")
    base = _leer_sectores()
    _log(f"  sectores leídos: {len(base):,}  CRS={base.crs}")

    # Tolerancia base = la del sector (la más fina). Sirve para el sector y como
    # insumo de los niveles agregados.
    tol_base = NIVELES_POR_NOMBRE["sector"].simplify_m
    _log(f"Simplificación topológica de cobertura a {tol_base} m (una vez)...")
    base["geometry"] = _coverage_simplify(base.geometry, tol_base)
    _log("  cobertura base simplificada")

    salidas: dict[str, str] = {}
    for nivel in NIVELES:
        _log(f"Construyendo nivel: {nivel.name} ...")
        gdf = _construir_nivel(base, nivel.name)

        if nivel.formato == "geojson":
            out = WEB_PUBLIC_DATA_DIR / f"{nivel.name}.geojson"
        else:
            out = GEO_DIR / f"{nivel.name}.geojson"

        if out.exists():
            out.unlink()
        gdf.to_file(
            out, driver="GeoJSON", engine="pyogrio",
            COORDINATE_PRECISION=COORD_PRECISION,
        )
        salidas[nivel.name] = str(out)
        mb = out.stat().st_size / 1024 / 1024
        _log(f"  -> {out}  ({len(gdf):,} features, {mb:.1f} MB)")

    return salidas


if __name__ == "__main__":
    build_geometrias()
