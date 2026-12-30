"""
Texto académico de construcción de indicadores (nivel hogar).

Formato uniforme (estilo nbi_total):
  definición → regla operativa → variables derivadas → ENEMDU → módulo → uso M1/M2.
"""
from __future__ import annotations

from tesis_pobreza.data.variable_construction import lookup_construction
from tesis_pobreza.data.variable_metadata import (
    M1_DYNAMIC,
    enemdu_campo,
    lookup_variable_metadata,
)

_MAX_DEPTH = 5


def _parse_insumos(insumos: str) -> list[str]:
    if not insumos or insumos.startswith("("):
        return []
    return [x.strip() for x in insumos.split(";") if x.strip()]


def _is_enemdu_leaf(text: str) -> bool:
    return text.startswith("ENEMDU:") or text.startswith("ln(") or "cohorte" in text.lower()


def _enemdu_only_fields(insumos: str) -> list[str]:
    """Campos crudos ENEMDU al final de la cadena (sin variables armonizadas)."""
    found: list[str] = []
    seen: set[str] = set()

    def walk(text: str, depth: int) -> None:
        if depth > _MAX_DEPTH:
            return
        for part in _parse_insumos(text):
            if part.startswith("ENEMDU:"):
                field = part.replace("ENEMDU:", "").strip()
                if field not in seen:
                    seen.add(field)
                    found.append(field)
            elif not _is_enemdu_leaf(part):
                sub = lookup_construction(part)
                walk(sub.variables_insumo, depth + 1)

    walk(insumos, 0)
    return found


def _immediate_derived_insumos(insumos: str) -> list[str]:
    return [p for p in _parse_insumos(insumos) if not _is_enemdu_leaf(p)]


def _formula_text(formula: str) -> str:
    return formula.rstrip(".").strip()


def _build_donde_clause(insumos: str) -> str:
    """Subcadena de construcción (insumos derivados y ENEMDU inmediatos)."""
    subs = _immediate_derived_insumos(insumos)
    if not subs:
        return ""
    clauses: list[str] = []
    for sub in subs:
        sub_constr = lookup_construction(sub)
        sub_meta = lookup_variable_metadata(sub)
        sub_label = sub_meta.indicador if sub_meta.indicador != sub else sub
        sub_formula = _formula_text(sub_constr.formula_construccion)
        grandchildren = _immediate_derived_insumos(sub_constr.variables_insumo)
        enemdu = _enemdu_only_fields(sub_constr.variables_insumo)
        if grandchildren:
            child_names = ", ".join(f"`{g}`" for g in grandchildren)
            clauses.append(
                f"`{sub}` ({sub_label}: {sub_formula}, a partir de {child_names})"
            )
        elif enemdu:
            clauses.append(
                f"`{sub}` ({sub_label}: {sub_formula}; ENEMDU: {', '.join(enemdu)})"
            )
        else:
            clauses.append(f"`{sub}` ({sub_label}: {sub_formula})")
    return "a su vez " + "; ".join(clauses)


def _explain_derived_var(var: str) -> str:
    """Una variable derivada con regla operativa y desglose de insumos."""
    meta = lookup_variable_metadata(var)
    constr = lookup_construction(var)
    label = meta.indicador if meta.indicador != var else var
    base = f"`{var}` ({label}): {_formula_text(constr.formula_construccion)}"

    donde = _build_donde_clause(constr.variables_insumo)
    enemdu_direct = [
        p.replace("ENEMDU:", "").strip()
        for p in _parse_insumos(constr.variables_insumo)
        if p.startswith("ENEMDU:")
    ]

    if donde:
        base += f"; {donde}"
    elif enemdu_direct:
        base += f"; lectura directa ENEMDU ({', '.join(enemdu_direct)})"

    return base + "."


