"""
Registro de construcción de indicadores armonizados (nivel hogar).

Documenta, para cada variable del modelo, los insumos inmediatos y la fórmula.
Basado en la armonización del pipeline histórico (R) y su réplica lite en
`enemdu2026_lite.py`. Los campos ENEMDU se listan cuando el insumo es directo
del cuestionario.
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class VariableConstruction:
    variables_insumo: str
    formula_construccion: str


# insumos: variables armonizadas o campos ENEMDU (prefijo «ENEMDU:»)
_CONSTRUCTION: dict[str, VariableConstruction] = {
    # --- Servicios básicos (ASB) ---
    "elec": VariableConstruction("ENEMDU: vi12", "1 si vi12 = empresa eléctrica."),
    "cocina_exclusiva": VariableConstruction("ENEMDU: vi07b", "1 si vi07b = cocina exclusiva."),
    "basura": VariableConstruction("ENEMDU: vi13", "1 si vi13 = recolección municipal."),
    "saneamiento": VariableConstruction("ENEMDU: vi09; area", "Saneamiento adecuado según área (urbano/rural)."),
    "agua_adecuada": VariableConstruction("ENEMDU: vi10; vi10a; area", "Acceso a agua adecuada según área."),
    "n_servicios": VariableConstruction(
        "elec; cocina; basura; saneamiento; agua_adecuada",
        "Suma de los cinco servicios básicos (0–5).",
    ),
    # --- Vivienda: materiales y estado ---
    "techo": VariableConstruction("ENEMDU: vi03a; vi03b", "Calidad del material del techo (1 bueno, 2 regular, 3 deficiente)."),
    "pared": VariableConstruction("ENEMDU: vi05a; vi05b", "Calidad del material de paredes (1–3)."),
    "piso": VariableConstruction("ENEMDU: vi04a; vi04b", "Calidad del material del piso (1–3)."),
    "def_hab": VariableConstruction("techo; pared; piso", "1 sin déficit; 2 cualitativo; 3 cuantitativo."),
    "deficit_total": VariableConstruction("def_hab", "1 si def_hab ≥ 2."),
    "deficit_cualitativo": VariableConstruction("def_hab", "1 si def_hab = 2."),
    "deficit_cuantitativo": VariableConstruction("def_hab", "1 si def_hab = 3."),
    "estado_techo": VariableConstruction("ENEMDU: vi03b", "Estado del techo (1 bueno, 2 regular, 3 malo)."),
    "estado_piso": VariableConstruction("ENEMDU: vi04b", "Estado del piso (1–3)."),
    "estado_pared": VariableConstruction("ENEMDU: vi05b", "Estado de paredes (1–3)."),
    "num_cuartos": VariableConstruction("ENEMDU: vi06", "Total de cuartos de la vivienda."),
    "num_dormitorios": VariableConstruction("ENEMDU: vi07", "Dormitorios destinados a dormir."),
    "tipo_via": VariableConstruction("ENEMDU: vi01", "Tipo de vía de acceso."),
    "tipo_vivienda": VariableConstruction("ENEMDU: vi02", "Tipo de vivienda."),
    "servicio_higienico": VariableConstruction("ENEMDU: vi11", "Tipo de servicio higiénico."),
    "tenencia_vivienda": VariableConstruction("ENEMDU: vi14", "Modalidad de tenencia."),
    "area_urbano": VariableConstruction("ENEMDU: area", "1 = urbano; 0 = rural."),
    # --- Jefe de hogar ---
    "jefe_edad": VariableConstruction("ENEMDU: p03 (jefe)", "Edad del jefe de hogar (p04 = 1)."),
    "jefe_escolaridad": VariableConstruction("ENEMDU: p10a; p10b (jefe)", "Años de escolaridad del jefe."),
    "jefe_condact": VariableConstruction("ENEMDU: condact (jefe)", "Condición de actividad del jefe."),
    "jefe_categoria_ocup": VariableConstruction("ENEMDU: p42 (jefe)", "Categoría ocupacional del jefe."),
    "jefe_etnia": VariableConstruction("ENEMDU: p15 (jefe)", "Autoidentificación étnica del jefe."),
    # --- Agregados hogar (personas) ---
    "hogar_num_miembros": VariableConstruction("ENEMDU: p03 (todos los miembros)", "Conteo de miembros del hogar."),
    "hogar_num_infantes": VariableConstruction("ENEMDU: p03", "Miembros con edad < 5 años."),
    "hogar_num_ninos": VariableConstruction("ENEMDU: p03", "Miembros con edad 5–11 años."),
    "hogar_num_adolescentes": VariableConstruction("ENEMDU: p03", "Miembros con edad 12–18 años."),
    "hogar_num_estudiantes": VariableConstruction("ENEMDU: p36", "Miembros con p36 = estudiante."),
    "hogar_escolaridad_prom": VariableConstruction(
        "ENEMDU: p10a; p10b (todos los miembros)",
        "Promedio de años de escolaridad en el hogar.",
    ),
    "hogar_escolaridad_prom_ocupados": VariableConstruction(
        "ENEMDU: p10a; p10b (miembros ocupados)",
        "Promedio de escolaridad entre miembros con empleo = 1.",
    ),
    "hogar_max_escolaridad": VariableConstruction(
        "ENEMDU: p10a; p10b",
        "Máximo de años de escolaridad en el hogar.",
    ),
    "hogar_tiene_profesional": VariableConstruction(
        "ENEMDU: p10a (todos los miembros)",
        "1 si algún miembro tiene p10a ≥ 8 (superior).",
    ),
    "hogar_tasa_alfabetismo": VariableConstruction(
        "ENEMDU: p10a; p03",
        "Proporción de miembros de 15+ alfabetizados.",
    ),
    "hogar_nivel_predominante": VariableConstruction(
        "ENEMDU: p10a",
        "Moda del nivel educativo (1 bajo, 2 medio, 3 alto).",
    ),
    "hogar_num_con_seguridad": VariableConstruction(
        "ENEMDU: p61b1",
        "Miembros con p61b1 ∈ {1,2,3,4} (seguridad social).",
    ),
    "prop_formalidad_hogar": VariableConstruction(
        "ENEMDU: empleo; p61b1",
        "Ocupados formales / total ocupados del hogar.",
    ),
    "prop_miembros_ocupados": VariableConstruction(
        "ENEMDU: empleo",
        "Miembros ocupados / total de miembros.",
    ),
    "hogar_tasa_desempleo": VariableConstruction(
        "ENEMDU: condact",
        "Desocupados / PEA del hogar.",
    ),
    "hogar_tasa_subocupacion": VariableConstruction(
        "ENEMDU: condact; p45; p47a",
        "Subocupados / ocupados del hogar.",
    ),
    "hogar_ocup_gobierno": VariableConstruction("ENEMDU: empleo; p42", "Conteo de empleados públicos."),
    "hogar_ocup_privado": VariableConstruction("ENEMDU: empleo; p42", "Conteo de empleados privados."),
    "hogar_ocup_patrono": VariableConstruction("ENEMDU: empleo; p42", "Conteo de patronos."),
    # --- Composición / demografía ---
    "total_dependientes": VariableConstruction(
        "hogar_num_infantes; hogar_num_ninos; hogar_num_adolescentes; hogar_num_adultos_mayores",
        "Personas < 15 o > 64 años.",
    ),
    "total_hijos_hogar": VariableConstruction(
        "hogar_num_infantes; hogar_num_ninos",
        "Suma de infantes y niños.",
    ),
    "indice_hacinamiento": VariableConstruction(
        "hogar_num_miembros; num_dormitorios",
        "hogar_num_miembros / num_dormitorios.",
    ),
    "hacinamiento_critico": VariableConstruction(
        "indice_hacinamiento",
        "1 si indice_hacinamiento > 3.",
    ),
    "madre_soltera": VariableConstruction(
        "ENEMDU: p02; p04; estado civil (jefa)",
        "1 si jefa mujer sin cónyuge con hijos en el hogar.",
    ),
    "madre_soltera_hijos": VariableConstruction(
        "madre_soltera; total_hijos_hogar",
        "Número de hijos si madre_soltera = 1; 0 en caso contrario.",
    ),
    # --- Privación NBI / IPM ---
    "nbi_priv_servicios": VariableConstruction("n_servicios", "1 si n_servicios < 3."),
    "hogar_priv_educacion": VariableConstruction(
        "hogar_tasa_alfabetismo",
        "1 si hogar_tasa_alfabetismo < 0,9.",
    ),
    "hogar_sin_seg_social": VariableConstruction(
        "prop_formalidad_hogar",
        "1 si prop_formalidad_hogar < 0,5.",
    ),
    "hogar_priv_trabajo": VariableConstruction(
        "hogar_tasa_desempleo",
        "1 si hogar_tasa_desempleo > 0.",
    ),
    "nbi_saneamiento_inadecuado": VariableConstruction("saneamiento", "1 − saneamiento."),
    "ipm_basura_inadecuada": VariableConstruction("basura", "1 − basura."),
    "nbi_total": VariableConstruction(
        "nbi_priv_servicios; deficit_total; hacinamiento_critico; hogar_priv_educacion",
        "Suma de privaciones NBI (conteo 0–4 en armonización lite; 0–5 en pipeline completo).",
    ),
    "ipm_priv_count": VariableConstruction(
        "nbi_total",
        "Conteo de privaciones multidimensionales; en armonización lite = nbi_total.",
    ),
    "hogar_no_asiste_escuela": VariableConstruction(
        "ENEMDU: p03; p10a; p36",
        "1 si algún niño 5–14 años no asiste a la escuela (dominio educación IPM).",
    ),
    "hogar_analfabeto": VariableConstruction(
        "ENEMDU: p03; p10a",
        "1 si algún miembro de 15+ años es analfabeto (dominio educación IPM).",
    ),
    # --- Interacciones ---
    "interac_educ_formalidad": VariableConstruction(
        "hogar_escolaridad_prom; prop_formalidad_hogar",
        "hogar_escolaridad_prom × prop_formalidad_hogar.",
    ),
    # --- Dummies k−1 (M1) ---
    "tipo_via_3": VariableConstruction("tipo_via", "1(tipo_via = 3)."),
    "tipo_vivienda_2": VariableConstruction("tipo_vivienda", "1(tipo_vivienda = 2)."),
    "tipo_vivienda_5": VariableConstruction("tipo_vivienda", "1(tipo_vivienda = 5)."),
    "jefe_etnia_6": VariableConstruction("jefe_etnia", "1(jefe_etnia = 6)."),
    "jefe_categoria_ocup_3": VariableConstruction("jefe_categoria_ocup", "1(jefe_categoria_ocup = 3)."),
    "jefe_condact_1": VariableConstruction("jefe_condact", "1(jefe_condact = 1)."),
    # --- Dinámica M1 (pseudopanel) ---
    "ln_ingpc_lag1": VariableConstruction(
        "ln(ingpc) de la cohorte en t−1",
        "Rezago anual del log-ingreso per cápita promedio de la celda cohorte × año.",
    ),
    "ln_ingpc_lag2": VariableConstruction(
        "ln(ingpc) de la cohorte en t−2",
        "Segundo rezago anual del log-ingreso de la cohorte.",
    ),
    "cohort_te": VariableConstruction(
        "id_cohorte; ln(ingpc) en entrenamiento",
        "Media histórica de ln(ingpc) por id_cohorte estimada en train.",
    ),
}


def lookup_construction(variable: str) -> VariableConstruction:
    """Devuelve insumos y fórmula; infiere dummies {padre}_{codigo} si aplica."""
    if variable in _CONSTRUCTION:
        return _CONSTRUCTION[variable]

    for parent in (
        "tipo_via", "tipo_vivienda", "tenencia_vivienda", "servicio_higienico",
        "jefe_etnia", "jefe_condact", "jefe_categoria_ocup",
    ):
        prefix = f"{parent}_"
        if variable.startswith(prefix):
            code = variable[len(prefix):]
            return VariableConstruction(
                parent,
                f"1({parent} = {code}); dummy k−1 a nivel hogar.",
            )

    campo = variable
    return VariableConstruction(
        f"(indicador directo: {variable})",
        f"Variable armonizada `{variable}` sin registro de insumos en el repo.",
    )


def list_construction_variables() -> list[str]:
    """Variables con registro explícito de construcción en el repo."""
    return sorted(_CONSTRUCTION.keys())
