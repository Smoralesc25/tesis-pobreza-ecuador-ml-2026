library(arrow)
library(dplyr)
library(openxlsx)

base <- read_parquet("02_procesamiento/outputs/03_base_entrenamiento.parquet")

# Diccionario de variables
diccionario <- tribble(
  ~variable, ~modulo, ~descripcion, ~fuente,
  
  # --- IDENTIFICACION ---
  "id_hogar", "Identificacion", "Identificador unico del hogar", "ENEMDU",
  "periodo", "Identificacion", "Periodo de la encuesta (formato YYYYMM)", "ENEMDU",
  "cod_provincia", "Identificacion", "Codigo de provincia (2 digitos desde id_vivienda)", "ENEMDU",
  "cod_region", "Identificacion", "Codigo de region (1=Sierra, 2=Costa, 3=Amazonia, 4=Galapagos)", "ENEMDU",
  "area_urbano", "Identificacion", "1=Urbano, 0=Rural", "ENEMDU",
  "anio", "Identificacion", "Anio de la encuesta", "Derivado",
  
  # --- VIVIENDA: ACCESO A SERVICIOS BASICOS ---
  "elec", "Vivienda - ASB", "Tiene electricidad de empresa electrica (TRUE/FALSE)", "ENEMDU",
  "cocina", "Vivienda - ASB", "Cocina con gas o electricidad (TRUE/FALSE)", "ENEMDU",
  "basura", "Vivienda - ASB", "Recoleccion municipal de basura (TRUE/FALSE)", "ENEMDU",
  "saneamiento", "Vivienda - ASB", "Saneamiento adecuado segun area (TRUE/FALSE)", "ENEMDU",
  "agua_adecuada", "Vivienda - ASB", "Agua adecuada segun area (TRUE/FALSE)", "ENEMDU",
  "n_servicios", "Vivienda - ASB", "Numero de servicios basicos (0-5)", "Derivado",
  
  # --- VIVIENDA: DEFICIT HABITACIONAL ---
  "techo", "Vivienda - Deficit", "Material del techo (1=bueno, 2=regular, 3=deficiente)", "ENEMDU",
  "pared", "Vivienda - Deficit", "Material de paredes (1=bueno, 2=regular, 3=deficiente)", "ENEMDU",
  "piso", "Vivienda - Deficit", "Material del piso (1=bueno, 2=regular, 3=deficiente)", "ENEMDU",
  "def_hab", "Vivienda - Deficit", "Deficit habitacional (1=sin deficit, 2=cualitativo, 3=cuantitativo)", "Derivado",
  "deficit_total", "Vivienda - Deficit", "1=Deficit habitacional total (cualitativo o cuantitativo)", "Derivado",
  "deficit_cualitativo", "Vivienda - Deficit", "1=Deficit cualitativo (recuperable)", "Derivado",
  "deficit_cuantitativo", "Vivienda - Deficit", "1=Deficit cuantitativo (irrecuperable)", "Derivado",
  
  # --- VIVIENDA: VARIABLES ORIGINALES ---
  "tipo_via", "Vivienda - Original", "Tipo de via (valor ENEMDU original)", "ENEMDU",
  "tipo_vivienda", "Vivienda - Original", "Tipo de vivienda (valor ENEMDU original)", "ENEMDU",
  "num_cuartos", "Vivienda - Original", "Numero de cuartos totales", "ENEMDU",
  "num_dormitorios", "Vivienda - Original", "Numero de dormitorios", "ENEMDU",
  "cocina_exclusiva", "Vivienda - Original", "1=Cocina exclusiva para cocinar", "ENEMDU",
  "tenencia_vivienda", "Vivienda - Original", "Tenencia (1=cedida, 2=arrendada, 4=propia, otros)", "ENEMDU",
  "procedencia_agua", "Vivienda - Original", "Procedencia del agua (0=otro, 1=red fuera, 2=red dentro)", "ENEMDU",
  "servicio_higienico", "Vivienda - Original", "Tipo de servicio higienico (valor original)", "ENEMDU",
  "estado_techo", "Vivienda - Original", "Estado del techo (1=bueno, 2=regular, 3=malo)", "ENEMDU",
  "estado_piso", "Vivienda - Original", "Estado del piso (1=bueno, 2=regular, 3=malo)", "ENEMDU",
  "estado_pared", "Vivienda - Original", "Estado de paredes (1=bueno, 2=regular, 3=malo)", "ENEMDU",
  
  # --- HOGAR: AGREGADOS DEMOGRAFICOS ---
  "hogar_num_miembros", "Hogar - Demografia", "Numero total de miembros del hogar", "Derivado",
  "hogar_num_infantes", "Hogar - Demografia", "Numero de infantes (0-4 anos)", "Derivado",
  "hogar_num_ninos", "Hogar - Demografia", "Numero de ninos (5-11 anos)", "Derivado",
  "hogar_num_adolescentes", "Hogar - Demografia", "Numero de adolescentes (12-18 anos)", "Derivado",
  "hogar_num_adultos_mayores", "Hogar - Demografia", "Numero de adultos mayores (65+ anos)", "Derivado",
  "tasa_dependencia_ratio", "Hogar - Demografia", "Proporcion de dependientes (<15 o >64) / total miembros", "Derivado",
  
  # --- HOGAR: EDUCACION ---
  "hogar_escolaridad_prom", "Hogar - Educacion", "Anios de escolaridad promedio en el hogar", "Derivado",
  "hogar_escolaridad_prom_ocupados", "Hogar - Educacion", "Anios de escolaridad promedio de ocupados", "Derivado",
  "hogar_max_escolaridad", "Hogar - Educacion", "Maximos anios de escolaridad en el hogar", "Derivado",
  "hogar_tiene_profesional", "Hogar - Educacion", "1=Al menos un miembro con educacion superior", "Derivado",
  "hogar_tasa_alfabetismo", "Hogar - Educacion", "Tasa de alfabetismo en el hogar (15+ anos)", "Derivado",
  "hogar_nivel_predominante", "Hogar - Educacion", "Nivel educativo predominante (1=bajo, 2=medio, 3=alto)", "Derivado",
  "hogar_tasa_ninis", "Hogar - Educacion", "Proporcion de jovenes 15-24 que no estudian ni trabajan (NINI)", "Derivado",
  
  # --- HOGAR: LABORAL ---
  "hogar_total_ocupados", "Hogar - Laboral", "Numero de ocupados en el hogar", "Derivado",
  "prop_miembros_ocupados", "Hogar - Laboral", "Proporcion de miembros ocupados", "Derivado",
  "hogar_diversidad_laboral", "Hogar - Laboral", "Numero de categorias ocupacionales distintas", "Derivado",
  "hogar_num_con_seguridad", "Hogar - Laboral", "Numero de miembros con seguridad social", "Derivado",
  "prop_formalidad_hogar", "Hogar - Laboral", "Proporcion de ocupados con empleo formal", "Derivado",
  "hogar_tasa_desempleo", "Hogar - Laboral", "Tasa de desempleo en el hogar", "Derivado",
  "hogar_tasa_informalidad", "Hogar - Laboral", "Tasa de informalidad INEC (tradicional)", "Derivado",
  "hogar_tasa_informalidad_oit", "Hogar - Laboral", "Tasa de informalidad OIT (ampliada)", "Derivado",
  "hogar_tasa_subocupacion", "Hogar - Laboral", "Tasa de subocupacion en el hogar", "Derivado",
  
  # --- HOGAR: CONDICION DE ACTIVIDAD ---
  "hogar_num_rentistas", "Hogar - Actividad", "Numero de rentistas", "Derivado",
  "hogar_num_jubilados", "Hogar - Actividad", "Numero de jubilados", "Derivado",
  "hogar_num_estudiantes", "Hogar - Actividad", "Numero de estudiantes", "Derivado",
  "hogar_num_amas_casa", "Hogar - Actividad", "Numero de amas de casa", "Derivado",
  "hogar_num_discapacidad", "Hogar - Actividad", "Numero de personas con discapacidad", "Derivado",
  "hogar_num_otra_actividad", "Hogar - Actividad", "Numero de otras actividades", "Derivado",
  
  # --- HOGAR: TIPO DE OCUPACION ---
  "hogar_ocup_gobierno", "Hogar - Ocupacion", "Numero de empleados del gobierno", "Derivado",
  "hogar_ocup_privado", "Hogar - Ocupacion", "Numero de empleados privados", "Derivado",
  "hogar_ocup_jornalero", "Hogar - Ocupacion", "Numero de jornaleros", "Derivado",
  "hogar_ocup_patrono", "Hogar - Ocupacion", "Numero de patronos", "Derivado",
  "hogar_ocup_cuenta_propia", "Hogar - Ocupacion", "Numero de cuenta propia", "Derivado",
  "hogar_ocup_hogar_no_rem", "Hogar - Ocupacion", "Numero de trabajadores del hogar no remunerados", "Derivado",
  "hogar_ocup_domestico", "Hogar - Ocupacion", "Numero de empleados domesticos", "Derivado",
  
  # --- INGRESOS Y POBREZA ---
  "ingpc", "Ingresos", "Ingreso total per capita del hogar (USD)", "ENEMDU",
  "fexp", "Ingresos", "Factor de expansion del hogar", "ENEMDU",
  "pobreza_linea", "Ingresos", "1=Hogar pobre por ingresos (linea nacional)", "ENEMDU",
  "pobreza_extrema", "Ingresos", "1=Hogar en pobreza extrema por ingresos", "ENEMDU",
  
  # --- JEFE DE HOGAR ---
  "jefe_edad", "Jefe hogar", "Edad del jefe de hogar (anos)", "ENEMDU",
  "jefe_sexo", "Jefe hogar", "Sexo del jefe (1=hombre, 0=mujer)", "ENEMDU",
  "jefe_etnia", "Jefe hogar", "Etnia del jefe (codigo ENEMDU original)", "ENEMDU",
  "jefe_escolaridad", "Jefe hogar", "Anios de escolaridad del jefe", "Derivado",
  "jefe_condact", "Jefe hogar", "Condicion de actividad (1=ocupado, 2-3=desocupado, 4-6=inactivo)", "ENEMDU",
  "jefe_experiencia_pot", "Jefe hogar", "Experiencia potencial (edad - escolaridad - 6)", "Derivado",
  "jefe_estado_civil", "Jefe hogar", "Estado civil del jefe (1=casado... 6=soltero)", "ENEMDU",
  "jefe_categoria_ocup", "Jefe hogar", "Categoria ocupacional del jefe (1=gob... 8=no ocup)", "Derivado",
  
  # --- IPM (INDICE DE POBREZA MULTIDIMENSIONAL) ---
  "hogar_no_asiste_escuela", "IPM", "1=Nino 5-14 no asiste a escuela", "Derivado",
  "hogar_rezago_escolar", "IPM", "1=Adolescente 12-18 sin secundaria", "Derivado",
  "hogar_analfabeto", "IPM", "1=Miembro 15+ analfabeto", "Derivado",
  "hogar_priv_educacion", "IPM", "1=Privacion en educacion (al menos 1 indicador)", "Derivado",
  "hogar_desempleado", "IPM", "1=Al menos un desempleado en el hogar", "Derivado",
  "hogar_sin_seg_social", "IPM", "1=Alguien sin seguridad social", "Derivado",
  "hogar_priv_trabajo", "IPM", "1=Privacion en trabajo (desempleo o sin seguridad)", "Derivado",
  "hogar_sin_seg_salud", "IPM", "1=Alguien sin seguro de salud", "Derivado",
  "hogar_priv_salud", "IPM", "1=Privacion en salud (sin seguro)", "Derivado",
  "ipm_saneamiento_inadecuado", "IPM", "1=Saneamiento inadecuado (descarga directa o sin servicio)", "Derivado",
  "ipm_basura_inadecuada", "IPM", "1=Recoleccion de basura inadecuada", "Derivado",
  "ipm_sin_internet", "IPM", "1=Sin acceso a internet", "Derivado",
  
  # --- NBI (NECESIDADES BASICAS INSATISFECHAS) ---
  "total_miembros", "NBI", "Numero total de miembros (NBI)", "Derivado",
  "total_ocupados", "NBI", "Numero de ocupados (NBI)", "Derivado",
  "total_dependientes", "NBI", "Numero de dependientes (<15 o >64)", "Derivado",
  "jefe_escolaridad_baja", "NBI", "1=Jefe con maximo alfabetizacion (p10a <= 2)", "Derivado",
  "hogar_ninos_no_escuela", "NBI", "1=Nino 6-11 no asiste a escuela", "Derivado",
  "razon_dependencia", "NBI", "Dependientes por ocupado", "Derivado",
  "nbi_priv_dependencia", "NBI", "1=Privacion por dependencia economica (>3 dep/oc y jefe baja educ)", "Derivado",
  "nbi_priv_asistencia", "NBI", "1=Privacion por asistencia escolar", "Derivado",
  "nbi_agua_inadecuada", "NBI", "1=Agua no proviene de red publica", "Derivado",
  "nbi_saneamiento_inadecuado", "NBI", "1=Saneamiento inadecuado (pozo o descarga)", "Derivado",
  "nbi_sin_electricidad", "NBI", "1=Sin electricidad", "Derivado",
  "nbi_priv_servicios", "NBI", "1=Privacion en servicios basicos (1+ servicios faltan)", "Derivado",
  
  # --- MADRE SOLTERA ---
  "madre_soltera", "Madre soltera", "1=Jefa mujer, sin conyuge, con hijos", "Derivado",
  "madre_soltera_hijos", "Madre soltera", "Numero de hijos/hijastros si es madre soltera (0 si no)", "Derivado",
  "total_hijos_hogar", "Madre soltera", "Total de hijos e hijastros en el hogar", "Derivado",
  
  # --- FEATURE ENGINEERING ---
  "indice_hacinamiento", "Feature engineering", "Indice de hacinamiento (miembros / dormitorios)", "Derivado",
  "hacinamiento_critico", "Feature engineering", "1=Hacinamiento critico (>3 personas por dormitorio)", "Derivado",
  "interac_educ_formalidad", "Feature engineering", "Interaccion educacion jefe x formalidad hogar", "Derivado",
  "ipm_priv_count", "Feature engineering", "Conteo ponderado de privaciones IPM (umbral >1.67= pobre)", "Derivado",
  "ipm_pobre", "Feature engineering", "1=Pobre multidimensional (IPM)", "Derivado",
  "priv_vivienda_inadecuada", "Feature engineering", "1=Privacion vivienda inadecuada (deficit cuantitativo)", "Derivado",
  "priv_hacinamiento", "Feature engineering", "1=Privacion por hacinamiento", "Derivado",
  "nbi_total", "Feature engineering", "Conteo de privaciones NBI (0-5)", "Derivado",
  "nbi_pobre", "Feature engineering", "1=Pobre por NBI (1+ privaciones)", "Derivado",
  "nbi_pobre_2dim", "Feature engineering", "1=Pobre por NBI (2+ privaciones)", "Derivado",
  
  # --- COHORTES ---
  "id_cohorte", "Cohortes", "ID unico de cohorte: quinquenio_sexo_cod_provincia", "Derivado",
  "quinque_label", "Cohortes", "Etiqueta del quinquenio de nacimiento (ej: 1980-1984)", "Derivado",
  "sexo", "Cohortes", "Sexo para cohorte (1=hombre, 2=mujer)", "Derivado"
)

# Agregar estadisticas desde la base
estadisticas <- tibble(
  variable = names(base),
  tipo = sapply(base, function(x) class(x)[1]),
  n_na = sapply(base, function(x) sum(is.na(x))),
  pct_na = round(sapply(base, function(x) mean(is.na(x)) * 100), 2)
)

# Unir diccionario con estadisticas
catalogo <- diccionario %>%
  left_join(estadisticas, by = "variable") %>%
  select(variable, modulo, descripcion, fuente, tipo, n_na, pct_na)

# Exportar
write.xlsx(catalogo, "02_procesamiento/04_catalogo_base_entrenamiento.xlsx", overwrite = TRUE)
cat("✅ Catalogo exportado:", nrow(catalogo), "variables\n")