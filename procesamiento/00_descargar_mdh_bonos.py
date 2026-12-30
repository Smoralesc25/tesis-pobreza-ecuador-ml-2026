"""
Descarga y agrega archivos CSV de Bonos y Pensiones (MIES/MDH).

Fuente: https://www.datosabiertos.gob.ec (API CKAN, usar subdominio www).
No guarda los CSV completos (~250 MB/mes): solo agrega conteos por programa.

Salida:
  01_datos/bonos/aggregados/mdh_beneficiarios_mensual.csv
  01_datos/bonos/aggregados/mdh_recursos_manifest.json

Uso:
  python 01_datos/bonos/descargar_mdh_bonos.py
  python 01_datos/bonos/descargar_mdh_bonos.py --years 2024 2025
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter
from datetime import datetime
from pathlib import Path

import pandas as pd
import requests

BASE_URL = "https://www.datosabiertos.gob.ec"
API = f"{BASE_URL}/api/3/action"
HEADERS = {"User-Agent": "Mozilla/5.0 (ENEMDU-M1 validation)"}

ROOT = Path(__file__).resolve().parent
OUT_DIR = ROOT / "aggregados"
CACHE_DIR = ROOT / "cache"

MESES = {
    "ENERO": 1, "FEBRERO": 2, "MARZO": 3, "ABRIL": 4,
    "MAYO": 5, "JUNIO": 6, "JULIO": 7, "AGOSTO": 8,
    "SEPTIEMBRE": 9, "SETIEMBRE": 9, "OCTUBRE": 10, "NOVIEMBRE": 11, "DICIEMBRE": 12,
}

PROGRAMAS_BDH = {
    "BONO DE DESARROLLO HUMANO",
    "BONO DE DESARROLLO HUMANO CON COMPONENTE VARIABLE",
}
PROGRAMAS_JGL = {"BONO JOAQUIN GALLEGOS LARA"}
PROGRAMAS_NC = PROGRAMAS_BDH | PROGRAMAS_JGL


def _get_json(path: str, **params) -> dict:
    r = requests.get(f"{API}/{path}", params=params, headers=HEADERS, verify=False, timeout=120)
    r.raise_for_status()
    out = r.json()
    if not out.get("success"):
        raise RuntimeError(out)
    return out["result"]


def discover_csv_resources(years: list[int]) -> list[dict]:
    seen: set[str] = set()
    resources: list[dict] = []

    for year in years:
        result = _get_json("package_search", q=f"bonos pensiones {year}", rows=100)
        for pkg in result["results"]:
            name = pkg["name"].lower()
            if "bonos" not in name or "pension" not in name:
                continue
            detail = _get_json("package_show", id=pkg["name"])
            for res in detail.get("resources", []):
                if res.get("format", "").upper() != "CSV":
                    continue
                res_name = res.get("name", "")
                if "DD" in res_name.upper() and "PM" not in res_name.upper():
                    continue
                url = res.get("url", "")
                if not url or url in seen:
                    continue
                meta = parse_resource_meta(res_name, url)
                if meta is None:
                    continue
                if meta["anio"] not in years:
                    continue
                seen.add(url)
                resources.append({
                    "package": pkg["name"],
                    "resource_name": res_name,
                    "url": url,
                    **meta,
                })

    resources.sort(key=lambda x: (x["anio"], x["mes"], x["resource_name"]))
    return resources


def parse_resource_meta(name: str, url: str) -> dict | None:
    text = f"{name} {url}".upper()
    year_m = re.search(r"(20\d{2})", text)
    if not year_m:
        return None
    anio = int(year_m.group(1))
    mes = None
    for label, num in MESES.items():
        if label in text:
            mes = num
            break
    if mes is None:
        return None
    return {"anio": anio, "mes": mes}


def aggregate_csv(url: str, *, cache_path: Path | None = None, chunk_size: int = 500_000, retries: int = 3) -> dict:
    counts: Counter = Counter()

    if cache_path is not None and cache_path.exists() and cache_path.stat().st_size > 1000:
        reader = pd.read_csv(
            cache_path,
            sep=";",
            usecols=["TIPOBENEFICIO"],
            encoding="utf-8-sig",
            chunksize=chunk_size,
            low_memory=True,
        )
    else:
        last_err: Exception | None = None
        for attempt in range(1, retries + 1):
            try:
                r = requests.get(url, headers=HEADERS, verify=False, stream=True, timeout=600)
                r.raise_for_status()
                if cache_path is not None:
                    cache_path.parent.mkdir(parents=True, exist_ok=True)
                    tmp = cache_path.with_suffix(".part")
                    with open(tmp, "wb") as f:
                        for chunk in r.iter_content(1024 * 1024):
                            if chunk:
                                f.write(chunk)
                    tmp.replace(cache_path)
                    reader = pd.read_csv(
                        cache_path,
                        sep=";",
                        usecols=["TIPOBENEFICIO"],
                        encoding="utf-8-sig",
                        chunksize=chunk_size,
                        low_memory=True,
                    )
                else:
                    reader = pd.read_csv(
                        r.raw,
                        sep=";",
                        usecols=["TIPOBENEFICIO"],
                        encoding="utf-8-sig",
                        chunksize=chunk_size,
                        low_memory=True,
                    )
                last_err = None
                break
            except Exception as exc:  # noqa: BLE001
                last_err = exc
                if cache_path is not None:
                    for p in (cache_path, cache_path.with_suffix(".part")):
                        if p.exists():
                            p.unlink(missing_ok=True)
                print(f"    reintento {attempt}/{retries}: {exc}")
        if last_err is not None:
            raise last_err

    for chunk in reader:
        counts.update(chunk["TIPOBENEFICIO"].value_counts().to_dict())

    n_bdh = sum(counts[p] for p in PROGRAMAS_BDH)
    n_jgl = sum(counts[p] for p in PROGRAMAS_JGL)
    return {
        "n_registros": int(sum(counts.values())),
        "n_bdh": int(n_bdh),
        "n_jgl": int(n_jgl),
        "n_nc": int(n_bdh + n_jgl),
        "n_otros": int(sum(counts.values()) - n_bdh - n_jgl),
        "programas": dict(counts),
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--years", nargs="+", type=int, default=list(range(2021, 2026)))
    parser.add_argument("--force", action="store_true", help="Reprocesar meses ya agregados")
    args = parser.parse_args()

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    CACHE_DIR.mkdir(parents=True, exist_ok=True)

    resources = discover_csv_resources(args.years)
    manifest_path = OUT_DIR / "mdh_recursos_manifest.json"
    manifest_path.write_text(
        json.dumps({"fecha": datetime.now().isoformat(), "recursos": resources}, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    print(f"Recursos CSV encontrados: {len(resources)}")

    out_csv = OUT_DIR / "mdh_beneficiarios_mensual.csv"
    prev = pd.read_csv(out_csv) if out_csv.exists() else pd.DataFrame()
    if not prev.empty and not args.force:
        done = set(zip(prev["anio"].astype(int), prev["mes"].astype(int)))
    else:
        done = set()

    rows: list[dict] = list(prev.to_dict("records")) if not prev.empty else []
    for i, res in enumerate(resources, 1):
        key = (res["anio"], res["mes"])
        if key in done and not args.force:
            print(f"[{i}/{len(resources)}] skip {res['anio']}-{res['mes']:02d}")
            continue
        print(f"[{i}/{len(resources)}] agregando {res['anio']}-{res['mes']:02d} ...")
        cache_path = CACHE_DIR / f"mdh_{res['anio']}_{res['mes']:02d}.csv"
        agg = aggregate_csv(res["url"], cache_path=cache_path)
        row = {
            "anio": res["anio"],
            "mes": res["mes"],
            "resource_name": res["resource_name"],
            "url": res["url"],
            **{k: agg[k] for k in ("n_registros", "n_bdh", "n_jgl", "n_nc", "n_otros")},
        }
        rows = [r for r in rows if (int(r["anio"]), int(r["mes"])) != key]
        rows.append(row)
        out = pd.DataFrame(rows).sort_values(["anio", "mes"]).drop_duplicates(["anio", "mes"], keep="last")
        out.to_csv(out_csv, index=False)

    if not rows:
        print("Sin cambios.")
        return

    out = pd.DataFrame(rows).sort_values(["anio", "mes"]).drop_duplicates(["anio", "mes"], keep="last")
    out.to_csv(out_csv, index=False)
    print(f"Guardado: {out_csv} ({len(out)} filas)")


if __name__ == "__main__":
    main()
