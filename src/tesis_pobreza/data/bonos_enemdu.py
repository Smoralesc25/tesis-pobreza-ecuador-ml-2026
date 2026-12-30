"""Extracción de bonos no contributivos (BDH/JGL) a nivel hogar desde ENEMDU personas."""
from __future__ import annotations

import pandas as pd

from tesis_pobreza.paths import PROCESSED_DIR, RUTA_BONOS_HOGAR, RUTA_ENEMDU_PERSONAS


def build_bonos_hogar(
    *,
    save_path: str | None = str(RUTA_BONOS_HOGAR),
) -> pd.DataFrame:
    """
    Agrega montos BDH (p75/p76) y JGL (p77/p78) por hogar.

    Convención INEC: p75/p77 = 1 recibe, 2 no recibe.
    """
    cols = ["id_hogar", "periodo", "p75", "p76", "p77", "p78", "fexp"]
    df = pd.read_parquet(RUTA_ENEMDU_PERSONAS, columns=cols)
    for c in ("p75", "p76", "p77", "p78", "fexp"):
        df[c] = pd.to_numeric(df[c], errors="coerce")

    df["bono_bdh_mes"] = df["p76"].where(df["p75"] == 1, 0).clip(lower=0)
    df["bono_jgl_mes"] = df["p78"].where(df["p77"] == 1, 0).clip(lower=0)
    df["bono_nc_mes_persona"] = df["bono_bdh_mes"] + df["bono_jgl_mes"]
    df["recibe_bdh"] = (df["p75"] == 1).astype(int)
    df["recibe_jgl"] = (df["p77"] == 1).astype(int)

    out = (
        df.groupby(["id_hogar", "periodo"], as_index=False)
        .agg(
            bono_bdh_hogar_mes=("bono_bdh_mes", "sum"),
            bono_jgl_hogar_mes=("bono_jgl_mes", "sum"),
            bono_nc_hogar_mes=("bono_nc_mes_persona", "sum"),
            n_benef_bdh=("recibe_bdh", "sum"),
            n_benef_jgl=("recibe_jgl", "sum"),
            hogar_num_miembros=("p75", "size"),
            fexp=("fexp", "first"),
        )
    )
    out["recibe_bono_nc"] = (
        (out["n_benef_bdh"] > 0) | (out["n_benef_jgl"] > 0)
    ).astype(int)
    out["hogar_num_miembros"] = out["hogar_num_miembros"].clip(lower=1)
    out["bono_nc_pc"] = out["bono_nc_hogar_mes"] / out["hogar_num_miembros"]
    out["bono_bdh_pc"] = out["bono_bdh_hogar_mes"] / out["hogar_num_miembros"]
    out["bono_jgl_pc"] = out["bono_jgl_hogar_mes"] / out["hogar_num_miembros"]
    out["anio"] = out["periodo"].astype(str).str[:4].astype(int)

    if save_path:
        path = save_path if isinstance(save_path, str) else str(save_path)
        PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
        out.to_parquet(path, index=False)
        print(f"Bonos hogar -> {path} ({len(out):,} filas)")
    return out
