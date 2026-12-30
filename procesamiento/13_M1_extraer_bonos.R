# =========================================================================
# 14_M1_extraer_bonos.R
# Extrae transferencias no contributivas (p75-p78) a nivel hogar ENEMDU.
#
#   Input:  02_procesamiento/outputs/01_enemdu_personas_2021_2025.parquet
#   Output: modelamiento/M1/outputs/14_bonos_enemdu_hogar.parquet
#
# Regla: bono_nc_pc = suma de montos del hogar / miembros del hogar.
#        NO usar promedios de cohorte en este paso.
# =========================================================================

rm(list = ls())
gc()

library(tidyverse)
library(arrow)

RUTA_PERSONAS <- "02_procesamiento/outputs/01_enemdu_personas_2021_2025.parquet"
RUTA_OUT_DIR  <- "03_modelo_cohortes_M1/modelamiento/M1/outputs"
RUTA_OUT      <- file.path(RUTA_OUT_DIR, "14_bonos_enemdu_hogar.parquet")

source("02_procesamiento/R/f_enemdu_bonos_nc.R")

if (!file.exists(RUTA_PERSONAS)) {
  stop("No existe ", RUTA_PERSONAS, ". Ejecute 01_unificar_personas.R")
}

cols <- c("id_hogar", "periodo", "p75", "p76", "p77", "p78", "fexp")
pers <- read_parquet(RUTA_PERSONAS, col_select = all_of(cols)) %>%
  mutate(
    id_hogar = as.character(id_hogar),
    periodo  = as.character(periodo)
  )

bonos <- f_enemdu_bonos_nc(pers)

dir.create(RUTA_OUT_DIR, recursive = TRUE, showWarnings = FALSE)
write_parquet(bonos, RUTA_OUT)

resumen <- bonos %>%
  group_by(anio) %>%
  summarise(
    n_hogares           = n(),
    pct_recibe_bono     = mean(recibe_bono_nc) * 100,
    bono_nc_pc_mediana  = median(bono_nc_pc[recibe_bono_nc == 1], na.rm = TRUE),
    bono_nc_pc_prom_pond = weighted.mean(bono_nc_pc, fexp),
    .groups = "drop"
  )

lines <- c(
  "RESUMEN — bonos no contributivos ENEMDU (hogar)",
  paste("Fecha:", Sys.time()),
  paste("Output:", RUTA_OUT),
  "",
  capture.output(print(resumen)),
  "",
  "Variables:",
  "  recibe_bono_nc, bono_nc_hogar_mes, bono_nc_pc (per capita del hogar)",
  "  bono_bdh_*, bono_jgl_* (desglose BDH vs JGL)"
)
writeLines(lines, file.path(RUTA_OUT_DIR, "14_resumen_bonos.txt"))

message("Exportado: ", RUTA_OUT, " (", nrow(bonos), " filas)")
