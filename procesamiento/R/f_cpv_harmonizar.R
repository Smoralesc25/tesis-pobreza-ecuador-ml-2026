# Harmoniza microdatos CPV 2022 al esquema ENEMDU para reutilizar f_enemdu_*.R
# Referencia: 08_scripts_viejos/info_mapa_pobreza/04_gen_var_censo_f_2023.R

library(dplyr)

f_cpv_norm_names <- function(df) {
  nm <- names(df)
  names(df) <- toupper(nm)
  df
}

f_cpv_p17r_a_p10 <- function(p17r, p18r) {
  p17r <- as.numeric(p17r)
  p18r <- as.numeric(p18r)
  p18r[is.na(p18r)] <- 0
  tibble(p10a = case_when(
    p17r %in% 1:3 ~ p17r,
    p17r == 4 & p18r <= 1 ~ 2L,
    p17r == 4 & p18r %in% 2:3 ~ 2L,
    p17r == 4 & p18r %in% 4:5 ~ 2L,
    p17r == 4 & p18r == 6 ~ 2L,
    p17r == 5 ~ 5L,
    p17r == 6 ~ 6L,
    p17r == 7 ~ 7L,
    p17r %in% c(8, 9) ~ 8L,
    p17r == 10 ~ 10L,
    p17r == 11 ~ 10L,
    TRUE ~ 1L
  ), p10b = case_when(
    p17r == 4 ~ pmin(p18r, 9),
    p17r %in% 5:11 ~ p18r,
    TRUE ~ 0L
  ))
}

f_cpv_p29_a_p42 <- function(p29) {
  case_when(
    as.numeric(p29) == 1 ~ 2L,
    as.numeric(p29) == 2 ~ 1L,
    as.numeric(p29) == 3 ~ 4L,
    as.numeric(p29) == 4 ~ 10L,
    as.numeric(p29) == 5 ~ 5L,
    as.numeric(p29) == 6 ~ 6L,
    as.numeric(p29) == 8 ~ 7L,
    TRUE ~ NA_integer_
  )
}

f_cpv_p30_a_p61b1 <- function(p30) {
  case_when(
    as.numeric(p30) %in% 1:3 ~ as.integer(p30),
    as.numeric(p30) %in% c(4, 5) ~ 4L,
    as.numeric(p30) %in% c(6, 7) ~ 5L,
    TRUE ~ 5L
  )
}

f_cpv_harmonizar_persona <- function(persona) {
  p <- f_cpv_norm_names(persona)

  edu <- f_cpv_p17r_a_p10(p$P17R, p$P18R)

  p %>%
    mutate(
      id_hogar = as.character(ID_HOG),
      periodo = "2022",
      p02 = as.numeric(P02),
      p03 = as.numeric(P03),
      p04 = as.numeric(P01),
      p06 = case_when(
        as.numeric(P31) == 1 ~ 5L,
        as.numeric(P31) == 5 ~ 1L,
        TRUE ~ as.integer(P31)
      ),
      p10a = edu$p10a,
      p10b = edu$p10b,
      p11 = case_when(as.numeric(P19) == 1 ~ 1L, TRUE ~ 2L),
      p15 = as.numeric(if ("P11R" %in% names(p)) .data[["P11R"]] else .data[["P15"]]),
      p21 = case_when(
        "P20" %in% names(p) & as.numeric(P20) == 1 ~ 1L,
        "P20" %in% names(p) & as.numeric(P20) == 2 ~ 12L,
        "P21" %in% names(p) & as.numeric(P21) == 1 ~ 1L,
        "P21" %in% names(p) & as.numeric(P21) == 2 ~ 12L,
        TRUE ~ NA_integer_
      ),
      p36 = as.numeric(P26),
      p42 = f_cpv_p29_a_p42(P29),
      p45 = 40,
      p47a = 0L,
      p61b1 = f_cpv_p30_a_p61b1(P30),
      empleo = if_else(as.numeric(P22) <= 6, 1L, 0L),
      condact = case_when(
        as.numeric(P22) <= 6 ~ 1L,
        as.numeric(P22) %in% c(7, 8) ~ 2L,
        TRUE ~ 4L
      ),
      ingpc = NA_real_,
      fexp = NA_real_,
      pobreza = NA_real_,
      epobreza = NA_real_
    ) %>%
    select(
      id_hogar, periodo, p02, p03, p04, p06, p10a, p10b, p11, p15, p21,
      p36, p42, p45, p47a, p61b1, empleo, condact, ingpc, fexp, pobreza, epobreza
    )
}

