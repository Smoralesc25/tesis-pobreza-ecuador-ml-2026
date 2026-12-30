# =========================================================================
# 03_generar_base_entrenamiento.R
# Descripcion: Genera la base de entrenamiento UNICA para M1 y M2
#   - Procesa personas y viviendas de 2021 a 2025
#   - Calcula: ASB, NBI, IPM, jefe hogar, vivienda, feature engineering
#   - Incluye id_cohorte (quinquenio_nacimiento x sexo x provincia)
#   - Exporta: 03_base_entrenamiento.parquet (a nivel hogar, lista para usar)
# =========================================================================

rm(list = ls())
gc()

library(tidyverse)
library(arrow)
library(data.table)

# =========================================================================
# CONFIGURACION
# =========================================================================
ANIOS <- 2021:2025
RUTA_PERSONAS  <- "02_procesamiento/outputs/01_enemdu_personas_2021_2025.parquet"
RUTA_VIVIENDAS <- "02_procesamiento/outputs/02_enemdu_viviendas_2021_2025.parquet"
RUTA_OUT       <- "02_procesamiento/outputs/03_base_entrenamiento.parquet"

# =========================================================================
# CARGAR FUNCIONES
# =========================================================================
source("02_procesamiento/R/f_enemdu_asb.R")
source("02_procesamiento/R/f_enemdu_deficit_habitacional.R")
source("02_procesamiento/R/f_enemdu_jefe_hogar.R")
source("02_procesamiento/R/f_enemdu_vivienda_original.R")
source("02_procesamiento/R/f_enemdu_agregar_personas.R")
source("02_procesamiento/R/f_enemdu_ipm.R")
source("02_procesamiento/R/f_enemdu_nbi.R")
source("02_procesamiento/R/f_enemdu_cohortes.R")
source("02_procesamiento/R/f_enemdu_madre_soltera.R")

# =========================================================================
# PROCESAR ANIO POR ANIO
# =========================================================================
for (anio in ANIOS) {
  
  cat("\n========== AÑO", anio, "==========\n")
  gc()
  
  # --- Leer personas del año ---
  cat("Leyendo personas...\n")
  pers <- read_parquet(RUTA_PERSONAS) %>%
    mutate(periodo = as.character(periodo),
           id_hogar = as.character(id_hogar)) %>%
    filter(substr(periodo, 1, 4) == anio)
  
  # --- Leer viviendas del año ---
  cat("Leyendo viviendas...\n")
  viv <- read_parquet(RUTA_VIVIENDAS) %>%
    mutate(periodo = as.character(periodo),
           id_hogar = as.character(id_hogar)) %>%
    filter(substr(periodo, 1, 4) == anio)
  
  # --- Variables de cohorte (desde personas, antes de agregar) ---
  cat("Calculando cohortes...\n")
  cohortes <- f_enemdu_cohortes(pers)
  
  # --- Jefe de hogar ---
  cat("Jefe de hogar...\n")
  jefe <- f_enemdu_jefe_hogar(pers)
  
  # --- Agregacion de personas a nivel hogar ---
  cat("Agregando personas...\n")
  base_pers <- f_enemdu_agregar_personas(pers) %>%
    left_join(jefe, by = c("id_hogar", "periodo"))
  rm(jefe); gc()
  
  # --- Madre soltera ---
  cat("Indicador madre soltera...\n")
  base_madre <- f_enemdu_madre_soltera(pers)
  
  # --- IPM y NBI ---
  cat("Calculando IPM y NBI...\n")
  base_ipm <- f_enemdu_ipm(pers, viv)
  base_nbi <- f_enemdu_nbi(pers, viv)
  rm(pers); gc()
  
  # --- Vivienda ---
  cat("Procesando vivienda...\n")
  base_viv <- f_enemdu_asb(viv) %>%
    left_join(f_enemdu_deficit_habitacional(viv), by = c("id_hogar", "periodo")) %>%
    left_join(f_enemdu_vivienda_original(viv), by = c("id_hogar", "periodo"))
  rm(viv); gc()
  
  # --- Union final del año ---
  cat("Uniendo todo...\n")
  chunk <- base_viv %>%
    inner_join(base_pers, by = c("id_hogar", "periodo")) %>%
    left_join(base_ipm, by = c("id_hogar", "periodo")) %>%
    left_join(base_nbi, by = c("id_hogar", "periodo")) %>%
    left_join(base_madre, by = c("id_hogar", "periodo"))
  rm(base_viv, base_pers, base_ipm, base_nbi, base_madre); gc()
  
  # --- Feature engineering ---
  cat("Feature engineering...\n")
  chunk <- chunk %>%
    mutate(
      anio = anio,
      indice_hacinamiento = hogar_num_miembros / pmax(1, num_dormitorios, na.rm = TRUE),
      hacinamiento_critico = if_else(indice_hacinamiento > 3, 1, 0),
      interac_educ_formalidad = jefe_escolaridad * prop_formalidad_hogar,
      
      ipm_priv_count = (
        hogar_priv_educacion * 1.0 +
        hogar_priv_trabajo * 1.0 +
        hogar_priv_salud * 1.0 +
        if_else(hacinamiento_critico == 1 | ipm_saneamiento_inadecuado == 1 | deficit_total == 1, 1, 0) * 0.5 +
        if_else(ipm_basura_inadecuada == 1 | ipm_sin_internet == 1, 1, 0) * 0.5
      ),
      ipm_pobre = if_else(ipm_priv_count > 1.67, 1, 0),
      
      priv_vivienda_inadecuada = deficit_cuantitativo,
      priv_hacinamiento = hacinamiento_critico,
      nbi_total = (deficit_cuantitativo + hacinamiento_critico + 
                     nbi_priv_servicios + nbi_priv_dependencia + nbi_priv_asistencia),
      nbi_pobre = if_else(nbi_total >= 1, 1, 0),
      nbi_pobre_2dim = if_else(nbi_total >= 2, 1, 0)
    )
  
  # --- Unir id_cohorte a cada hogar ---
  cat("Uniendo cohortes...\n")
  chunk <- chunk %>%
    left_join(
      cohortes %>% distinct(id_hogar, periodo, id_cohorte, quinque_label, sexo),
      by = c("id_hogar", "periodo")
    )
  rm(cohortes); gc()
  
  cat(anio, "->", nrow(chunk), "hogares,", ncol(chunk), "columnas\n")
  
  # --- Guardar chunk ---
  write_parquet(chunk, paste0("02_procesamiento/outputs/chunk_", anio, ".parquet"))
  rm(chunk); gc()
}

# =========================================================================
# UNIR Y EXPORTAR
# =========================================================================
cat("\n========== UNIENDO AÑOS ==========\n")
lista <- list()
for (anio in ANIOS) {
  archivo <- paste0("02_procesamiento/outputs/chunk_", anio, ".parquet")
  if (file.exists(archivo)) {
    lista[[length(lista) + 1]] <- read_parquet(archivo)
  }
}
base_final <- bind_rows(lista)
rm(lista); gc()

cat("Total:", nrow(base_final), "hogares,", ncol(base_final), "columnas\n")
cat("Cohortes unicas:", n_distinct(base_final$id_cohorte, na.rm = TRUE), "\n")

write_parquet(base_final, RUTA_OUT)
cat("¡Listo! Exportado a:", RUTA_OUT, "\n")

# Limpiar chunks
for (anio in ANIOS) {
  archivo <- paste0("02_procesamiento/outputs/chunk_", anio, ".parquet")
  if (file.exists(archivo)) file.remove(archivo)
}
