"""
Figura v2 del MAPA provincial de pobreza censal (M2 + umbral recalibrado).

Complementa a `20_figuras_mapa_v2.py`: aquel hace un gráfico de barras con la
misma información; este la dibuja sobre el territorio, que es como se lee el
patrón geográfico.

Se alimenta exactamente de los mismos datos que el script 20:

    artifacts/policy/m2_mapa_pobreza/pobreza_provincia.csv

y de la cartografía provincial del repositorio:

    web/public/data/provincia.geojson

Se trabaja **solo con personas** (`tasa_pobreza`), que es la variable que grafica
el script 20 y la que se usa en la tesis. La columna `tasa_pobreza_hogar` queda
fuera para no mezclar denominadores.

Salida: `docs/tesis/figuras/m2_06_mapa_provincial_cpv_v2.png`

Uso:
  python scripts/21_mapa_provincial_v2.py
  python scripts/21_mapa_provincial_v2.py --salida D:\\ruta\\mapa.png
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import matplotlib

matplotlib.use("Agg")
import matplotlib.patheffects as pe
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.cm import ScalarMappable
from matplotlib.colors import LinearSegmentedColormap, Normalize
from matplotlib.patches import Polygon as MplPolygon
from matplotlib.patches import Rectangle

RUTA_POBREZA = (ROOT / "artifacts" / "policy" / "m2_mapa_pobreza"
                / "pobreza_provincia.csv")
RUTA_GEO = ROOT / "web" / "public" / "data" / "provincia.geojson"
FIG_DIR = ROOT / "docs" / "tesis" / "figuras"

# Cuántas provincias más pobres se rotulan sobre el mapa.
N_ETIQUETAS = 3

# Paleta del mapa: azul marino (bajo) -> verde azulado (medio) -> rojo (alto).
# Los pasos intermedios (azul petróleo, turquesa, verde lima y ámbar) evitan que
# el tramo de verde a naranja atraviese un kaki sucio.
PALETA = ("#1F3864", "#166080", "#0E8A8C", "#00CC99", "#8FD63F", "#F5C542",
          "#FF8A33", "#FF3300")
POSICIONES = (0.0, 0.15, 0.30, 0.50, 0.62, 0.72, 0.85, 1.0)

# Recuadro de Galápagos: el archipiélago está a ~900 km del continente. En un
# encuadre ajustado a la costa queda fuera; si se incluye en su sitio real,
# obliga a alejar tanto el mapa que el país deja de leerse. Se reduce a la mitad
# y se coloca en el océano, al oeste de la costa, con marco y rótulo que avisan
# de que esa posición no es geográfica.
ESCALA_GALAPAGOS = 0.5
HUECO_M = 30_000.0          # separación entre el recuadro y la costa
LAT_CENTRO = -0.1           # latitud en torno a la que se centra el recuadro
CODIGO_GALAPAGOS = "20"
MARGEN_MARCO_M = 14_000.0
RADIO_TIERRA = 6378137.0


# --------------------------------------------------------------------------- #
# Datos
# --------------------------------------------------------------------------- #
def cargar_datos() -> pd.DataFrame:
    """Tasas provinciales por persona, tal como las lee el script 20."""
    if not RUTA_POBREZA.exists():
        raise SystemExit(f"No existe {RUTA_POBREZA}")
    df = pd.read_csv(RUTA_POBREZA, dtype={"codigo": str})
    df["codigo"] = df["codigo"].str.zfill(2)
    df["tasa"] = 100.0 * df["tasa_pobreza"].astype(float)
    return df


def nacional(df: pd.DataFrame) -> float:
    """Tasa nacional ponderada por personas, igual que en el script 20."""
    return float(100.0 * (df["tasa"] / 100.0 * df["n_personas"]).sum()
                 / df["n_personas"].sum())


def cargar_geometrias() -> dict:
    if not RUTA_GEO.exists():
        raise SystemExit(f"No existe {RUTA_GEO}")
    return json.loads(RUTA_GEO.read_text(encoding="utf-8"))


def _anillos(geometry: dict) -> list[np.ndarray]:
    """Anillos exteriores de un Polygon o MultiPolygon, en lon/lat."""
    coords = geometry["coordinates"]
    partes = [coords] if geometry["type"] == "Polygon" else coords
    salida = []
    for parte in partes:
        anillo = np.asarray(parte[0], dtype="float64")
        if len(anillo) >= 4:
            salida.append(anillo)
    return salida


# --------------------------------------------------------------------------- #
# Recuadro de Galápagos (Web Mercator)
# --------------------------------------------------------------------------- #
def a_mercator(lon, lat):
    """EPSG:4326 -> EPSG:3857 (Web Mercator)."""
    x = RADIO_TIERRA * np.radians(np.asarray(lon, dtype="float64"))
    y = RADIO_TIERRA * np.log(
        np.tan(np.pi / 4.0 + np.radians(np.asarray(lat, dtype="float64")) / 2.0))
    return x, y


def parametros_galapagos(features) -> dict:
    """Escala y traslación del recuadro, calculadas de la propia cartografía."""
    x_min = None
    xs_g: list[float] = []
    ys_g: list[float] = []
    for f in features:
        es_gal = str(f["properties"].get("codigo", "")).zfill(2) == CODIGO_GALAPAGOS
        for anillo in _anillos(f["geometry"]):
            x, y = a_mercator(anillo[:, 0], anillo[:, 1])
            if es_gal:
                xs_g.extend(x.tolist()); ys_g.extend(y.tolist())
            else:
                x_min = x.min() if x_min is None else min(x_min, x.min())
    if not xs_g or x_min is None:
        return {}

    gal_x0, gal_x1 = min(xs_g), max(xs_g)
    gal_y0, gal_y1 = min(ys_g), max(ys_g)
    centro_x, centro_y = (gal_x0 + gal_x1) / 2.0, (gal_y0 + gal_y1) / 2.0
    ancho = (gal_x1 - gal_x0) * ESCALA_GALAPAGOS
    alto = (gal_y1 - gal_y0) * ESCALA_GALAPAGOS
    centro_x_destino = (x_min - HUECO_M) - ancho / 2.0
    centro_y_destino = a_mercator(-78.0, LAT_CENTRO)[1] + alto * 0.15
    return {
        "escala": ESCALA_GALAPAGOS,
        "centro_x": centro_x, "centro_y": centro_y,
        "destino_x": centro_x_destino, "destino_y": centro_y_destino,
        "ancho": ancho, "alto": alto, "borde_este": x_min - HUECO_M,
    }


def transformar(puntos_xy: np.ndarray, par: dict) -> np.ndarray:
    """Escala y traslada el recuadro a su posición en el océano."""
    if not par:
        return puntos_xy
    x = (puntos_xy[:, 0] - par["centro_x"]) * par["escala"] + par["destino_x"]
    y = (puntos_xy[:, 1] - par["centro_y"]) * par["escala"] + par["destino_y"]
    return np.column_stack([x, y])


# --------------------------------------------------------------------------- #
# Color
# --------------------------------------------------------------------------- #
def _hex(color: str) -> tuple:
    t = color.lstrip("#")
    return tuple(int(t[i:i + 2], 16) for i in (0, 2, 4))


def color_de(valor: float, vmax: float) -> tuple:
    """Color de la rampa para un valor, normalizado por el tope."""
    anclas = np.array([_hex(c) for c in PALETA], dtype="float64")
    x = float(np.clip(valor / max(vmax, 1e-9), 0.0, 1.0))
    rgb = [np.interp(x, POSICIONES, anclas[:, canal]) for canal in range(3)]
    return tuple(c / 255.0 for c in rgb)


# --------------------------------------------------------------------------- #
# Figura
# --------------------------------------------------------------------------- #
def dibujar(salida: Path | None = None, dpi: int = 220) -> Path:
    df = cargar_datos()
    geo = cargar_geometrias()
    par = parametros_galapagos(geo["features"])
    nac = nacional(df)

    tasas = dict(zip(df["codigo"], df["tasa"]))
    # El CSV no trae el nombre de la provincia; la cartografía sí.
    nombres = {str(f["properties"].get("codigo", "")).zfill(2):
               str(f["properties"].get("nombre", "")).title()
               for f in geo["features"]}
    vmax = max(float(np.ceil(df["tasa"].max() / 5.0) * 5.0), 10.0)
    mas_pobres = df.nlargest(N_ETIQUETAS, "tasa")

    fig, ax = plt.subplots(figsize=(12.5, 11.0), dpi=dpi)
    xs: list[float] = []
    ys: list[float] = []

    for f in geo["features"]:
        codigo = str(f["properties"].get("codigo", "")).zfill(2)
        if codigo not in tasas:
            continue
        color = color_de(tasas[codigo], vmax)
        for anillo in _anillos(f["geometry"]):
            x, y = a_mercator(anillo[:, 0], anillo[:, 1])
            puntos = np.column_stack([x, y])
            if codigo == CODIGO_GALAPAGOS:
                puntos = transformar(puntos, par)
            xs.extend(puntos[:, 0].tolist()); ys.extend(puntos[:, 1].tolist())
            ax.add_patch(MplPolygon(puntos, closed=True, facecolor=color,
                                    edgecolor="#101828", linewidth=0.8, zorder=2))

    # Marco y rótulo del recuadro.
    if par and CODIGO_GALAPAGOS in tasas:
        m = MARGEN_MARCO_M
        x0 = par["destino_x"] - par["ancho"] / 2.0 - m
        y0 = par["destino_y"] - par["alto"] / 2.0 - m
        ax.add_patch(Rectangle((x0, y0), par["ancho"] + 2 * m, par["alto"] + 2 * m,
                               fill=False, edgecolor="#101828", linewidth=1.6,
                               zorder=5))
        # El rótulo del marco sobra si Galápagos ya lleva su etiqueta de valor.
        if CODIGO_GALAPAGOS not in set(mas_pobres["codigo"]):
            ax.text(x0 + (par["ancho"] + 2 * m) / 2.0, y0 - m * 0.35, "Galápagos",
                    ha="center", va="top", fontsize=11, color="#101828", zorder=6)

    xs_arr, ys_arr = np.asarray(xs), np.asarray(ys)
    if not xs_arr.size:
        raise SystemExit("No se dibujó ninguna provincia")
    mx = (xs_arr.max() - xs_arr.min()) * 0.03
    my = (ys_arr.max() - ys_arr.min()) * 0.03
    ax.set_xlim(xs_arr.min() - mx, xs_arr.max() + mx)
    ax.set_ylim(ys_arr.min() - my, ys_arr.max() + my)
    ax.set_aspect("equal")
    ax.set_axis_off()

    # Rótulos: las provincias más pobres, con nombre y tasa.
    ancho_et, alto_et = 230_000.0, 105_000.0
    candidatos = [(0, 0), (0, 1), (1, 0), (-1, 0), (0, -1), (1, 1), (-1, 1)]
    puestos: list[tuple[float, float]] = []
    for _, fila in mas_pobres.iterrows():
        base = _centro_provincia(geo, fila["codigo"], par)
        destino = base
        for dx, dy in candidatos:
            punto = (base[0] + dx * ancho_et, base[1] + dy * alto_et)
            if all(abs(punto[0] - p[0]) > ancho_et * 0.9
                   or abs(punto[1] - p[1]) > alto_et * 0.9 for p in puestos):
                destino = punto
                break
        puestos.append(destino)
        ax.annotate(
            f"{nombres.get(fila['codigo'], fila['codigo'])}\n{fila['tasa']:.1f} %",
            xy=destino, ha="center", va="center", fontsize=12.5,
            fontweight="bold", color="white", zorder=8,
            path_effects=[pe.withStroke(linewidth=3.0, foreground="#101828")])

    ax.set_title(
        "M2 · Pobreza predicha en el Censo 2022 por provincia\n"
        "Proporción de personas bajo el umbral (Duan + umbral recalibrado)",
        fontsize=15, pad=16)

    # Barra de color con la referencia nacional marcada.
    cmap = LinearSegmentedColormap.from_list("pobreza", list(zip(POSICIONES, PALETA)))
    cax = fig.add_axes([0.30, 0.082, 0.40, 0.017])
    barra = fig.colorbar(ScalarMappable(cmap=cmap, norm=Normalize(0, vmax)),
                         cax=cax, orientation="horizontal")
    marcas = np.linspace(0, vmax, 5)
    barra.set_ticks(marcas)
    barra.set_ticklabels([f"{v:.0f}" for v in marcas])
    barra.ax.tick_params(labelsize=10, length=3, color="#475467")
    barra.outline.set_edgecolor("#D0D5DD")
    barra.ax.plot([nac / vmax, nac / vmax], [0, 1], transform=barra.ax.transAxes,
                  color="#101828", linewidth=1.8, zorder=5)
    fig.text(0.5, 0.050,
             f"Tasa de pobreza provincial (% de personas) · referencia nacional "
             f"{nac:.1f} % (línea negra)",
             ha="center", fontsize=10.5, color="#1D2939")
    fig.text(0.5, 0.024,
             f"Rango observado: {df['tasa'].min():.1f} % – {df['tasa'].max():.1f} % · "
             f"{len(df)} provincias · cifras estimadas, no oficiales del INEC",
             ha="center", fontsize=9, color="#475467")

    destino = Path(salida) if salida else (FIG_DIR / "m2_06_mapa_provincial_cpv_v2.png")
    destino.parent.mkdir(parents=True, exist_ok=True)
    fig.subplots_adjust(left=0.01, right=0.99, top=0.92, bottom=0.072)
    fig.savefig(destino, facecolor="white")
    plt.close(fig)
    print(f"[fig] {destino}", flush=True)
    return destino


def _centro_provincia(geo: dict, codigo: str, par: dict) -> tuple:
    """Punto interior del polígono más grande de una provincia."""
    from shapely.geometry import Polygon

    mejor = None
    for f in geo["features"]:
        if str(f["properties"].get("codigo", "")).zfill(2) != codigo:
            continue
        for anillo in _anillos(f["geometry"]):
            x, y = a_mercator(anillo[:, 0], anillo[:, 1])
            puntos = np.column_stack([x, y])
            if codigo == CODIGO_GALAPAGOS:
                puntos = transformar(puntos, par)
            try:
                forma = Polygon(puntos)
                rep = forma.representative_point()
            except Exception:
                continue
            if mejor is None or forma.area > mejor[0]:
                mejor = (forma.area, (rep.x, rep.y))
    return mejor[1] if mejor else (0.0, 0.0)


def main() -> None:
    ap = argparse.ArgumentParser(description="Mapa provincial de pobreza (PNG).")
    ap.add_argument("--salida", type=Path, default=None)
    ap.add_argument("--dpi", type=int, default=220)
    args = ap.parse_args()
    dibujar(salida=args.salida, dpi=args.dpi)


if __name__ == "__main__":
    main()