f_cpv_harmonizar_vivienda <- function(vivienda, hogar = NULL) {
  v <- f_cpv_norm_names(vivienda)

  out <- v %>%
    mutate(
      id_hogar = as.character(ID_HOG),
      periodo = "2022",
      id_vivienda = if ("ID_VIV" %in% names(v)) as.character(ID_VIV) else id_hogar,
      area = if_else(as.numeric(AUR) == 2, 2L, 1L),
      vi01 = case_when(
        as.numeric(D01) <= 3 ~ 1L,
        as.numeric(D01) == 4 ~ 2L,
        as.numeric(D01) %in% c(5, 7) ~ 2L,
        as.numeric(D01) == 6 ~ 3L,
        TRUE ~ 4L
      ),
      vi02 = case_when(
        as.numeric(V01) == 6 ~ 5L,
        as.numeric(V01) == 7 ~ 6L,
        as.numeric(V01) == 8 ~ 7L,
        TRUE ~ as.integer(V01)
      ),
      vi03a = as.numeric(V03),
      vi03b = as.numeric(V04),
      vi04a = as.numeric(V07),
      vi04b = as.numeric(V08),
      vi05a = case_when(
        as.numeric(V05) == 2 ~ 1L,
        as.numeric(V05) == 3 ~ 2L,
        as.numeric(V05) == 4 ~ 3L,
        as.numeric(V05) == 5 ~ 4L,
        as.numeric(V05) == 6 ~ 5L,
        as.numeric(V05) == 7 ~ 6L,
        as.numeric(V05) == 8 ~ 7L,
        TRUE ~ as.integer(V05)
      ),
      vi05b = as.numeric(V06),
      vi06 = as.numeric(V15),
      vi07 = as.numeric(H01),
      vi07b = if_else(as.numeric(H02) == 1, 1L, 0L),
      vi08 = case_when(
        as.numeric(H05) <= 2 ~ 1L,
        as.numeric(H05) == 4 ~ 2L,
        as.numeric(H05) == 3 ~ 3L,
        TRUE ~ 4L
      ),
      vi09 = case_when(
        as.numeric(V11) == 3 ~ 2L,
        as.numeric(V11) == 4 ~ 3L,
        as.numeric(V11) %in% c(5, 6) ~ 4L,
        as.numeric(V11) == 7 ~ 5L,
        TRUE ~ as.integer(V11)
      ),
      vi10 = as.numeric(V10),
      vi10a = as.numeric(V09),
      vi11 = case_when(
        as.numeric(V11) == 3 ~ 2L,
        as.numeric(V11) == 4 ~ 3L,
        as.numeric(V11) %in% c(5, 6) ~ 4L,
        as.numeric(V11) == 7 ~ 5L,
        TRUE ~ as.integer(V11)
      ),
      vi12 = if_else(as.numeric(V12) == 1, 1L, 2L),
      vi13 = case_when(
        as.numeric(V14) <= 2 ~ 2L,
        as.numeric(V14) %in% c(3, 6) ~ 1L,
        as.numeric(V14) %in% c(4, 5) ~ 3L,
        TRUE ~ as.integer(V14)
      ),
      vi14 = case_when(
        as.numeric(H09) %in% 1:2 ~ 1L,
        as.numeric(H09) == 3 ~ 2L,
        as.numeric(H09) == 4 ~ 3L,
        as.numeric(H09) == 5 ~ 4L,
        TRUE ~ as.integer(H09)
      ),
      vi101 = case_when(
        as.numeric(V10) == 1 ~ 2L,
        as.numeric(V10) == 2 ~ 1L,
        TRUE ~ 0L
      ),
      vi20 = if ("V16" %in% names(v)) if_else(as.numeric(V16) == 1, 1L, 2L) else NA_integer_
    ) %>%
    select(
      id_hogar, periodo, id_vivienda, area,
      vi01, vi02, vi03a, vi03b, vi04a, vi04b, vi05a, vi05b,
      vi06, vi07, vi07b, vi08, vi09, vi10, vi10a, vi11, vi12, vi13, vi14, vi101, vi20
    )

  if (!is.null(hogar)) {
    h <- f_cpv_norm_names(hogar) %>%
      transmute(
        id_hogar = as.character(ID_HOG),
        cod_provincia = sprintf("%02d", as.integer(I01)),
        cod_canton = if ("I02" %in% names(hogar)) as.character(I02) else NA_character_,
        cod_parroquia = if ("PARROQ" %in% names(hogar)) as.character(PARROQ) else NA_character_,
        id_sector = paste0(
          if ("PARROQ" %in% names(hogar)) as.character(PARROQ) else "",
          if ("I04" %in% names(hogar)) as.character(I04) else "",
          if ("I05" %in% names(hogar)) as.character(I05) else ""
        ),
        fexp_censo = if ("EXP" %in% names(hogar)) as.numeric(EXP) else 1
      )
    out <- out %>% left_join(h, by = "id_hogar")
  }

  out
}

f_cpv_filtrar_hogares <- function(hogar) {
  h <- f_cpv_norm_names(hogar)
  if (!"INH" %in% names(h)) return(h)
  h %>% filter(as.character(INH) != "00")
}
