"""
Metadatos de variables armonizadas — fuente canónica dentro del repo tesis.

Usado por catalogo_variables.py para generar el Excel de diccionario M1/M2.
No depende de OneDrive ni de exports históricos externos.
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class VariableMeta:
    indicador: str
    categoria: str
    modulo: str
    descripcion: str
    fuente: str = "Derivado (armonización ENEMDU)"
    tipo_dato: str = "numérico"
    variable_origen: str = ""
    codigo_categoria: str = ""
    construccion: str = ""
    compatible_cpv: str = "Sí"
    notas: str = ""


def _m(
    indicador: str,
    categoria: str,
    modulo: str,
    descripcion: str,
    fuente: str = "Derivado (armonización ENEMDU)",
    tipo_dato: str = "numérico",
    variable_origen: str = "",
    codigo_categoria: str = "",
    construccion: str = "",
    compatible_cpv: str = "Sí",
    notas: str = "",
) -> VariableMeta:
    return VariableMeta(
        indicador=indicador,
        categoria=categoria,
        modulo=modulo,
        descripcion=descripcion,
        fuente=fuente,
        tipo_dato=tipo_dato,
        variable_origen=variable_origen,
        codigo_categoria=codigo_categoria,
        construccion=construccion,
        compatible_cpv=compatible_cpv,
        notas=notas,
    )


# Metadatos por variable base (nombres tal como aparecen en panel / pseudopanel).
_BASE: dict[str, VariableMeta] = {
    "agua_adecuada": _m("Agua adecuada", "Servicios", "Vivienda — ASB", "Acceso a agua adecuada según criterio INEC por área.", "ENEMDU"),
    "area_urbano": _m("Área urbana", "Territorio", "Identificación", "1 = urbano, 0 = rural.", "ENEMDU"),
    "basura": _m("Recolección de basura", "Servicios", "Vivienda — ASB", "Recolección municipal de basura.", "ENEMDU"),
    "cocina_exclusiva": _m("Cocina exclusiva", "Vivienda", "Vivienda — original", "1 = cocina exclusiva para cocinar.", "ENEMDU"),
    "def_hab": _m("Déficit habitacional", "Vivienda", "Vivienda — déficit", "1 = sin déficit; 2 = cualitativo; 3 = cuantitativo."),
    "deficit_cualitativo": _m("Déficit cualitativo", "Vivienda", "Vivienda — déficit", "1 = déficit habitacional cualitativo (recuperable)."),
    "deficit_cuantitativo": _m("Déficit cuantitativo", "Vivienda", "Vivienda — déficit", "1 = déficit habitacional cuantitativo (irrecuperable)."),
    "deficit_total": _m("Déficit habitacional total", "Vivienda", "Vivienda — déficit", "1 = déficit total (cualitativo o cuantitativo)."),
    "elec": _m("Electricidad", "Servicios", "Vivienda — ASB", "Electricidad de empresa eléctrica.", "ENEMDU"),
    "estado_pared": _m("Estado de paredes", "Vivienda", "Vivienda — original", "Estado de paredes: 1 = bueno, 2 = regular, 3 = malo.", "ENEMDU"),
    "estado_piso": _m("Estado del piso", "Vivienda", "Vivienda — original", "Estado del piso: 1 = bueno, 2 = regular, 3 = malo.", "ENEMDU"),
    "estado_techo": _m("Estado del techo", "Vivienda", "Vivienda — original", "Estado del techo: 1 = bueno, 2 = regular, 3 = malo.", "ENEMDU"),
    "hacinamiento_critico": _m("Hacinamiento crítico", "Composición del hogar", "Feature engineering", "1 = más de 3 personas por dormitorio."),
    "hogar_analfabeto": _m("Hogar con analfabetismo (IPM)", "Privación", "IPM", "1 = al menos un miembro de 15+ años analfabeto."),
    "hogar_escolaridad_prom": _m("Escolaridad promedio del hogar", "Educación", "Hogar — educación", "Años promedio de escolaridad de los miembros."),
    "hogar_escolaridad_prom_ocupados": _m("Escolaridad promedio de ocupados", "Educación", "Hogar — educación", "Años promedio de escolaridad entre miembros ocupados."),
    "hogar_max_escolaridad": _m("Escolaridad máxima del hogar", "Educación", "Hogar — educación", "Máximo de años de escolaridad entre los miembros."),
    "hogar_nivel_predominante": _m("Nivel educativo predominante", "Educación", "Hogar — educación", "Nivel educativo predominante: 1 = bajo, 2 = medio, 3 = alto."),
    "hogar_no_asiste_escuela": _m("Inasistencia escolar (IPM)", "Privación", "IPM", "1 = niño de 5–14 años no asiste a la escuela."),
    "hogar_num_adolescentes": _m("Adolescentes en el hogar", "Composición del hogar", "Hogar — demografía", "Número de miembros de 12 a 18 años."),
    "hogar_num_con_seguridad": _m("Miembros con seguridad social", "Empleo", "Hogar — laboral", "Número de miembros con seguridad social."),
    "hogar_num_estudiantes": _m("Estudiantes en el hogar", "Educación", "Hogar — actividad", "Número de miembros en condición de estudiante."),
    "hogar_num_infantes": _m("Infantes en el hogar", "Composición del hogar", "Hogar — demografía", "Número de miembros de 0 a 4 años."),
    "hogar_num_miembros": _m("Tamaño del hogar", "Composición del hogar", "Hogar — demografía", "Número total de miembros del hogar."),
    "hogar_num_ninos": _m("Niños en el hogar", "Composición del hogar", "Hogar — demografía", "Número de miembros de 5 a 11 años."),
    "hogar_ocup_gobierno": _m("Empleados públicos en el hogar", "Empleo", "Hogar — ocupación", "Número de ocupados en el sector público."),
    "hogar_ocup_patrono": _m("Patronos en el hogar", "Empleo", "Hogar — ocupación", "Número de patronos en el hogar."),
    "hogar_ocup_privado": _m("Empleados privados en el hogar", "Empleo", "Hogar — ocupación", "Número de empleados del sector privado."),
    "hogar_priv_educacion": _m("Privación educativa (IPM)", "Privación", "IPM", "1 = al menos una privación en el dominio educación."),
    "hogar_priv_trabajo": _m("Privación laboral (IPM)", "Privación", "IPM", "1 = desempleo o falta de seguridad social en el hogar."),
    "hogar_sin_seg_social": _m("Sin seguridad social (IPM)", "Privación", "IPM", "1 = al menos un miembro sin seguridad social."),
    "hogar_tasa_alfabetismo": _m("Tasa de alfabetismo del hogar", "Educación", "Hogar — educación", "Proporción de miembros de 15+ alfabetizados."),
    "hogar_tasa_desempleo": _m("Tasa de desempleo del hogar", "Empleo", "Hogar — laboral", "Proporción de desocupados entre la PEA del hogar."),
    "hogar_tasa_subocupacion": _m("Tasa de subocupación del hogar", "Empleo", "Hogar — laboral", "Proporción de subocupados en el hogar."),
    "hogar_tiene_profesional": _m("Presencia de profesional universitario", "Educación", "Hogar — educación", "1 = al menos un miembro con educación superior."),
    "indice_hacinamiento": _m("Índice de hacinamiento", "Composición del hogar", "Feature engineering", "Miembros del hogar dividido entre dormitorios."),
    "interac_educ_formalidad": _m("Interacción educación × formalidad", "Empleo", "Feature engineering", "Escolaridad promedio del hogar × proporción de formalidad."),
    "ipm_basura_inadecuada": _m("Basura inadecuada (IPM)", "Privación", "IPM", "1 = recolección de basura inadecuada."),
    "ipm_priv_count": _m("Conteo de privaciones IPM", "Privación", "Feature engineering", "Conteo ponderado de privaciones multidimensionales."),
    "jefe_categoria_ocup": _m("Categoría ocupacional del jefe", "Jefe de hogar", "Jefe de hogar", "Categoría ocupacional INEC del jefe de hogar.", "ENEMDU"),
    "jefe_condact": _m("Condición de actividad del jefe", "Jefe de hogar", "Jefe de hogar", "Condición de actividad: 1 = ocupado, 2–3 = desocupado, 4–6 = inactivo.", "ENEMDU"),
    "jefe_edad": _m("Edad del jefe de hogar", "Jefe de hogar", "Jefe de hogar", "Edad en años cumplidos del jefe de hogar.", "ENEMDU"),
    "jefe_escolaridad": _m("Escolaridad del jefe", "Jefe de hogar", "Jefe de hogar", "Años de escolaridad del jefe de hogar."),
    "jefe_etnia": _m("Etnia del jefe", "Jefe de hogar", "Jefe de hogar", "Autoidentificación étnica del jefe (código ENEMDU).", "ENEMDU"),
    "madre_soltera": _m("Madre soltera", "Composición del hogar", "Madre soltera", "1 = jefa mujer sin cónyuge con hijos en el hogar."),
    "madre_soltera_hijos": _m("Hijos de madre soltera", "Composición del hogar", "Madre soltera", "Número de hijos/hijastros si es madre soltera (0 si no)."),
    "n_servicios": _m("Número de servicios básicos", "Servicios", "Vivienda — ASB", "Conteo de servicios básicos disponibles (0–5)."),
    "nbi_priv_servicios": _m("Privación en servicios (NBI)", "Privación", "NBI", "1 = al menos una privación en servicios básicos."),
    "nbi_saneamiento_inadecuado": _m("Saneamiento inadecuado (NBI)", "Privación", "NBI", "1 = saneamiento inadecuado (pozo o descarga)."),
    "nbi_total": _m("Conteo de privaciones NBI", "Privación", "Feature engineering", "Número de privaciones de necesidades básicas insatisfechas (0–5)."),
    "num_cuartos": _m("Número de cuartos", "Vivienda", "Vivienda — original", "Total de cuartos de la vivienda.", "ENEMDU"),
    "num_dormitorios": _m("Número de dormitorios", "Vivienda", "Vivienda — original", "Dormitorios destinados a dormir.", "ENEMDU"),
    "pared": _m("Material de paredes", "Vivienda", "Vivienda — déficit", "Calidad del material de paredes: 1 = bueno, 2 = regular, 3 = deficiente.", "ENEMDU"),
    "piso": _m("Material del piso", "Vivienda", "Vivienda — déficit", "Calidad del material del piso: 1 = bueno, 2 = regular, 3 = deficiente.", "ENEMDU"),
    "prop_formalidad_hogar": _m("Proporción de formalidad", "Empleo", "Hogar — laboral", "Proporción de ocupados con empleo formal en el hogar."),
    "prop_miembros_ocupados": _m("Proporción de miembros ocupados", "Empleo", "Hogar — laboral", "Miembros ocupados / total de miembros."),
    "saneamiento": _m("Saneamiento adecuado", "Servicios", "Vivienda — ASB", "Saneamiento adecuado según criterio INEC.", "ENEMDU"),
    "servicio_higienico": _m("Tipo de servicio higiénico", "Vivienda", "Vivienda — original", "Tipo de servicio higiénico (código ENEMDU).", "ENEMDU"),
    "techo": _m("Material del techo", "Vivienda", "Vivienda — déficit", "Calidad del material del techo: 1 = bueno, 2 = regular, 3 = deficiente.", "ENEMDU"),
    "tenencia_vivienda": _m("Tenencia de la vivienda", "Vivienda", "Vivienda — original", "Modalidad de tenencia (código ENEMDU).", "ENEMDU"),
    "tipo_via": _m("Tipo de vía", "Vivienda", "Vivienda — original", "Tipo de vía de acceso a la vivienda (código ENEMDU).", "ENEMDU"),
    "tipo_vivienda": _m("Tipo de vivienda", "Vivienda", "Vivienda — original", "Tipo de vivienda (código ENEMDU).", "ENEMDU"),
    "total_dependientes": _m("Total de dependientes", "Composición del hogar", "NBI", "Personas menores de 15 o mayores de 64 años."),
    "total_hijos_hogar": _m("Total de hijos en el hogar", "Composición del hogar", "Madre soltera", "Número de hijos e hijastros en el hogar."),
    # Solo M1 — dinámica / codificación
    "ln_ingpc_lag1": _m(
        "Rezago t−1 del ingreso log. de la cohorte",
        "Dinámica",
        "Pseudopanel",
        "Logaritmo del ingreso per cápita promedio de la cohorte en el año anterior.",
        compatible_cpv="No aplica",
        construccion="ln(ingpc) cohorte en t−1",
        notas="Solo M1; rezago anual de la celda cohorte × año.",
    ),
    "ln_ingpc_lag2": _m(
        "Rezago t−2 del ingreso log. de la cohorte",
        "Dinámica",
        "Pseudopanel",
        "Logaritmo del ingreso per cápita promedio de la cohorte dos años atrás.",
        compatible_cpv="No aplica",
        construccion="ln(ingpc) cohorte en t−2",
        notas="Solo M1.",
    ),
    "cohort_te": _m(
        "Target encoding de cohorte",
        "Dinámica",
        "Pseudopanel",
        "Media histórica de ln(ingpc) por id_cohorte estimada en entrenamiento.",
        compatible_cpv="No aplica",
        construccion="Media ln(ingpc) por cohorte en train",
        notas="Absorbe nivel medio histórico; no duplica provincia/sexo/quinquenio.",
    ),
}

# Variables dummy frecuentes: padre → descripción base
_DUMMY_PARENTS: dict[str, str] = {
    "tipo_via": "Tipo de vía",
    "tipo_vivienda": "Tipo de vivienda",
    "tenencia_vivienda": "Tenencia de la vivienda",
    "servicio_higienico": "Servicio higiénico",
    "jefe_etnia": "Etnia del jefe",
    "jefe_condact": "Condición de actividad del jefe",
    "jefe_categoria_ocup": "Categoría ocupacional del jefe",
}

# Campo del cuestionario ENEMDU / CPV (armonización lite y pipeline histórico)
_ENEMDU_CAMPO: dict[str, str] = {
    "tipo_via": "vi01",
    "tipo_vivienda": "vi02",
    "num_cuartos": "vi06",
    "num_dormitorios": "vi07",
    "servicio_higienico": "vi11",
    "tenencia_vivienda": "vi14",
    "area_urbano": "area",
    "techo": "vi03a/vi03b",
    "pared": "vi05a/vi05b",
    "piso": "vi04a/vi04b",
    "def_hab": "vi03–vi05",
    "estado_techo": "vi03b",
    "estado_piso": "vi04b",
    "estado_pared": "vi05b",
    "elec": "vi12",
    "basura": "vi13",
    "saneamiento": "vi09",
    "agua_adecuada": "vi10/vi10a",
    "cocina_exclusiva": "vi07b",
    "jefe_edad": "p03",
    "jefe_escolaridad": "p10a/p10b",
    "jefe_condact": "condact",
    "jefe_categoria_ocup": "p42",
    "jefe_etnia": "p15",
}

# Etiquetas de categorías usadas en los modelos (códigos ENEMDU armonizados)
_CODE_LABELS: dict[str, dict[str, str]] = {
    "tipo_via": {
        "1": "Asfalto o cemento",
        "2": "Empedrado o adoquinado",
        "3": "Plancha o grava",
        "4": "Tierra",
        "5": "Otro",
        "6": "Fluvial",
    },
    "tipo_vivienda": {
        "1": "Casa",
        "2": "Departamento",
        "3": "Quinta vivienda",
        "4": "Rancho",
        "5": "Media agua / choza sin paredes",
        "6": "Inquilinato",
    },
    "tenencia_vivienda": {
        "1": "Propia, totalmente pagada",
        "2": "Propia, en pago",
        "3": "Arrendada",
        "4": "Prestada",
        "5": "Ocupada u otra",
    },
    "servicio_higienico": {
        "1": "Con inodoro y alcantarillado o pozo séptico",
        "2": "Letrina o inodoro sin red",
        "3": "Sin servicio higiénico",
    },
    "jefe_etnia": {
        "1": "Indígena",
        "2": "Afroecuatoriano",
        "3": "Negro",
        "4": "Mulato",
        "5": "Montubio",
        "6": "Mestizo",
        "7": "Blanco",
        "8": "Otro",
    },
    "jefe_condact": {
        "1": "Ocupado",
        "2": "Desocupado (busca trabajo)",
        "3": "Desocupado (no busca)",
        "4": "Estudiante",
        "5": "Quehaceres del hogar",
        "6": "Jubilado o rentista",
    },
    "jefe_categoria_ocup": {
        "1": "Patrón o empleador",
        "2": "Empleado/a del sector público",
        "3": "Empleado/a del sector privado",
        "4": "Jornalero/a",
        "5": "Trabajador/a por cuenta propia",
        "6": "Trabajador/a no remunerado",
    },
}

_M2_ORDINALS = frozenset(_DUMMY_PARENTS.keys())
M1_DYNAMIC = ("ln_ingpc_lag1", "ln_ingpc_lag2", "cohort_te")


def enemdu_campo(variable: str, meta: VariableMeta | None = None) -> str:
    """Campo ENEMDU asociado a la variable (directo o vía padre dummy)."""
    if variable in _ENEMDU_CAMPO:
        return _ENEMDU_CAMPO[variable]
    if meta and meta.variable_origen:
        return _ENEMDU_CAMPO.get(meta.variable_origen, "")
    return ""


def codificacion_m2(variable: str) -> str:
    if variable in _M2_ORDINALS:
        return "Código ordinal ENEMDU (variable cruda; sin expansión dummy)"
    if variable in M1_DYNAMIC:
        return "No aplica en M2"
    return "Indicador numérico a nivel hogar"


def lookup_variable_metadata(variable: str) -> VariableMeta:
    """Devuelve metadatos para una variable del panel o pseudopanel."""
    if variable in _BASE:
        return _BASE[variable]

    for parent, label in _DUMMY_PARENTS.items():
        prefix = f"{parent}_"
        if variable.startswith(prefix):
            code = variable[len(prefix):]
            code_label = _CODE_LABELS.get(parent, {}).get(code, f"código {code}")
            parent_meta = _BASE.get(parent)
            cat = parent_meta.categoria if parent_meta else "Otro"
            modulo = parent_meta.modulo if parent_meta else parent
            campo = _ENEMDU_CAMPO.get(parent, "")
            return VariableMeta(
                indicador=f"{label} — {code_label}",
                categoria=cat,
                modulo=modulo,
                descripcion=(
                    f"Dummy k−1 a nivel hogar: 1 si {label.lower()} = {code} "
                    f"({code_label}); categoría de referencia omitida."
                ),
                fuente=parent_meta.fuente if parent_meta else "Derivado (armonización ENEMDU)",
                tipo_dato="binario (0/1)",
                variable_origen=parent,
                codigo_categoria=f"{parent}={code} ({code_label})",
                construccion=f"1{{{parent}={code}}} desde {campo}" if campo else f"1{{{parent}={code}}}",
                compatible_cpv="Sí",
                notas=(
                    "En M1: proporción de hogares de la cohorte con la categoría. "
                    "En M2 el padre se usa como código ordinal, no como dummy."
                ),
            )

    # Inferencia mínima por prefijo
    cat = "Otro"
    if variable.startswith("hogar_"):
        cat = "Hogar"
    elif variable.startswith("jefe_"):
        cat = "Jefe de hogar"
    elif variable.startswith("nbi_") or variable.startswith("ipm_"):
        cat = "Privación"
    return VariableMeta(
        indicador=variable,
        categoria=cat,
        modulo="—",
        descripcion=f"Variable armonizada `{variable}` (sin ficha detallada en repo).",
        notas="Completar metadatos en variable_metadata.py si se requiere más detalle.",
    )


def metadata_to_row(meta: VariableMeta, *, variable: str) -> dict[str, str]:
    campo = enemdu_campo(variable, meta)
    notas = meta.notas
    if variable in _M2_ORDINALS and "M2" not in notas:
        notas = (
            f"{notas} M2 usa el código ordinal de {campo} sin expandir dummies."
            if notas
            else f"M2 usa el código ordinal de {campo} sin expandir dummies."
        )
    return {
        "indicador": meta.indicador,
        "variable_utilizada": variable,
        "categoria": meta.categoria,
        "modulo": meta.modulo,
        "descripcion": meta.descripcion,
        "tipo_dato": meta.tipo_dato,
        "fuente": meta.fuente,
        "campo_enemdu": campo,
        "variable_origen": meta.variable_origen,
        "codigo_categoria": meta.codigo_categoria,
        "construccion_nivel_hogar": meta.construccion,
        "compatible_cpv": meta.compatible_cpv,
        "notas": notas,
    }
