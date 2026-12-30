# Funcion para construir variables de cohorte
# A partir de la base de PERSONAS (antes de agregar a nivel hogar)
# Calcula:
#   - anio_nacimiento = anio_encuesta - edad
#   - quinquenio_nacimiento (1940-1944, ..., 2000-2004)
#   - id_cohorte = quinquenio_sexo_cod_provincia
#
# NOTA: la provincia se extrae de id_vivienda (primeros 2 digitos)
#       porque la variable 'prov' tiene NAs.
#       cod_provincia se mantiene como string de 2 digitos (01, 02, ..., 24)

library(dplyr)

f_enemdu_cohortes <- function(df_personas) {
  
  cohortes <- df_personas %>%
    filter(p04 == 1) %>%
    mutate(
      p03 = as.numeric(p03),
      p02 = as.numeric(p02),
      
      # Provincia desde id_vivienda (primeros 2 digitos), como string
      cod_provincia = substr(as.character(id_vivienda), 1, 2),
      
      periodo_char = as.character(periodo),
      anio_encuesta = as.numeric(substr(periodo_char, 1, 4)),
      anio_nacimiento = anio_encuesta - p03,
      
      # Quinquenio de nacimiento
      quinque_nac = floor(anio_nacimiento / 5) * 5,
      quinque_label = paste0(quinque_nac, "-", quinque_nac + 4),
      
      # Sexo: 1=hombre, 2=mujer
      sexo = p02,
      
      # ID de cohorte unico
      id_cohorte = paste(quinque_label, sexo, cod_provincia, sep = "_")
    ) %>%
    select(id_hogar, periodo, id_persona,
           id_cohorte, anio_nacimiento, quinque_label, sexo, 
           cod_provincia, fexp, ingpc, p03)
  
  return(cohortes)
}
