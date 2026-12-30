# Genera diccionario / catalogo del pseudopanel M1 (05_pseudopanel_mensual.parquet)

suppressPackageStartupMessages({
  library(dplyr)
  library(readr)
})

source("03_modelo_cohortes_M1/R/vars_compuestas_m1.R", local = TRUE)

#' Reglas de agregacion cohorte x mes (script 05)
regla_agregacion <- function(tipo) {
  switch(
    tipo,
    metadato = "No se agrega; identifica la celda cohorte x mes.",
    target = "Promedio ponderado del ingreso per capita hogar (USD): sum(ingpc_i * fexp_i) / sum(fexp_i).",
    endogena = "Promedio ponderado del indicador binario de pobreza (proporcion de hogares pobres en la cohorte-mes).",
    continua = "Promedio ponderado: sum(x_i * fexp_i) / sum(fexp_i).",
    binaria = "Proporcion ponderada de hogares con x=1: sum(x_i * fexp_i) / sum(fexp_i), rango [0,1].",
    ordinal = paste0(
      "Promedio ponderado del codigo categorico ordinal: sum(codigo_i * fexp_i) / sum(fexp_i). ",
      "No es una categoria ENEMDU valida; es un indice agregado de la cohorte-mes."
    ),
    dummy_nominal = paste0(
      "Proporcion ponderada en cohorte-mes: sum(dummy_i * fexp_i) / sum(fexp_i). ",
      "Dummy k-1 a nivel hogar; categoria de referencia omitida."
    ),
    "Ver script 05."
  )
}

#' Interpretacion del valor en la celda pseudopanel
interpretacion_cohorte <- function(tipo, variable = NA_character_) {
  switch(
    tipo,
    metadato = if (variable == "id_cohorte") {
      paste0(
        "Identificador unico: quinquenio_nacimiento_jefe _ sexo_jefe _ cod_provincia. ",
        "Ej: 1965-1969_1_17 = jefes hombres nacidos 1965-69 en provincia 17. ",
        "Absorbe efecto fijo de cohorte (no se duplica provincia/sexo en X)."
      )
    } else if (variable == "periodo") {
      "Mes de la encuesta ENEMDU (YYYYMM)."
    } else if (variable == "t") {
      "Indice temporal: meses transcurridos desde enero 2021 (202101 -> t=1)."
    } else if (variable == "n_hogares_muestra") {
      "Numero de hogares muestra en la celda (sin ponderar)."
    } else if (variable == "n_hogares_poblacion") {
      "Suma de factores de expansion fexp en la celda (peso poblacional)."
    } else {
      "Variable estructural del pseudopanel."
    },
    target = "Ingreso per capita promedio de la cohorte en ese mes (USD). EDA y modelo usan ln(ingpc).",
    endogena = "Proporcion de hogares de la cohorte-mes bajo linea/indice de pobreza. Excluida como predictor (endogena).",
    continua = "Promedio de la magnitud en los hogares de la cohorte (ej. anios escolaridad, conteos).",
    binaria = "Fraccion de hogares de la cohorte-mes con la condicion (0 a 1).",
    ordinal = "Indice entre los codigos originales; valores intermedios indican mezcla de categorias en la cohorte.",
    dummy_nominal = "Fraccion de hogares de la cohorte-mes en la categoria (respecto a referencia k-1 omitida).",
    NA_character_
  )
}

