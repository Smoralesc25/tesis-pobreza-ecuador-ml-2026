# Variables compuestas / originales para EDA y seleccion M1
# Nominales -> dummies k-1 en script 05 (f_expandir_nominales_m1.R)
# Ordinales y binarias -> promedio ponderado por cohorte x mes

VARS_CONTINUAS_M1 <- c(
  "n_servicios", "num_cuartos", "num_dormitorios",
  "hogar_num_miembros", "hogar_num_infantes", "hogar_num_ninos",
  "hogar_num_adolescentes", "hogar_num_adultos_mayores",
  "tasa_dependencia_ratio",
  "hogar_escolaridad_prom", "hogar_escolaridad_prom_ocupados",
  "hogar_max_escolaridad", "hogar_tasa_alfabetismo", "hogar_tasa_ninis",
  "hogar_total_ocupados", "prop_miembros_ocupados",
  "hogar_diversidad_laboral", "hogar_num_con_seguridad",
  "prop_formalidad_hogar", "hogar_tasa_desempleo",
  "hogar_tasa_informalidad", "hogar_tasa_informalidad_oit",
  "hogar_tasa_subocupacion",
  "hogar_num_rentistas", "hogar_num_jubilados", "hogar_num_estudiantes",
  "hogar_num_amas_casa", "hogar_num_discapacidad", "hogar_num_otra_actividad",
  "hogar_ocup_gobierno", "hogar_ocup_privado", "hogar_ocup_jornalero",
  "hogar_ocup_patrono", "hogar_ocup_cuenta_propia",
  "hogar_ocup_hogar_no_rem", "hogar_ocup_domestico",
  "jefe_edad", "jefe_escolaridad", "jefe_experiencia_pot",
  "total_dependientes", "razon_dependencia",
  "madre_soltera_hijos", "total_hijos_hogar",
  "indice_hacinamiento", "interac_educ_formalidad",
  "ipm_priv_count", "nbi_total"
)

VARS_BINARIAS_M1 <- c(
  "elec", "cocina", "basura", "saneamiento", "agua_adecuada",
  "deficit_total", "deficit_cualitativo", "deficit_cuantitativo",
  "cocina_exclusiva", "hogar_tiene_profesional",
  "hogar_no_asiste_escuela", "hogar_rezago_escolar", "hogar_analfabeto",
  "hogar_priv_educacion", "hogar_desempleado",
  "hogar_sin_seg_social", "hogar_priv_trabajo",
  "ipm_saneamiento_inadecuado", "ipm_basura_inadecuada", "ipm_sin_internet",
  "jefe_escolaridad_baja", "hogar_ninos_no_escuela",
  "nbi_priv_dependencia", "nbi_priv_asistencia",
  "nbi_agua_inadecuada", "nbi_saneamiento_inadecuado",
  "nbi_sin_electricidad", "nbi_priv_servicios",
  "madre_soltera", "hacinamiento_critico",
  "priv_vivienda_inadecuada", "priv_hacinamiento",
  "area_urbano"
)

# Ordinales: promedio ponderado del codigo (indice agregado)
VARS_ORDINALES_M1 <- c(
  "techo", "pared", "piso", "def_hab",
  "procedencia_agua",
  "estado_techo", "estado_piso", "estado_pared",
  "hogar_nivel_predominante"
)

# Nominales: expandir a dummy k-1 antes del colapso (proporcion en cohorte-mes)
VARS_NOMINALES_M1 <- c(
  "tipo_via", "tipo_vivienda", "tenencia_vivienda", "servicio_higienico",
  "jefe_etnia", "jefe_condact", "jefe_estado_civil", "jefe_categoria_ocup"
)

VARS_COMPUESTAS_M1 <- c(VARS_CONTINUAS_M1, VARS_BINARIAS_M1, VARS_ORDINALES_M1)

# Absorbidas por id_cohorte (no entran al pseudopanel)
VARS_SIN_DUMMY_M1 <- c("cod_provincia", "cod_region", "jefe_sexo")
