# Indice de Pobreza Multidimensional (IPM)
# Dimensiones segun metodologia INEC para Censo 2022 y ENEMDU
# Basado en: https://www.ecuadorencifras.gob.ec/pobreza-multidimensional/
# 5 dimensiones con indicadores comparables entre Censo y ENEMDU

library(dplyr)

f_enemdu_ipm <- function(df_personas, df_vivienda) {
  
  # ---- 1. Procesar personas para indicadores individuales ----
  personas_ipm <- df_personas %>%
    mutate(
      across(c(p03, p10a, p10b, p11, p21, p36, empleo, p61b1, condact, p45), as.numeric),
      
      # ---- DIMENSION 1: EDUCACION (25%) ----
      
      # Indicador 1a: Asistencia escolar (ninos 5-14 no asisten)
      # p21: 1=Si asiste, 2=No asiste... valores 1-12. 
      # Asumimos: valores 1-11 = asiste a algun curso; 12 = no asiste
      # NA tipicamente = no aplica (no esta en edad escolar) o no asiste
      no_asiste_escuela = if_else(
        p03 >= 5 & p03 <= 14 & (is.na(p21) | p21 == 12), 1, 0
      ),
      
      # Indicador 1b: Rezago escolar (atraso >2 anos para la edad)
      # Edad teorica para curso p22: si p22 (1=primero...) 
      # p10a nivel educativo actual vs edad
      rezago_escolar = if_else(
        p03 >= 12 & p03 <= 18 & p10a <= 4, 1, 0  # Adolescentes sin secundaria
      ),
      
      # Indicador 1c: Analfabetismo (15+ anos que no saben leer/escribir)
      # p11: 1=Si sabe, 2=No sabe
      analfabeto = if_else(p03 >= 15 & p11 == 2, 1, 0),
      
      # Privacion educacion: al menos 1 de los 3 indicadores presentes
      priv_educacion = if_else(no_asiste_escuela == 1 | rezago_escolar == 1 | analfabeto == 1, 1, 0),
      
      # ---- DIMENSION 2: TRABAJO Y SEGURIDAD SOCIAL (25%) ----
      
      # Indicador 2a: Desempleado o con empleo inadecuado
      empleo_inadecuado = if_else(
        condact == 1 & (p45 < 40 | p61b1 == 5),  # Subempleo o sin seguro
        1, 0
      ),
      desempleado = if_else(condact %in% 2:3, 1, 0),
      
      # Indicador 2b: Sin seguridad social
      sin_seguridad_social = if_else(p61b1 == 5 | is.na(p61b1), 1, 0),
      
      # Privacion trabajo: desempleado o sin seguridad social
      priv_trabajo = if_else(desempleado == 1 | sin_seguridad_social == 1, 1, 0),
      
      # ---- DIMENSION 3: SALUD, AGUA Y ALIMENTACION (25%) ----
      
      # Indicador 3a: Sin seguro de salud (proxy con p61b1)
      sin_seguro_salud = if_else(p61b1 == 5 | is.na(p61b1), 1, 0),
      
      # Privacion salud: sin seguro de salud
      priv_salud = sin_seguro_salud
    )
  
  # ---- 2. Agregar a nivel de hogar ----
  hogares_ipm <- personas_ipm %>%
    mutate(periodo = as.character(periodo),
           id_hogar = as.character(id_hogar)) %>%
    group_by(id_hogar, periodo) %>%
    summarise(
      # EDUCACION (max con fallback: si todo NA -> 0)
      hogar_no_asiste_escuela  = max(no_asiste_escuela, na.rm = TRUE),
      hogar_rezago_escolar     = max(rezago_escolar, na.rm = TRUE),
      hogar_analfabeto         = max(analfabeto, na.rm = TRUE),
      hogar_priv_educacion     = max(priv_educacion, na.rm = TRUE),
      
      # TRABAJO
      hogar_desempleado        = max(desempleado, na.rm = TRUE),
      hogar_sin_seg_social     = max(sin_seguridad_social, na.rm = TRUE),
      hogar_priv_trabajo       = max(priv_trabajo, na.rm = TRUE),
      
      # SALUD
      hogar_sin_seg_salud      = max(sin_seguro_salud, na.rm = TRUE),
      hogar_priv_salud         = max(priv_salud, na.rm = TRUE),
      
      .groups = "drop"
    ) %>%
    # Corregir -Inf generados por max() cuando todo es NA
    mutate(across(where(is.numeric), ~if_else(is.infinite(.x), 0, .x)))
  
  # ---- 3. Procesar vivienda para indicadores de habitat y entorno ----
  vivienda_ipm <- df_vivienda %>%
    mutate(
      periodo = as.character(periodo),
      id_hogar = as.character(id_hogar),
      across(c(vi09, vi13, vi20), as.numeric),
      
      # DIMENSION 4: HABITAT, VIVIENDA Y SANEAMIENTO (12.5%)
      # Hacinamiento y materialidad se calculan en orquestador
      
      # Saneamiento inadecuado (vi09: 1=Alcant, 2=Pozo ciego, 3=Pozo sept, 4=Descarga)
      saneamiento_inadecuado = if_else(vi09 >= 4 | is.na(vi09), 1, 0),
      
      # DIMENSION 5: ENTORNO (12.5%)
      # Recoleccion de basura inadecuada (vi13: 2=Municipal)
      basura_inadecuada = if_else(vi13 != 2 | is.na(vi13), 1, 0),
      
      # Sin acceso a internet (vi20: 1=Si, 2=No)
      sin_internet = if_else(vi20 == 2 | is.na(vi20), 1, 0)
    ) %>%
    select(id_hogar, periodo, ipm_saneamiento_inadecuado = saneamiento_inadecuado, 
           ipm_basura_inadecuada = basura_inadecuada, ipm_sin_internet = sin_internet)
  
  # ---- 4. Unir todo y calcular IPM final ----
  # Nota: Necesitamos hacinamiento desde agregados_hogar
  # y deficit desde deficit_habitacional
  # Estas se uniran en el orquestador
  
  ipm_final <- hogares_ipm %>%
    left_join(vivienda_ipm, by = c("id_hogar", "periodo"))
  
  return(ipm_final)
}