generar_catalogo_pseudopanel <- function(
    ruta_pp = "03_modelo_cohortes_M1/outputs/05_pseudopanel_mensual.parquet",
    ruta_csv = "03_modelo_cohortes_M1/outputs/05_diccionario_pseudopanel.csv",
    ruta_xlsx = "03_modelo_cohortes_M1/outputs/05_diccionario_pseudopanel.xlsx",
    exportar_xlsx = TRUE) {

  if (!requireNamespace("arrow", quietly = TRUE)) stop("Instale arrow.")
  if (exportar_xlsx && !requireNamespace("openxlsx", quietly = TRUE)) {
    warning("openxlsx no instalado; solo se exportara CSV.")
    exportar_xlsx <- FALSE
  }

  pp <- arrow::read_parquet(ruta_pp)
  vars_pp <- names(pp)

  # --- Metadatos del pseudopanel (no vienen de 03_base) ---
  meta <- tibble::tribble(
    ~variable, ~modulo, ~descripcion, ~fuente, ~tipo_variable, ~construccion_nivel_hogar, ~categorias_codigos, ~unidad, ~rol_eda, ~eligible_m1, ~script_modulo, ~notas,
    "id_cohorte", "Pseudopanel - Identificacion", "Identificador de cohorte Deaton", "Derivado", "metadato", "paste(quinquenio_nacimiento_jefe, sexo_jefe, cod_provincia) desde f_enemdu_cohortes.R", "sexo: 1=hombre, 2=mujer; provincia: codigo INEC 01-24", "texto", "Identificador / EF", "No", "f_enemdu_cohortes.R", "Unidad de analisis M1; no es predictor",
    "periodo", "Pseudopanel - Identificacion", "Mes de la encuesta", "ENEMDU", "metadato", "Periodo original del hogar en ENEMDU", "YYYYMM", "fecha", "Identificador temporal", "No", "03_generar_base_entrenamiento.R", NA,
    "anio", "Pseudopanel - Identificacion", "Anio calendario del periodo", "Derivado", "metadato", "substr(periodo, 1, 4)", NA, "anio", "Identificador temporal", "No", "05_M1_pseudopanel_mensual.R", NA,
    "mes", "Pseudopanel - Identificacion", "Mes calendario del periodo", "Derivado", "metadato", "substr(periodo, 5, 6)", "1-12", "mes", "Identificador temporal", "No", "05_M1_pseudopanel_mensual.R", NA,
    "t", "Pseudopanel - Identificacion", "Tendencia temporal (meses desde ene-2021)", "Derivado", "metadato", "(anio - 2021) * 12 + mes", NA, "meses", "Tendencia en modelo", "No (va aparte)", "05_M1_pseudopanel_mensual.R", "Entra al modelo M1 como tendencia comum",
    "n_hogares_muestra", "Pseudopanel - Identificacion", "Hogares muestra en la celda", "Derivado", "metadato", "n() al colapsar por cohorte x periodo", NA, "conteo", "Diagnostico muestral", "No", "05_M1_pseudopanel_mensual.R", "No ponderado",
    "n_hogares_poblacion", "Pseudopanel - Identificacion", "Peso poblacional total de la celda", "Derivado", "metadato", "sum(fexp) al colapsar por cohorte x periodo", NA, "fexp", "Diagnostico muestral", "No", "05_M1_pseudopanel_mensual.R", "Suma de factores de expansion"
  )

  # --- Diccionario nivel hogar (hereda logica de 04_catalogo_base_entrenamiento.R) ---
  base_dict <- tibble::tribble(
    ~variable, ~modulo, ~descripcion, ~fuente, ~tipo_variable, ~construccion_nivel_hogar, ~categorias_codigos, ~unidad, ~rol_eda, ~eligible_m1, ~script_modulo, ~notas,
    "n_servicios", "Vivienda - ASB", "Numero de servicios basicos disponibles", "Derivado", "continua", "Suma de indicadores elec, cocina, basura, saneamiento, agua_adecuada", "0 a 5", "conteo", "Predictor candidato", "Si", "f_enemdu_asb.R", NA,
    "num_cuartos", "Vivienda - Original", "Numero de cuartos totales", "ENEMDU", "continua", "vi07", NA, "conteo", "Predictor candidato", "Si", "f_enemdu_vivienda_original.R", NA,
    "num_dormitorios", "Vivienda - Original", "Numero de dormitorios", "ENEMDU", "continua", "vi08", NA, "conteo", "Predictor candidato", "Si", "f_enemdu_vivienda_original.R", NA,
    "hogar_num_miembros", "Hogar - Demografia", "Total de miembros del hogar", "Derivado", "continua", "Conteo de personas en el hogar", NA, "personas", "Predictor candidato", "Si", "f_enemdu_agregados_hogar.R", NA,
    "hogar_num_infantes", "Hogar - Demografia", "Miembros 0-4 anos", "Derivado", "continua", "Conteo por rango etario", NA, "personas", "Predictor candidato", "Si", "f_enemdu_agregados_hogar.R", NA,
    "hogar_num_ninos", "Hogar - Demografia", "Miembros 5-11 anos", "Derivado", "continua", "Conteo por rango etario", NA, "personas", "Predictor candidato", "Si", "f_enemdu_agregados_hogar.R", NA,
    "hogar_num_adolescentes", "Hogar - Demografia", "Miembros 12-18 anos", "Derivado", "continua", "Conteo por rango etario", NA, "personas", "Predictor candidato", "Si", "f_enemdu_agregados_hogar.R", NA,
    "hogar_num_adultos_mayores", "Hogar - Demografia", "Miembros 65+ anos", "Derivado", "continua", "Conteo por rango etario", NA, "personas", "Predictor candidato", "Si", "f_enemdu_agregados_hogar.R", NA,
    "tasa_dependencia_ratio", "Hogar - Demografia", "Dependientes / total miembros", "Derivado", "continua", "(infantes+ninos+adolescentes+adultos_mayores) / miembros", "0-1", "proporcion", "Predictor candidato", "Si", "f_enemdu_agregados_hogar.R", NA,
    "hogar_escolaridad_prom", "Hogar - Educacion", "Anios promedio de escolaridad", "Derivado", "continua", "Promedio de anios escolaridad de miembros", NA, "anios", "Predictor candidato", "Si", "f_enemdu_educacion.R", "Alta correlacion con ingreso",
    "hogar_escolaridad_prom_ocupados", "Hogar - Educacion", "Escolaridad promedio de ocupados", "Derivado", "continua", "Promedio entre miembros ocupados", NA, "anios", "Predictor candidato", "Si", "f_enemdu_educacion.R", NA,
    "hogar_max_escolaridad", "Hogar - Educacion", "Maximo anios escolaridad en hogar", "Derivado", "continua", "max escolaridad miembros", NA, "anios", "Predictor candidato", "Si", "f_enemdu_educacion.R", NA,
    "hogar_tasa_alfabetismo", "Hogar - Educacion", "Proporcion alfabetos 15+", "Derivado", "continua", "Alfabeticos / miembros 15+", "0-1", "proporcion", "Predictor candidato", "Si", "f_enemdu_educacion.R", NA,
    "hogar_tasa_ninis", "Hogar - Educacion", "Proporcion NINI 15-24", "Derivado", "continua", "Jovenes sin estudio ni trabajo / jovenes 15-24", "0-1", "proporcion", "Predictor candidato", "Si", "f_enemdu_educacion.R", NA,
    "hogar_total_ocupados", "Hogar - Laboral", "Numero de ocupados", "Derivado", "continua", "Conteo miembros ocupados", NA, "personas", "Predictor candidato", "Si", "f_enemdu_laboral.R", NA,
    "prop_miembros_ocupados", "Hogar - Laboral", "Ocupados / miembros", "Derivado", "continua", "hogar_total_ocupados / hogar_num_miembros", "0-1", "proporcion", "Predictor candidato", "Si", "f_enemdu_laboral.R", NA,
    "hogar_diversidad_laboral", "Hogar - Laboral", "Categorias ocupacionales distintas", "Derivado", "continua", "Conteo categorias unicas", NA, "conteo", "Predictor candidato", "Si", "f_enemdu_laboral.R", NA,
    "hogar_num_con_seguridad", "Hogar - Laboral", "Miembros con seguridad social", "Derivado", "continua", "Conteo", NA, "personas", "Predictor candidato", "Si", "f_enemdu_laboral.R", NA,
    "prop_formalidad_hogar", "Hogar - Laboral", "Proporcion empleo formal", "Derivado", "continua", "Ocupados formales / ocupados", "0-1", "proporcion", "Predictor candidato", "Si", "f_enemdu_laboral.R", NA,
    "hogar_tasa_desempleo", "Hogar - Laboral", "Tasa desempleo hogar", "Derivado", "continua", "Desocupados / fuerza de trabajo", "0-1", "proporcion", "Predictor candidato", "Si", "f_enemdu_laboral.R", NA,
    "hogar_tasa_informalidad", "Hogar - Laboral", "Informalidad INEC", "Derivado", "continua", "Informales / ocupados", "0-1", "proporcion", "Predictor candidato", "Si", "f_enemdu_laboral.R", NA,
    "hogar_tasa_informalidad_oit", "Hogar - Laboral", "Informalidad OIT", "Derivado", "continua", "Definicion ampliada OIT", "0-1", "proporcion", "Predictor candidato", "Si", "f_enemdu_laboral.R", NA,
    "hogar_tasa_subocupacion", "Hogar - Laboral", "Subocupacion", "Derivado", "continua", "Subocupados / ocupados", "0-1", "proporcion", "Predictor candidato", "Si", "f_enemdu_laboral.R", NA,
    "hogar_num_rentistas", "Hogar - Actividad", "Rentistas", "Derivado", "continua", "Conteo condact rentista", NA, "personas", "Predictor candidato", "Si", "f_enemdu_ocupacion_hogar.R", NA,
    "hogar_num_jubilados", "Hogar - Actividad", "Jubilados", "Derivado", "continua", "Conteo", NA, "personas", "Predictor candidato", "Si", "f_enemdu_ocupacion_hogar.R", NA,
    "hogar_num_estudiantes", "Hogar - Actividad", "Estudiantes", "Derivado", "continua", "Conteo", NA, "personas", "Predictor candidato", "Si", "f_enemdu_ocupacion_hogar.R", NA,
    "hogar_num_amas_casa", "Hogar - Actividad", "Amas de casa", "Derivado", "continua", "Conteo", NA, "personas", "Predictor candidato", "Si", "f_enemdu_ocupacion_hogar.R", NA,
    "hogar_num_discapacidad", "Hogar - Actividad", "Personas con discapacidad", "Derivado", "continua", "Conteo", NA, "personas", "Predictor candidato", "Si", "f_enemdu_agregados_hogar.R", NA,
    "hogar_num_otra_actividad", "Hogar - Actividad", "Otra actividad", "Derivado", "continua", "Conteo", NA, "personas", "Predictor candidato", "Si", "f_enemdu_ocupacion_hogar.R", NA,
    "hogar_ocup_gobierno", "Hogar - Ocupacion", "Empleados sector publico", "Derivado", "continua", "Conteo categoria ocupacional", NA, "personas", "Predictor candidato", "Si", "f_enemdu_ocupacion_hogar.R", NA,
    "hogar_ocup_privado", "Hogar - Ocupacion", "Empleados sector privado", "Derivado", "continua", "Conteo", NA, "personas", "Predictor candidato", "Si", "f_enemdu_ocupacion_hogar.R", NA,
    "hogar_ocup_jornalero", "Hogar - Ocupacion", "Jornaleros", "Derivado", "continua", "Conteo", NA, "personas", "Predictor candidato", "Si", "f_enemdu_ocupacion_hogar.R", NA,
    "hogar_ocup_patrono", "Hogar - Ocupacion", "Patronos", "Derivado", "continua", "Conteo", NA, "personas", "Predictor candidato", "Si", "f_enemdu_ocupacion_hogar.R", NA,
    "hogar_ocup_cuenta_propia", "Hogar - Ocupacion", "Cuenta propia", "Derivado", "continua", "Conteo", NA, "personas", "Predictor candidato", "Si", "f_enemdu_ocupacion_hogar.R", NA,
    "hogar_ocup_hogar_no_rem", "Hogar - Ocupacion", "Trabajo hogar no remunerado", "Derivado", "continua", "Conteo", NA, "personas", "Predictor candidato", "Si", "f_enemdu_ocupacion_hogar.R", NA,
    "hogar_ocup_domestico", "Hogar - Ocupacion", "Empleados domesticos", "Derivado", "continua", "Conteo", NA, "personas", "Predictor candidato", "Si", "f_enemdu_ocupacion_hogar.R", NA,
    "jefe_edad", "Jefe hogar", "Edad del jefe", "ENEMDU", "continua", "p03 del jefe de hogar", NA, "anios", "Predictor candidato", "Si", "f_enemdu_jefe_hogar.R", "Varia dentro de cohorte por mes",
    "jefe_escolaridad", "Jefe hogar", "Anios escolaridad del jefe", "Derivado", "continua", "Anios escolaridad jefe", NA, "anios", "Predictor candidato", "Si", "f_enemdu_educacion.R", NA,
    "jefe_experiencia_pot", "Jefe hogar", "Experiencia potencial laboral", "Derivado", "continua", "jefe_edad - jefe_escolaridad - 6", NA, "anios", "Predictor candidato", "Si", "f_enemdu_jefe_hogar.R", NA,
    "total_dependientes", "NBI", "Dependientes economicos", "Derivado", "continua", "Miembros <15 o >64", NA, "personas", "Predictor candidato", "Si", "f_enemdu_nbi.R", NA,
    "razon_dependencia", "NBI", "Dependientes por ocupado", "Derivado", "continua", "total_dependientes / total_ocupados", NA, "ratio", "Predictor candidato", "Si", "f_enemdu_nbi.R", NA,
    "madre_soltera_hijos", "Madre soltera", "Hijos si jefa madre soltera", "Derivado", "continua", "Conteo hijos/hijastros si madre_soltera=1", NA, "personas", "Predictor candidato", "Si", "f_enemdu_madre_soltera.R", NA,
    "total_hijos_hogar", "Madre soltera", "Total hijos e hijastros", "Derivado", "continua", "Conteo", NA, "personas", "Predictor candidato", "Si", "f_enemdu_madre_soltera.R", NA,
    "indice_hacinamiento", "Feature engineering", "Personas por dormitorio", "Derivado", "continua", "hogar_num_miembros / num_dormitorios", NA, "ratio", "Predictor candidato", "Si", "03_generar_base_entrenamiento.R", NA,
    "interac_educ_formalidad", "Feature engineering", "Interaccion educacion x formalidad", "Derivado", "continua", "jefe_escolaridad * prop_formalidad_hogar", NA, "indice", "Predictor candidato", "Si", "03_generar_base_entrenamiento.R", NA,
    "ipm_priv_count", "Feature engineering", "Conteo privaciones IPM", "Derivado", "continua", "Suma ponderada privaciones IPM", ">1.67 sugiere pobreza IPM", "conteo", "Predictor candidato", "Si", "f_enemdu_ipm.R", "Endogena si se usa ipm_pobre",
    "nbi_total", "Feature engineering", "Conteo privaciones NBI", "Derivado", "continua", "Suma de 5 privaciones NBI", "0-5", "conteo", "Predictor candidato", "Si", "f_enemdu_nbi.R", NA,
    "elec", "Vivienda - ASB", "Electricidad por red publica", "ENEMDU", "binaria", "Indicador acceso servicio basico", "0=No, 1=Si", "0/1", "Predictor candidato", "Si", "f_enemdu_asb.R", NA,
    "cocina", "Vivienda - ASB", "Cocina con gas o electricidad", "ENEMDU", "binaria", "Indicador ASB", "0=No, 1=Si", "0/1", "Predictor candidato", "Si", "f_enemdu_asb.R", NA,
    "basura", "Vivienda - ASB", "Recoleccion municipal basura", "ENEMDU", "binaria", "Indicador ASB", "0=No, 1=Si", "0/1", "Predictor candidato", "Si", "f_enemdu_asb.R", NA,
    "saneamiento", "Vivienda - ASB", "Saneamiento adecuado", "ENEMDU", "binaria", "Indicador ASB segun area", "0=No, 1=Si", "0/1", "Predictor candidato", "Si", "f_enemdu_asb.R", NA,
    "agua_adecuada", "Vivienda - ASB", "Agua adecuada", "ENEMDU", "binaria", "Indicador ASB segun area", "0=No, 1=Si", "0/1", "Predictor candidato", "Si", "f_enemdu_asb.R", NA,
    "deficit_total", "Vivienda - Deficit", "Deficit habitacional total", "Derivado", "binaria", "1 si def_hab in {2,3}", "0=No, 1=Si", "0/1", "Predictor candidato", "Si", "f_enemdu_deficit_habitacional.R", NA,
    "deficit_cualitativo", "Vivienda - Deficit", "Deficit cualitativo", "Derivado", "binaria", "def_hab == 2", "0=No, 1=Si", "0/1", "Predictor candidato", "Si", "f_enemdu_deficit_habitacional.R", NA,
    "deficit_cuantitativo", "Vivienda - Deficit", "Deficit cuantitativo", "Derivado", "binaria", "def_hab == 3", "0=No, 1=Si", "0/1", "Predictor candidato", "Si", "f_enemdu_deficit_habitacional.R", NA,
    "cocina_exclusiva", "Vivienda - Original", "Cocina exclusiva", "ENEMDU", "binaria", "vi10", "0=No, 1=Si", "0/1", "Predictor candidato", "Si", "f_enemdu_vivienda_original.R", NA,
    "hogar_tiene_profesional", "Hogar - Educacion", "Al menos un profesional universitario", "Derivado", "binaria", "Max escolaridad >= superior", "0=No, 1=Si", "0/1", "Predictor candidato", "Si", "f_enemdu_educacion.R", NA,
    "hogar_no_asiste_escuela", "IPM", "Nino 5-14 no asiste escuela", "Derivado", "binaria", "Privacion IPM educacion", "0=No, 1=Si", "0/1", "Predictor candidato", "Si", "f_enemdu_ipm.R", NA,
    "hogar_rezago_escolar", "IPM", "Adolescente 12-18 sin secundaria", "Derivado", "binaria", "Privacion IPM educacion", "0=No, 1=Si", "0/1", "Predictor candidato", "Si", "f_enemdu_ipm.R", NA,
    "hogar_analfabeto", "IPM", "Miembro 15+ analfabeto", "Derivado", "binaria", "Privacion IPM educacion", "0=No, 1=Si", "0/1", "Predictor candidato", "Si", "f_enemdu_ipm.R", NA,
    "hogar_priv_educacion", "IPM", "Privacion dimension educacion", "Derivado", "binaria", "OR de privaciones educacion IPM", "0=No, 1=Si", "0/1", "Predictor candidato", "Si", "f_enemdu_ipm.R", NA,
    "hogar_desempleado", "IPM", "Al menos un desempleado", "Derivado", "binaria", "Privacion IPM trabajo", "0=No, 1=Si", "0/1", "Predictor candidato", "Si", "f_enemdu_ipm.R", NA,
    "hogar_sin_seg_social", "IPM", "Sin seguridad social", "Derivado", "binaria", "Privacion IPM trabajo", "0=No, 1=Si", "0/1", "Predictor candidato", "Si", "f_enemdu_ipm.R", NA,
    "hogar_priv_trabajo", "IPM", "Privacion dimension trabajo", "Derivado", "binaria", "OR privaciones trabajo IPM", "0=No, 1=Si", "0/1", "Predictor candidato", "Si", "f_enemdu_ipm.R", NA,
    "ipm_saneamiento_inadecuado", "IPM", "Saneamiento inadecuado IPM", "Derivado", "binaria", "Privacion vivienda IPM", "0=No, 1=Si", "0/1", "Predictor candidato", "Si", "f_enemdu_ipm.R", NA,
    "ipm_basura_inadecuada", "IPM", "Basura inadecuada IPM", "Derivado", "binaria", "Privacion vivienda IPM", "0=No, 1=Si", "0/1", "Predictor candidato", "Si", "f_enemdu_ipm.R", NA,
    "ipm_sin_internet", "IPM", "Sin internet", "Derivado", "binaria", "Privacion vivienda IPM", "0=No, 1=Si", "0/1", "Predictor candidato", "Si", "f_enemdu_ipm.R", NA,
    "jefe_escolaridad_baja", "NBI", "Jefe baja escolaridad NBI", "Derivado", "binaria", "p10a <= 2", "0=No, 1=Si", "0/1", "Predictor candidato", "Si", "f_enemdu_nbi.R", NA,
    "hogar_ninos_no_escuela", "NBI", "Nino 6-11 no asiste", "Derivado", "binaria", "Privacion NBI asistencia", "0=No, 1=Si", "0/1", "Predictor candidato", "Si", "f_enemdu_nbi.R", NA,
    "nbi_priv_dependencia", "NBI", "Privacion dependencia economica", "Derivado", "binaria", "Regla NBI dependientes", "0=No, 1=Si", "0/1", "Predictor candidato", "Si", "f_enemdu_nbi.R", NA,
    "nbi_priv_asistencia", "NBI", "Privacion asistencia escolar", "Derivado", "binaria", "Regla NBI asistencia", "0=No, 1=Si", "0/1", "Predictor candidato", "Si", "f_enemdu_nbi.R", NA,
    "nbi_agua_inadecuada", "NBI", "Agua fuera de red publica", "Derivado", "binaria", "Privacion NBI servicios", "0=No, 1=Si", "0/1", "Predictor candidato", "Si", "f_enemdu_nbi.R", NA,
    "nbi_saneamiento_inadecuado", "NBI", "Saneamiento inadecuado NBI", "Derivado", "binaria", "Privacion NBI servicios", "0=No, 1=Si", "0/1", "Predictor candidato", "Si", "f_enemdu_nbi.R", NA,
    "nbi_sin_electricidad", "NBI", "Sin electricidad NBI", "Derivado", "binaria", "Privacion NBI servicios", "0=No, 1=Si", "0/1", "Predictor candidato", "Si", "f_enemdu_nbi.R", NA,
    "nbi_priv_servicios", "NBI", "Privacion servicios basicos NBI", "Derivado", "binaria", "OR privaciones servicios", "0=No, 1=Si", "0/1", "Predictor candidato", "Si", "f_enemdu_nbi.R", NA,
    "madre_soltera", "Madre soltera", "Jefa mujer soltera con hijos", "Derivado", "binaria", "Regla madre soltera", "0=No, 1=Si", "0/1", "Predictor candidato", "Si", "f_enemdu_madre_soltera.R", "Baja correlacion agregada",
    "hacinamiento_critico", "Feature engineering", "Hacinamiento critico", "Derivado", "binaria", "indice_hacinamiento > 3", "0=No, 1=Si", "0/1", "Predictor candidato", "Si", "03_generar_base_entrenamiento.R", NA,
    "priv_vivienda_inadecuada", "Feature engineering", "Privacion vivienda inadecuada", "Derivado", "binaria", "deficit_cuantitativo u otras reglas", "0=No, 1=Si", "0/1", "Predictor candidato", "Si", "03_generar_base_entrenamiento.R", NA,
    "priv_hacinamiento", "Feature engineering", "Privacion por hacinamiento", "Derivado", "binaria", "Regla hacinamiento", "0=No, 1=Si", "0/1", "Predictor candidato", "Si", "03_generar_base_entrenamiento.R", NA,
    "area_urbano", "Identificacion", "Hogar en area urbana", "ENEMDU", "binaria", "areag", "0=Rural, 1=Urbano", "0/1", "Predictor candidato", "Si", "03_generar_base_entrenamiento.R", NA,
    "techo", "Vivienda - Deficit", "Material del techo", "ENEMDU", "ordinal", "Matriz deficit INEC vi03a/vi03b", "1=Bueno, 2=Regular, 3=Deficiente", "codigo", "Predictor candidato", "Si", "f_enemdu_deficit_habitacional.R", "Categorica ordinal agregada como indice",
    "pared", "Vivienda - Deficit", "Material de paredes", "ENEMDU", "ordinal", "Matriz deficit INEC vi05a/vi05b", "1=Bueno, 2=Regular, 3=Deficiente", "codigo", "Predictor candidato", "Si", "f_enemdu_deficit_habitacional.R", "Categorica ordinal agregada como indice",
    "piso", "Vivienda - Deficit", "Material del piso", "ENEMDU", "ordinal", "Matriz deficit INEC vi04a/vi04b", "1=Bueno, 2=Regular, 3=Deficiente", "codigo", "Predictor candidato", "Si", "f_enemdu_deficit_habitacional.R", "Categorica ordinal agregada como indice",
    "def_hab", "Vivienda - Deficit", "Clasificacion deficit habitacional", "Derivado", "ordinal", "Combinacion techo/pared/piso", "1=Sin deficit, 2=Cualitativo, 3=Cuantitativo", "codigo", "Predictor candidato", "Si", "f_enemdu_deficit_habitacional.R", NA,
    "procedencia_agua", "Vivienda - Original", "Procedencia del agua", "ENEMDU", "ordinal", "vi12", "0=Otro, 1=Red fuera, 2=Red dentro", "codigo", "Predictor candidato", "Si", "f_enemdu_vivienda_original.R", NA,
    "estado_techo", "Vivienda - Original", "Estado fisico del techo", "ENEMDU", "ordinal", "vi03b", "1=Bueno, 2=Regular, 3=Malo", "codigo", "Predictor candidato", "Si", "f_enemdu_vivienda_original.R", "Distinto de material techo",
    "estado_piso", "Vivienda - Original", "Estado fisico del piso", "ENEMDU", "ordinal", "vi04b", "1=Bueno, 2=Regular, 3=Malo", "codigo", "Predictor candidato", "Si", "f_enemdu_vivienda_original.R", "Distinto de material piso",
    "estado_pared", "Vivienda - Original", "Estado fisico de paredes", "ENEMDU", "ordinal", "vi05b", "1=Bueno, 2=Regular, 3=Malo", "codigo", "Predictor candidato", "Si", "f_enemdu_vivienda_original.R", NA,
    "hogar_nivel_predominante", "Hogar - Educacion", "Nivel educativo predominante", "Derivado", "ordinal", "Moda nivel educativo hogar", "1=Bajo, 2=Medio, 3=Alto", "codigo", "Predictor candidato", "Si", "f_enemdu_educacion.R", NA,
    "ingpc", "Ingresos", "Ingreso total per capita del hogar", "ENEMDU", "target", "ingpc ENEMDU (incluye transferencias)", NA, "USD", "Variable dependiente", "No (es Y)", "f_enemdu_ingresos_pobreza.R", "Modelo y EDA usan ln(ingpc)",
    "pobreza_linea", "Ingresos", "Hogar pobre por ingresos", "ENEMDU", "endogena", "pobreza ENEMDU", "0=No, 1=Si", "0/1", "Endogena (excluida X)", "No", "f_enemdu_ingresos_pobreza.R", "No usar como predictor",
    "pobreza_extrema", "Ingresos", "Hogar pobreza extrema", "ENEMDU", "endogena", "epobreza ENEMDU", "0=No, 1=Si", "0/1", "Endogena (excluida X)", "No", "f_enemdu_ingresos_pobreza.R", NA,
    "ipm_pobre", "Feature engineering", "Pobre multidimensional IPM", "Derivado", "endogena", "ipm_priv_count > 1.67", "0=No, 1=Si", "0/1", "Endogena (excluida X)", "No", "f_enemdu_ipm.R", NA,
    "nbi_pobre", "Feature engineering", "Pobre NBI (1+ privaciones)", "Derivado", "endogena", "nbi_total >= 1", "0=No, 1=Si", "0/1", "Endogena (excluida X)", "No", "f_enemdu_nbi.R", NA,
    "nbi_pobre_2dim", "Feature engineering", "Pobre NBI (2+ privaciones)", "Derivado", "endogena", "nbi_total >= 2", "0=No, 1=Si", "0/1", "Endogena (excluida X)", "No", "f_enemdu_nbi.R", NA
  )

  ruta_dum <- "03_modelo_cohortes_M1/outputs/05_catalogo_dummies_nominales.csv"
  dict_dummies <- tibble::tibble()
  if (file.exists(ruta_dum)) {
    ref_k1 <- readr::read_csv(ruta_dum, show_col_types = FALSE) %>%
      dplyr::filter(es_referencia_k1) %>%
      dplyr::select(variable_origen, ref_categoria = categoria)
    dict_dummies <- readr::read_csv(ruta_dum, show_col_types = FALSE) %>%
      dplyr::filter(!is.na(dummy_columna)) %>%
      dplyr::left_join(ref_k1, by = "variable_origen") %>%
      dplyr::mutate(
        variable = dummy_columna,
        modulo = dplyr::case_when(
          variable_origen %in% c("tipo_via", "tipo_vivienda", "tenencia_vivienda", "servicio_higienico") ~
            "Vivienda - Nominal (dummy k-1)",
          variable_origen %in% c("jefe_condact", "jefe_categoria_ocup") ~ "Jefe hogar - Laboral (dummy k-1)",
          TRUE ~ "Jefe hogar - Nominal (dummy k-1)"
        ),
        descripcion = paste0("Proporcion cohorte: categoria ", categoria, " de ", variable_origen),
        fuente = "ENEMDU/Derivado",
        tipo_variable = "dummy_nominal",
        construccion_nivel_hogar = paste0("1{", variable_origen, "==", categoria, "} a nivel hogar"),
        categorias_codigos = paste0("Referencia k-1 omitida: ", variable_origen, "=", ref_categoria),
        unidad = "proporcion [0,1]",
        rol_eda = "Predictor candidato",
        eligible_m1 = "Si",
        script_modulo = "f_expandir_nominales_m1.R",
        notas = "Varianza cero posible en celdas cohorte-mes; EDA filtra"
      ) %>%
      dplyr::select(variable, modulo, descripcion, fuente, tipo_variable,
                    construccion_nivel_hogar, categorias_codigos, unidad,
                    rol_eda, eligible_m1, script_modulo, notas)
  }

  dict <- dplyr::bind_rows(meta, base_dict, dict_dummies) %>%
    dplyr::filter(variable %in% vars_pp) %>%
    dplyr::mutate(
      en_pseudopanel = TRUE,
      en_compuestas_m1 = variable %in% c(VARS_COMPUESTAS_M1, dict_dummies$variable, "ingpc"),
      agregacion_pseudopanel = vapply(tipo_variable, regla_agregacion, character(1)),
      interpretacion_en_cohorte = mapply(interpretacion_cohorte, tipo_variable, variable, SIMPLIFY = TRUE, USE.NAMES = FALSE),
      base_origen = "03_base_entrenamiento.parquet -> 05_M1_pseudopanel_mensual.R"
    )

  faltantes <- setdiff(vars_pp, dict$variable)
  if (length(faltantes) > 0) {
    warning("Variables en parquet sin diccionario: ", paste(faltantes, collapse = ", "))
    dict <- dplyr::bind_rows(
      dict,
      tibble::tibble(
        variable = faltantes,
        modulo = "Pendiente documentar",
        descripcion = "Variable presente en parquet sin entrada manual",
        fuente = NA_character_,
        tipo_variable = "desconocido",
        construccion_nivel_hogar = NA_character_,
        categorias_codigos = NA_character_,
        unidad = NA_character_,
        rol_eda = NA_character_,
        eligible_m1 = NA_character_,
        script_modulo = NA_character_,
        notas = NA_character_,
        en_pseudopanel = TRUE,
        en_compuestas_m1 = faltantes %in% VARS_COMPUESTAS_M1,
        agregacion_pseudopanel = NA_character_,
        interpretacion_en_cohorte = NA_character_,
        base_origen = "03_base_entrenamiento.parquet -> 05_M1_pseudopanel_mensual.R"
      )
    )
  }

  stats_fun <- function(x) {
    list(
      clase_r = class(x)[1],
      n_na = sum(is.na(x)),
      pct_na = round(mean(is.na(x)) * 100, 2),
      min = if (is.numeric(x)) min(x, na.rm = TRUE) else NA_real_,
      p25 = if (is.numeric(x)) as.numeric(stats::quantile(x, 0.25, na.rm = TRUE)) else NA_real_,
      mediana = if (is.numeric(x)) stats::median(x, na.rm = TRUE) else NA_real_,
      p75 = if (is.numeric(x)) as.numeric(stats::quantile(x, 0.75, na.rm = TRUE)) else NA_real_,
      max = if (is.numeric(x)) max(x, na.rm = TRUE) else NA_real_,
      media = if (is.numeric(x)) mean(x, na.rm = TRUE) else NA_real_
    )
  }

  stats_list <- lapply(pp, stats_fun)
  stats <- tibble::tibble(
    variable = names(stats_list),
    clase_r = vapply(stats_list, `[[`, character(1), "clase_r"),
    n_na = vapply(stats_list, `[[`, integer(1), "n_na"),
    pct_na = vapply(stats_list, `[[`, numeric(1), "pct_na"),
    min = vapply(stats_list, `[[`, numeric(1), "min"),
    p25 = vapply(stats_list, `[[`, numeric(1), "p25"),
    mediana = vapply(stats_list, `[[`, numeric(1), "mediana"),
    p75 = vapply(stats_list, `[[`, numeric(1), "p75"),
    max = vapply(stats_list, `[[`, numeric(1), "max"),
    media = vapply(stats_list, `[[`, numeric(1), "media")
  )

  catalogo <- dict %>%
    dplyr::left_join(stats, by = "variable") %>%
    dplyr::mutate(
      cod_catalogo = sprintf("PP-%03d", dplyr::row_number()),
      n_filas_pseudopanel = nrow(pp)
    ) %>%
    dplyr::select(
      cod_catalogo, variable, modulo, descripcion, fuente,
      tipo_variable, categorias_codigos, unidad,
      construccion_nivel_hogar, agregacion_pseudopanel, interpretacion_en_cohorte,
      rol_eda, eligible_m1, en_compuestas_m1, en_pseudopanel,
      script_modulo, base_origen, notas,
      clase_r, n_na, pct_na, min, p25, mediana, p75, max, media, n_filas_pseudopanel
    ) %>%
    dplyr::arrange(
      match(tipo_variable, c("metadato", "target", "endogena", "continua", "binaria", "ordinal", "dummy_nominal", "desconocido")),
      variable
    ) %>%
    dplyr::mutate(cod_catalogo = sprintf("PP-%03d", dplyr::row_number()))

  readr::write_csv(catalogo, ruta_csv)

  if (exportar_xlsx) {
    openxlsx::write.xlsx(catalogo, ruta_xlsx, overwrite = TRUE)
  }

  # Hoja resumen metodologico (txt)
  resumen <- c(
    "DICCIONARIO PSEUDOPANEL M1 — 05_pseudopanel_mensual.parquet",
    paste("Generado:", Sys.time()),
    paste("Filas:", nrow(pp), "| Columnas:", ncol(pp)),
    "",
    "UNIDAD DE ANALISIS: cohorte (quinquenio nacimiento jefe x sexo x provincia) x mes ENEMDU",
    "PONDERACION: factores de expansion fexp en todas las agregaciones",
    "NOMINALES: dummy k-1 -> proporcion cohorte (ver 05_catalogo_dummies_nominales.csv)",
    "ORDINALES/BINARIAS/CONTINUAS: promedio ponderado fexp",
    "RIESGO: dummies con varianza cero en alguna celda -> EDA las excluye",
    "VARIABLES ABSORBIDAS POR id_cohorte (no columnas X): cod_provincia, cod_region, jefe_sexo",
    "TARGET EDA/M1: ln(ingpc); ingpc en USD per capita promedio de cohorte-mes",
    "",
    paste("Archivo CSV:", ruta_csv),
    if (exportar_xlsx) paste("Archivo XLSX:", ruta_xlsx) else ""
  )
  writeLines(resumen, sub("\\.[^.]+$", "_resumen.txt", ruta_csv))

  message("Catalogo pseudopanel: ", nrow(catalogo), " variables documentadas.")
  invisible(catalogo)
}
