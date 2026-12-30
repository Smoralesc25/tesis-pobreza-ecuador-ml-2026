# =========================================================================
# 05_generar_base_cpv.R
# Base hogar CPV 2022 con indicadores homologados a ENEMDU (M2)
# Reutiliza f_enemdu_* tras harmonizar CPV -> esquema ENEMDU
# Salida: 02_procesamiento/outputs/04_base_cpv_hogar.parquet
# =========================================================================

rm(list = ls())
gc()

library(tidyverse)
library(arrow)

RUTA_CPV_DIR <- NULL  # auto-detect en f_cpv_leer.R
RUTA_OUT     <- "02_procesamiento/outputs/04_base_cpv_hogar.parquet"
PERIODO      <- "2022"

source("02_procesamiento/R/f_cpv_leer.R")
source("02_procesamiento/R/f_cpv_harmonizar.R")
source("02_procesamiento/R/f_enemdu_asb.R")
source("02_procesamiento/R/f_enemdu_deficit_habitacional.R")
source("02_procesamiento/R/f_enemdu_vivienda_original.R")
source("02_procesamiento/R/f_enemdu_agregar_personas.R")
source("02_procesamiento/R/f_enemdu_jefe_hogar.R")
source("02_procesamiento/R/f_enemdu_ipm.R")
source("02_procesamiento/R/f_enemdu_nbi.R")
source("02_procesamiento/R/f_enemdu_madre_soltera.R")

cat("=== 05. Base CPV hogar (M2) ===\n\n")

bases <- f_cpv_leer_bases(RUTA_CPV_DIR)
if (is.null(bases)) {
  stop("Microdatos CPV no encontrados en ", RUTA_CPV_DIR)
}

hogar_raw <- f_cpv_filtrar_hogares(bases$hogar)
ids_ok <- unique(as.character(hogar_raw$ID_HOG))

hogar_n <- f_cpv_norm_names(hogar_raw)
viv_n <- f_cpv_norm_names(bases$vivienda) %>%
  filter(as.character(ID_VIV) %in% as.character(hogar_n$ID_VIV))

viv_hog <- hogar_n %>%
  select(ID_HOG, ID_VIV, INH, I01, I02, PARROQ, I04, I05, H01, H02, H04, H05, H09) %>%
  left_join(
    viv_n %>% select(-any_of(c("I01", "I02", "I04", "I05", "INH"))),
    by = "ID_VIV"
  )

pers_raw <- bases$persona %>%
  f_cpv_norm_names() %>%
  filter(as.character(ID_HOG) %in% ids_ok)

cat("Hogares particulares:", length(ids_ok), "\n")
cat("Personas:", nrow(pers_raw), "| Viviendas:", nrow(viv_raw), "\n")

pers <- f_cpv_harmonizar_persona(pers_raw)
viv  <- f_cpv_harmonizar_vivienda(viv_hog, hogar_raw)

jefe <- f_enemdu_jefe_hogar(pers)
base_pers <- f_enemdu_agregar_personas(pers) %>%
  left_join(jefe, by = c("id_hogar", "periodo"))
rm(jefe); gc()

base_madre <- f_enemdu_madre_soltera(pers)
base_ipm   <- f_enemdu_ipm(pers, viv)
base_nbi   <- f_enemdu_nbi(pers, viv)

base_viv <- f_enemdu_asb(viv) %>%
  left_join(f_enemdu_deficit_habitacional(viv), by = c("id_hogar", "periodo")) %>%
  left_join(f_enemdu_vivienda_original(viv), by = c("id_hogar", "periodo"))

geo <- viv %>%
  select(id_hogar, any_of(c("cod_provincia", "cod_canton", "cod_parroquia", "id_sector", "fexp_censo")))

chunk <- base_viv %>%
  inner_join(base_pers, by = c("id_hogar", "periodo")) %>%
  left_join(base_ipm, by = c("id_hogar", "periodo")) %>%
  left_join(base_nbi, by = c("id_hogar", "periodo")) %>%
  left_join(base_madre, by = c("id_hogar", "periodo")) %>%
  left_join(geo, by = "id_hogar")

chunk <- chunk %>%
  mutate(
    anio = as.integer(PERIODO),
    fexp = coalesce(fexp_censo, 1),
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
    nbi_total = (
      deficit_cuantitativo + hacinamiento_critico +
        nbi_priv_servicios + nbi_priv_dependencia + nbi_priv_asistencia
    ),
    nbi_pobre = if_else(nbi_total >= 1, 1, 0),
    nbi_pobre_2dim = if_else(nbi_total >= 2, 1, 0),
    fuente = "CPV_2022"
  )

dir.create(dirname(RUTA_OUT), showWarnings = FALSE, recursive = TRUE)
write_parquet(chunk, RUTA_OUT)

cat("Exportado:", RUTA_OUT, "\n")
cat("Hogares:", nrow(chunk), "| Columnas:", ncol(chunk), "\n")
