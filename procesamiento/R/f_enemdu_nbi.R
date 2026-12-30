# Necesidades Basicas Insatisfechas (NBI)
# 5 dimensiones homologadas segun metodologia INEC
# Acta de Homologacion NBI - Comision Interinstitucional
# Comparables entre Censo 2022 y ENEMDU
# 
# Dimensiones:
#   1. Vivienda inadecuada   (materiales deficientes = deficit cuantitativo)
#   2. Hacinamiento          (>3 personas por dormitorio)
#   3. Servicios basicos     (agua, saneamiento, electricidad inadecuados)
#   4. Dependencia economica (>3 dependientes por ocupado Y jefe < 3 anos educ)
#   5. Asistencia escolar    (ninos 6-11 que no asisten)

library(dplyr)

f_enemdu_nbi <- function(df_personas, df_vivienda) {
  
  # ---- 1. Personas: dependencia economica y asistencia escolar ----
  personas_nbi <- df_personas %>%
    mutate(
      across(c(p03, p04, p10a, p21, empleo), as.numeric),
      
      # DIMENSION 4: Dependencia economica
      # Ocupado: empleo == 1
      es_ocupado = if_else(empleo == 1, 1, 0),
      es_dependiente = if_else(p03 < 15 | p03 > 64, 1, 0),
      
      # Educacion del jefe (p04 == 1) - se usa a nivel de hogar
      
      # DIMENSION 5: Asistencia escolar
      # Ninos 6-11 que no asisten a la escuela
      no_asiste_6_11 = if_else(
        p03 >= 6 & p03 <= 11 & (is.na(p21) | p21 == 12), 1, 0
      )
    )
  
  # Agregar a nivel de hogar
  hogares_nbi <- personas_nbi %>%
    mutate(periodo = as.character(periodo),
           id_hogar = as.character(id_hogar)) %>%
    group_by(id_hogar, periodo) %>%
    summarise(
      # Dependencia economica
      total_miembros       = n(),
      total_ocupados       = sum(es_ocupado, na.rm = TRUE),
      total_dependientes   = sum(es_dependiente, na.rm = TRUE),
      jefe_escolaridad_baja = max(
        if_else(p04 == 1 & p10a <= 2, 1, 0), na.rm = TRUE
      ),  # Jefe con maximo alfabetizacion
      
      # Asistencia escolar
      hogar_ninos_no_escuela = max(no_asiste_6_11, na.rm = TRUE),
      
      .groups = "drop"
    ) %>%
    mutate(
      # Dependencia economica: >3 dependientes por ocupado Y jefe baja educacion
      # Se completa luego con hacinamiento y servicios
      razon_dependencia = if_else(
        total_ocupados > 0,
        total_dependientes / total_ocupados,
        Inf
      ),
      priv_dependencia = if_else(
        razon_dependencia > 3 & jefe_escolaridad_baja == 1, 1, 0
      ),
      
      # Asistencia escolar: al menos un nino 6-11 no asiste
      priv_asistencia = hogar_ninos_no_escuela
    )
  
  # ---- 2. Vivienda: materiales, hacinamiento, servicios basicos ----
  vivienda_nbi <- df_vivienda %>%
    mutate(
      periodo = as.character(periodo),
      id_hogar = as.character(id_hogar),
      across(c(vi09, vi10, vi10a, vi12, vi13), as.numeric),
      
      # DIMENSION 3: Servicios basicos inadecuados
      # Agua: no proviene de red publica
      agua_inadecuada = if_else(vi10 != 1 | is.na(vi10), 1, 0),
      
      # Saneamiento: no alcantarillado ni pozo septico
      saneamiento_inadecuado = if_else(vi09 >= 3 | is.na(vi09), 1, 0),
      
      # Electricidad: no tiene
      sin_electricidad = if_else(vi12 != 1 | is.na(vi12), 1, 0),
      
      # Servicios basicos: inadecuado si 1 o mas servicios faltan
      priv_servicios = if_else(
        agua_inadecuada == 1 | saneamiento_inadecuado == 1 | sin_electricidad == 1, 1, 0
      )
    ) %>%
    select(id_hogar, periodo, nbi_agua_inadecuada = agua_inadecuada, 
           nbi_saneamiento_inadecuado = saneamiento_inadecuado, 
           nbi_sin_electricidad = sin_electricidad, nbi_priv_servicios = priv_servicios)
  
  # ---- 3. Union parcial (hacinamiento y vivienda inadecuada vienen de otras funciones) ----
  nbi_parcial <- hogares_nbi %>%
    left_join(vivienda_nbi, by = c("id_hogar", "periodo")) %>%
    rename(
      nbi_priv_dependencia = priv_dependencia,
      nbi_priv_asistencia  = priv_asistencia
    )
  
  return(nbi_parcial)
}
