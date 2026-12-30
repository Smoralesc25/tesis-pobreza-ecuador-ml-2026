# Funcion reutilizable: seleccion de predictores M1 a partir de EDA

seleccionar_predictores_m1 <- function(
    pp,
    cor_target,
    pca_cargas,
    metadatos = c("id_cohorte", "periodo", "anio", "mes", "t",
                  "n_hogares_muestra", "n_hogares_poblacion"),
    target = "ingpc",
    candidatos = NULL,
    excluir_endogenas = c("pobreza_linea", "pobreza_extrema",
                          "ipm_pobre", "nbi_pobre", "nbi_pobre_2dim"),
    excluir_duplicadas = c("total_miembros", "total_ocupados",
                           "hogar_sin_seg_salud", "hogar_priv_salud"),
    umbral_cor_pares = 0.85,
    cor_min = 0.10,
    vif_max = 10,
    max_predictores = 25,
    min_por_dominio = 1,
    dominios_objetivo = c("vivienda", "educacion", "laboral", "privacion", "hogar"),
    tiene_car = TRUE,
    etiqueta = "M1"
) {

  asignar_dominio <- function(vars) {
    case_when(
      str_detect(vars, "^(techo|pared|piso|deficit|def_hab|estado_|n_servicios|elec|saneamiento|agua|basura|cocina|num_cuartos|num_dormitorios|procedencia_agua|cocina_exclusiva|tipo_via_|tipo_vivienda_|tenencia_vivienda_|servicio_higienico_)") ~ "vivienda",
      str_detect(vars, "escolaridad|alfabetismo|profesional|analfabeto|asiste_escuela|rezago_escolar|ninis|nivel_predominante|priv_educacion|escolaridad_baja|ninos_no_escuela") ~ "educacion",
      str_detect(vars, "formalidad|ocup_|desempleo|informalidad|subocupacion|seg_social|seguridad|priv_trabajo|jefe_condact_|jefe_categoria_ocup_|diversidad_laboral|miembros_ocupados") ~ "laboral",
      str_detect(vars, "^(jefe_etnia_|jefe_estado_civil_)") ~ "hogar",
      str_detect(vars, "^(ipm_|nbi_)") ~ "privacion",
      str_detect(vars, "hacinamiento|dependiente|hogar_num_|miembros|hijos|madre_soltera|jefe_edad|jefe_experiencia|area_urbano|indice_hacinamiento") ~ "hogar",
      str_detect(vars, "^cod_(provincia|region)_") ~ "geografia",
      str_detect(vars, "^jefe_sexo") ~ "cohorte_fe",
      TRUE ~ "otros"
    )
  }

  cor_entre <- function(v1, v2, matriz) {
    if (!v1 %in% rownames(matriz) || !v2 %in% colnames(matriz)) return(0)
    matriz[v1, v2]
  }

  calcular_vif <- function(vars, datos) {
    if (!tiene_car || length(vars) < 2) return(NULL)
    vars_ok <- vars[vars %in% names(datos)]
    vars_ok <- vars_ok[sapply(vars_ok, function(v) var(datos[[v]], na.rm = TRUE) > 0)]
    if (length(vars_ok) < 2) return(NULL)

    fml <- as.formula(paste("ln_ingpc ~", paste(vars_ok, collapse = " + ")))
    mod <- tryCatch(lm(fml, data = datos), error = function(e) NULL)
    if (is.null(mod)) return(NULL)

    coef_ok <- !is.na(coef(mod))
    vars_est <- setdiff(names(coef(mod)[coef_ok]), "(Intercept)")
    if (length(vars_est) < 2) return(NULL)

    mod2 <- lm(as.formula(paste("ln_ingpc ~", paste(vars_est, collapse = " + "))), data = datos)
    vif_vals <- tryCatch(car::vif(mod2), error = function(e) NULL)
    if (is.null(vif_vals)) return(NULL)

    tibble(variable = names(vif_vals), VIF = as.numeric(vif_vals))
  }

  pp <- pp %>% mutate(ln_ingpc = log(pmax(.data[[target]], 1e-6)))

  cor_col <- if ("cor_ln_ingpc" %in% names(cor_target)) {
    "cor_ln_ingpc"
  } else if ("cor_ingpc" %in% names(cor_target)) {
    "cor_ingpc"
  } else {
    stop("cor_target debe incluir cor_ln_ingpc (ejecute script 06 actualizado).")
  }

  predictores_pp <- if (is.null(candidatos)) {
    setdiff(names(pp), c(metadatos, target, "ln_ingpc"))
  } else {
    intersect(candidatos, setdiff(names(pp), c(metadatos, target, "ln_ingpc")))
  }

  set.seed(123)
  pp_cor <- if (nrow(pp) > 15000) dplyr::slice_sample(pp, n = 15000) else pp
  mat_cor <- cor(pp_cor %>% select(all_of(predictores_pp)), use = "pairwise.complete.obs")

  detalle <- tibble(variable = predictores_pp) %>%
    left_join(
      cor_target %>%
        select(variable, !!sym(cor_col)) %>%
        mutate(abs_cor = abs(.data[[cor_col]])),
      by = "variable"
    ) %>%
    left_join(
      pca_cargas %>%
        mutate(peso_pca = if ("peso_pca" %in% names(.)) peso_pca else pmax(abs(PC1), abs(PC2), na.rm = TRUE)) %>%
        select(variable, peso_pca),
      by = "variable"
    ) %>%
    mutate(
      peso_pca = coalesce(peso_pca, 0),
      dominio = asignar_dominio(variable),
      estado  = "PENDIENTE",
      motivo  = NA_character_
    )

  actualizar <- function(idx, estado, motivo) {
    detalle$estado[idx] <<- estado
    detalle$motivo[idx] <<- motivo
  }

  marcar_vars <- function(vars, estado, motivo, solo = c("PENDIENTE", "PRESELECCIONADA")) {
    idx <- which(detalle$variable %in% vars & detalle$estado %in% solo)
    if (length(idx) > 0) actualizar(idx, estado, motivo)
  }

  marcar_vars(intersect(excluir_endogenas, detalle$variable), "EXCLUIDA",
              "Endogena: indicador directo de pobreza")
  marcar_vars(intersect(excluir_duplicadas, detalle$variable), "EXCLUIDA",
              "Duplicada exacta de otra variable")
  marcar_vars(detalle$variable[str_detect(detalle$variable, "^cod_(provincia|region)_")],
              "EXCLUIDA", "Absorbida por efecto fijo de cohorte (provincia/region)")
  marcar_vars(detalle$variable[str_detect(detalle$variable, "^jefe_sexo")],
              "EXCLUIDA", "Absorbida por efecto fijo de cohorte (sexo)")
  marcar_vars(detalle$variable[!is.na(detalle$abs_cor) & detalle$abs_cor < cor_min],
              "EXCLUIDA", paste0("Baja correlacion con ln(ingpc) (|r| < ", cor_min, ")"))
  marcar_vars(detalle$variable[is.na(detalle$abs_cor)], "EXCLUIDA",
              "Sin correlacion calculable (varianza cero o NA)")

  candidatas <- detalle %>%
    filter(estado == "PENDIENTE") %>%
    arrange(desc(abs_cor), desc(peso_pca))

  seleccionadas <- character()

  for (i in seq_len(nrow(candidatas))) {
    var <- candidatas$variable[i]
    if (length(seleccionadas) >= max_predictores) break

    conflictos <- vapply(seleccionadas, function(s) abs(cor_entre(var, s, mat_cor)), numeric(1))
    max_conf <- if (length(conflictos) > 0) max(conflictos, na.rm = TRUE) else 0

    if (max_conf >= umbral_cor_pares) {
      marcar_vars(var, "EXCLUIDA",
                  paste0("Colineal con ", seleccionadas[which.max(conflictos)],
                         " (|r|=", round(max_conf, 3), ")"))
      next
    }

    seleccionadas <- c(seleccionadas, var)
    marcar_vars(var, "PRESELECCIONADA",
                "Greedy: alta correlacion con ln(ingpc) y baja colinealidad")
  }

  # Candidatas que no alcanzaron a evaluarse por tope greedy
  marcar_vars(
    detalle$variable[detalle$estado == "PENDIENTE"],
    "EXCLUIDA",
    paste0("No entro al top ", max_predictores, " greedy")
  )

  for (dom in dominios_objetivo) {
    n_dom <- detalle %>%
      filter(variable %in% seleccionadas, dominio == dom) %>%
      nrow()
    if (n_dom >= min_por_dominio) next

    candidata_dom <- candidatas %>%
      filter(dominio == dom, !variable %in% seleccionadas) %>%
      slice(1)
    if (nrow(candidata_dom) == 0) next

    var <- candidata_dom$variable[1]
    conflictos <- vapply(seleccionadas, function(s) abs(cor_entre(var, s, mat_cor)), numeric(1))
    if (length(conflictos) > 0 && max(conflictos, na.rm = TRUE) >= umbral_cor_pares) next

    seleccionadas <- c(seleccionadas, var)
    marcar_vars(var, "PRESELECCIONADA", paste0("Cobertura dominio: ", dom))
  }

  if (tiene_car) {
    repeat {
      vif_df <- calcular_vif(seleccionadas, pp)
      if (is.null(vif_df) || nrow(vif_df) == 0) break
      vif_alto <- vif_df %>% filter(VIF > vif_max) %>% arrange(desc(VIF))
      if (nrow(vif_alto) == 0) break
      sacar <- vif_alto$variable[1]
      marcar_vars(sacar, "EXCLUIDA", paste0("VIF > ", vif_max, " tras preseleccion"),
                  solo = "PRESELECCIONADA")
      seleccionadas <- setdiff(seleccionadas, sacar)
      if (length(seleccionadas) < 3) break
    }
  }

  final <- seleccionadas

  detalle <- detalle %>%
    mutate(
      estado = case_when(
        variable %in% final ~ "ELEGIDA",
        estado == "PRESELECCIONADA" ~ "EXCLUIDA",
        estado == "PENDIENTE" ~ "EXCLUIDA",
        TRUE ~ estado
      ),
      motivo = if_else(variable %in% final, paste0("Predictor final ", etiqueta), motivo),
      motivo = if_else(estado == "EXCLUIDA" & is.na(motivo),
                       "Excluida en seleccion (sin motivo registrado)", motivo)
    )

  vif_final <- calcular_vif(final, pp)
  if (!is.null(vif_final)) {
    detalle <- detalle %>%
      left_join(vif_final %>% rename(vif_final = VIF), by = "variable")
  }

  predictores_final <- detalle %>%
    filter(estado == "ELEGIDA") %>%
    arrange(desc(abs_cor))

  list(
    detalle = detalle,
    predictores_final = predictores_final,
    n_pool = length(predictores_pp),
    n_elegidas = nrow(predictores_final)
  )
}
