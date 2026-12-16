import os
import sys
import json
import numpy as np
import pandas as pd

CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
if CURRENT_DIR not in sys.path:
    sys.path.insert(0, CURRENT_DIR)

from prueba_t import ejecutar_prueba_t
from modelo import ejecutar_modelo_ols

# ==============================================================================
# MÓDULO DE ORQUESTACIÓN Y MÉTRICAS CENTRALES (metricas.py)
# Ubicación en tu IDE: scripts/analisis/metricas.py
# ==============================================================================

# PISO MÍNIMO REALISTA DE SALARIO ANUAL EN MÉXICO (MXN)
# Vacantes con menos de $36,000 MXN/año ($3,000 MXN/mes) son placeholders ($1), errores de captura o datos no anualizados.
PISO_MINIMO_SALARIO_ANUAL = 36000.0

def calcular_outliers_iqr_por_puesto(df):
    """
    Calcula los límites dinámicos mediante IQR por puesto (o fallback a rol/global si n < 4).
    Establece además un piso mínimo laboral de $36,000 MXN/año para excluir automáticamente 
    placeholders de $1 MXN o datos no anualizados ($1200 MXN).
    Retorna el DataFrame etiquetado con la columna 'outlier' ('sí'/'no').
    """
    df_work = df.copy()
    df_work["annual_salary"] = df_work["annual_salary"].astype(float)

    # 1. Límites globales (fallback final)
    g_q25 = float(df_work["annual_salary"].quantile(0.25)) if len(df_work) > 0 else 0.0
    g_q75 = float(df_work["annual_salary"].quantile(0.75)) if len(df_work) > 0 else 0.0
    g_iqr = g_q75 - g_q25
    g_lim_inf = max(PISO_MINIMO_SALARIO_ANUAL, g_q25 - 1.5 * g_iqr)
    g_lim_sup = g_q75 + 1.5 * g_iqr

    # 2. Límites por Rol
    roles_limites = {}
    for rol, group in df_work.groupby("rol"):
        if len(group) >= 4:
            q25 = float(group["annual_salary"].quantile(0.25))
            q75 = float(group["annual_salary"].quantile(0.75))
            iqr = q75 - q25
            lim_inf = max(PISO_MINIMO_SALARIO_ANUAL, q25 - 1.5 * iqr)
            lim_sup = q75 + 1.5 * iqr
            roles_limites[rol] = {
                "mediana": round(float(group["annual_salary"].median()), 2),
                "q25": round(q25, 2),
                "q75": round(q75, 2),
                "iqr": round(iqr, 2),
                "limite_inferior": round(lim_inf, 2),
                "limite_superior": round(lim_sup, 2)
            }
        else:
            roles_limites[rol] = {
                "mediana": round(float(group["annual_salary"].median()), 2) if len(group) > 0 else 0.0,
                "q25": round(g_q25, 2),
                "q75": round(g_q75, 2),
                "iqr": round(g_iqr, 2),
                "limite_inferior": round(g_lim_inf, 2),
                "limite_superior": round(g_lim_sup, 2)
            }

    # 3. Límites por Puesto
    puestos_limites = {}
    outliers_flags = []

    for idx, row in df_work.iterrows():
        puesto = str(row["puesto"]).strip()
        rol = str(row["rol"]).strip()
        salario = float(row["annual_salary"])

        if puesto not in puestos_limites:
            group_puesto = df_work[df_work["puesto"] == puesto]
            n_puesto = len(group_puesto)

            if n_puesto >= 4:
                q25 = float(group_puesto["annual_salary"].quantile(0.25))
                q75 = float(group_puesto["annual_salary"].quantile(0.75))
                iqr = q75 - q25
                mediana = float(group_puesto["annual_salary"].median())
                lim_inf = max(PISO_MINIMO_SALARIO_ANUAL, q25 - 1.5 * iqr)
                lim_sup = q75 + 1.5 * iqr
                metodo = "puesto_directo"
            elif rol in roles_limites:
                lim = roles_limites[rol]
                mediana = float(group_puesto["annual_salary"].median()) if n_puesto > 0 else lim["mediana"]
                q25, q75, iqr = lim["q25"], lim["q75"], lim["iqr"]
                lim_inf, lim_sup = lim["limite_inferior"], lim["limite_superior"]
                metodo = "fallback_rol"
            else:
                mediana = float(group_puesto["annual_salary"].median()) if n_puesto > 0 else 0.0
                q25, q75, iqr = g_q25, g_q75, g_iqr
                lim_inf, lim_sup = g_lim_inf, g_lim_sup
                metodo = "fallback_global"

            puestos_limites[puesto] = {
                "n_vacantes": n_puesto,
                "rol": rol,
                "metodo_calculo": metodo,
                "mediana_salario_mxn": round(mediana, 2),
                "q25_mxn": round(q25, 2),
                "q75_mxn": round(q75, 2),
                "iqr_mxn": round(iqr, 2),
                "limite_inferior_mxn": round(lim_inf, 2),
                "limite_superior_mxn": round(lim_sup, 2)
            }

        lim_inf_eval = puestos_limites[puesto]["limite_inferior_mxn"]
        lim_sup_eval = puestos_limites[puesto]["limite_superior_mxn"]

        es_outlier = "sí" if (salario < lim_inf_eval or salario > lim_sup_eval) else "no"
        outliers_flags.append(es_outlier)

    df_work["outlier"] = outliers_flags
    return df_work, puestos_limites


