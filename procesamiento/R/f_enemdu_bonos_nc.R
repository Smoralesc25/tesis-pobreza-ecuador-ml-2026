# Transferencias no contributivas del hogar (BDH/programa p75-p76, JGL p77-p78)
# Agrega montos a nivel hogar y calcula bono per capita del hogar.
# IMPORTANTE: bono_nc_pc es especifico de cada hogar (no promedio de cohorte).

library(dplyr)

f_enemdu_bonos_nc <- function(df) {
  req <- c("id_hogar", "periodo", "p75", "p76", "p77", "p78")
  faltan <- setdiff(req, names(df))
  if (length(faltan) > 0) {
    stop("Faltan columnas para bonos: ", paste(faltan, collapse = ", "))
  }

  df %>%
    mutate(
      across(c(p75, p76, p77, p78, fexp), as.numeric),
      bono_bdh_mes = if_else(p75 == 1, pmax(replace_na(p76, 0), 0), 0),
      bono_jgl_mes = if_else(p77 == 1, pmax(replace_na(p78, 0), 0), 0),
      bono_nc_mes_persona = bono_bdh_mes + bono_jgl_mes
    ) %>%
    group_by(id_hogar, periodo) %>%
    summarise(
      bono_bdh_hogar_mes = sum(bono_bdh_mes, na.rm = TRUE),
      bono_jgl_hogar_mes = sum(bono_jgl_mes, na.rm = TRUE),
      bono_nc_hogar_mes  = sum(bono_nc_mes_persona, na.rm = TRUE),
      n_benef_bdh        = sum(p75 == 1, na.rm = TRUE),
      n_benef_jgl        = sum(p77 == 1, na.rm = TRUE),
      recibe_bono_nc     = as.integer(any(p75 == 1 | p77 == 1, na.rm = TRUE)),
      hogar_num_miembros = n(),
      fexp               = first(na.omit(fexp)),
      .groups = "drop"
    ) %>%
    mutate(
      hogar_num_miembros = pmax(hogar_num_miembros, 1L),
      bono_nc_pc  = bono_nc_hogar_mes / hogar_num_miembros,
      bono_bdh_pc = bono_bdh_hogar_mes / hogar_num_miembros,
      bono_jgl_pc = bono_jgl_hogar_mes / hogar_num_miembros,
      anio = as.integer(substr(as.character(periodo), 1, 4))
    )
}