def _format_uso_modelos(
    variable: str,
    *,
    m1: set[str] | None,
    m2: set[str] | None,
) -> str:
    m1 = m1 or set()
    m2 = m2 or set()
    meta = lookup_variable_metadata(variable)
    parent = meta.variable_origen

    in_m1 = variable in m1
    in_m2 = variable in m2
    parent_in_m2 = bool(parent and parent in m2)

    if not in_m1 and not in_m2 and not parent_in_m2:
        return "Uso en modelos fijados (XGBoost): no incluida en M1 ni M2."

    parts: list[str] = []
    if in_m1:
        rol = {
            "ln_ingpc_lag1": "rezago de ingreso (t−1)",
            "ln_ingpc_lag2": "rezago de ingreso (t−2)",
            "cohort_te": "target encoding de cohorte",
        }.get(variable, "predictor estructural")
        parts.append(f"M1 — {rol} (43 features; pseudopanel cohorte × año)")
    if in_m2:
        parts.append("M2 — predictor estructural (58 variables; hogar × año, código en panel)")
    elif parent_in_m2 and parent:
        parts.append(
            f"M2 — la variable padre `{parent}` entra como código ordinal ENEMDU "
            f"(sin dummy `{variable}`)"
        )

    return "Uso en modelos fijados (XGBoost): " + "; ".join(parts) + "."


def build_descripcion_detallada(
    variable: str,
    *,
    m1_vars: set[str] | None = None,
    m2_vars: set[str] | None = None,
) -> str:
    """Descripción completa al estilo del ejemplo nbi_total."""
    meta = lookup_variable_metadata(variable)
    constr = lookup_construction(variable)
    parts: list[str] = []

    # 1. Definición
    parts.append(meta.descripcion.rstrip(".") + ".")

    # 2. Regla operativa del indicador
    parts.append(f"Regla operativa: {_formula_text(constr.formula_construccion)}.")

    # 3. Variables derivadas (no existen así en ENEMDU cruda)
    derived_inputs = _immediate_derived_insumos(constr.variables_insumo)
    if derived_inputs:
        bloques = [_explain_derived_var(d) for d in derived_inputs]
        parts.append(
            "Variables derivadas intermedias (construidas en la armonización; "
            "no aparecen en el cuestionario ENEMDU con este nombre): "
            + " ".join(f"({i + 1}) {b}" for i, b in enumerate(bloques))
        )
    elif meta.variable_origen:
        parent_constr = lookup_construction(meta.variable_origen)
        parts.append(
            f"Variable derivada por codificación dummy a partir de `{meta.variable_origen}` "
            f"({parent_constr.formula_construccion}). "
            f"{_explain_derived_var(meta.variable_origen)}"
        )
    elif constr.variables_insumo.startswith("ENEMDU:"):
        pass  # directo ENEMDU, sin bloque derivadas
    elif not _is_enemdu_leaf(constr.variables_insumo):
        parts.append(
            "Variables derivadas intermedias: "
            + _explain_derived_var(variable).replace(f"`{variable}`", "este indicador")
        )

    # 4. Campos ENEMDU (solo cuestionario original)
    enemdu = _enemdu_only_fields(constr.variables_insumo)
    if not enemdu and meta.variable_origen:
        enemdu = _enemdu_only_fields(lookup_construction(meta.variable_origen).variables_insumo)
    if enemdu:
        parts.append(
            "Variables del cuestionario ENEMDU utilizadas (módulos persona/vivienda): "
            + "; ".join(enemdu)
            + "."
        )
    elif constr.variables_insumo.startswith("ENEMDU:"):
        campo = constr.variables_insumo.replace("ENEMDU:", "").strip()
        parts.append(
            f"Variable obtenida directamente del cuestionario ENEMDU (campo {campo})."
        )
    elif variable in M1_DYNAMIC:
        parts.append(
            "No proviene del cuestionario ENEMDU: es una feature dinámica del pseudopanel M1 "
            "(rezago o codificación de cohorte sobre ln(ingpc))."
        )

    # 5. Módulo
    if meta.modulo and meta.modulo != "—":
        parts.append(f"Módulo de construcción en la base armonizada: {meta.modulo}.")

    # 6. Uso M1 / M2
    parts.append(_format_uso_modelos(variable, m1=m1_vars, m2=m2_vars))

    return " ".join(parts)


def preview_rows(
    variables: list[str],
    *,
    m1_vars: set[str] | None = None,
    m2_vars: set[str] | None = None,
) -> list[dict[str, str]]:
    rows = []
    for var in variables:
        meta = lookup_variable_metadata(var)
        rows.append(
            {
                "indicador": meta.indicador,
                "variable_utilizada": var,
                "descripcion": build_descripcion_detallada(var, m1_vars=m1_vars, m2_vars=m2_vars),
            }
        )
    return rows