def consolidar_reporte_metricas_json(df_raw_consolidado, df_clean_all, df_clean_no_outliers, conteo_fuentes):
    """Consolida las métricas para resultados/metricas.json"""
    total_crudo = len(df_raw_consolidado)
    total_procesado = len(df_clean_all)
    total_outliers = int((df_clean_all["outlier"].astype(str).str.lower() == "sí").sum()) if "outlier" in df_clean_all.columns else 0
    total_final_analizado = len(df_clean_no_outliers)

    prueba_t_macro = ejecutar_prueba_t(df_clean_no_outliers, etiqueta="Hipotesis_Original_Macro")
    df_reinterpretado = df_clean_no_outliers[df_clean_no_outliers["exclusividad"].astype(str).str.lower() == "no"].copy()
    prueba_t_reinterpretada = ejecutar_prueba_t(df_reinterpretado, etiqueta="Hipotesis_Reinterpretada_Micro")
    modelo_ols = ejecutar_modelo_ols(df_clean_no_outliers)

    desglose_roles = {}
    for rol, grp in df_clean_no_outliers.groupby("rol"):
        salarios = grp["annual_salary"].astype(float)
        grp_ia = grp[grp["ia_status"].astype(str).str.lower() == "sí"]
        grp_no_ia = grp[grp["ia_status"].astype(str).str.lower() == "no"]

        desglose_roles[rol] = {
            "total_vacantes": len(grp),
            "vacantes_ia": len(grp_ia),
            "vacantes_no_ia": len(grp_no_ia),
            "proporcion_ia_pct": round(len(grp_ia) / len(grp) * 100, 2) if len(grp) > 0 else 0.0,
            "salario_mediano_mxn": round(float(salarios.median()), 2) if len(salarios) > 0 else 0.0,
            "salario_promedio_mxn": round(float(salarios.mean()), 2) if len(salarios) > 0 else 0.0,
            "salario_mediano_ia_mxn": round(float(grp_ia["annual_salary"].astype(float).median()), 2) if len(grp_ia) > 0 else 0.0,
            "salario_mediano_no_ia_mxn": round(float(grp_no_ia["annual_salary"].astype(float).median()), 2) if len(grp_no_ia) > 0 else 0.0
        }

    return {
        "metadata_general": {
            "proyecto": "Proyecto 6 - IA en vacantes vs Salarios",
            "descripcion": "Resultados estadísticos integrales, pruebas de hipótesis y modelo de regresión.",
            "resumen_volumenes": {
                "total_registros_evaluados": total_crudo,
                "total_vacantes_validas_procesadas": total_procesado,
                "outliers_identificados_excluidos": total_outliers,
                "porcentaje_outliers_excluidos": round(total_outliers / total_procesado * 100, 2) if total_procesado > 0 else 0.0,
                "total_vacantes_finales_analizadas": total_final_analizado
            },
            "vacantes_por_fuente": conteo_fuentes
        },
        "analisis_estadistico": {
            "hipotesis_original_macro": prueba_t_macro,
            "hipotesis_reinterpretada_micro": prueba_t_reinterpretada,
            "modelo_regresion_ols": modelo_ols
        },
        "desglose_por_rol": desglose_roles
    }
