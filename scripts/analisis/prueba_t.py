import numpy as np
import pandas as pd
from scipy import stats

# ==============================================================================
# MÓDULO DE PRUEBAS ESTADÍSTICAS Y CONTRASTE DE HIPÓTESIS (prueba_t.py)
# Ubicación en tu IDE: scripts/analisis/prueba_t.py
# ==============================================================================

def calcular_cohen_d(grupo_ia, grupo_no_ia):
    """Calcula el tamaño del efecto (d de Cohen) entre dos grupos."""
    n1, n2 = len(grupo_ia), len(grupo_no_ia)
    if n1 < 2 or n2 < 2:
        return 0.0
    s1, s2 = np.std(grupo_ia, ddof=1), np.std(grupo_no_ia, ddof=1)
    s_pooled = np.sqrt(((n1 - 1) * s1**2 + (n2 - 1) * s2**2) / (n1 + n2 - 2))
    if s_pooled == 0:
        return 0.0
    return float((np.mean(grupo_ia) - np.mean(grupo_no_ia)) / s_pooled)


def ejecutar_prueba_t(df, etiqueta="General"):
    """
    Ejecuta el análisis comparativo completo de salarios entre vacantes con IA vs sin IA.
    Retorna un diccionario con estadísticas descriptivas, prueba t de Welch, Mann-Whitney U y d de Cohen.
    """
    grupo_ia = df[df["ia_status"].astype(str).str.lower() == "sí"]["annual_salary"].astype(float).values
    grupo_no_ia = df[df["ia_status"].astype(str).str.lower() == "no"]["annual_salary"].astype(float).values

    n_ia = len(grupo_ia)
    n_no_ia = len(grupo_no_ia)

    if n_ia == 0 or n_no_ia == 0:
        return {
            "etiqueta": etiqueta,
            "error": "Uno de los grupos no contiene vacantes suficientes para realizar la prueba."
        }

    # Descriptivos Grupo IA
    media_ia = float(np.mean(grupo_ia))
    mediana_ia = float(np.median(grupo_ia))
    std_ia = float(np.std(grupo_ia, ddof=1)) if n_ia > 1 else 0.0
    q25_ia, q75_ia = np.percentile(grupo_ia, [25, 75]) if n_ia > 1 else (media_ia, media_ia)

    # Descriptivos Grupo No IA
    media_no_ia = float(np.mean(grupo_no_ia))
    mediana_no_ia = float(np.median(grupo_no_ia))
    std_no_ia = float(np.std(grupo_no_ia, ddof=1)) if n_no_ia > 1 else 0.0
    q25_no_ia, q75_no_ia = np.percentile(grupo_no_ia, [25, 75]) if n_no_ia > 1 else (media_no_ia, media_no_ia)

    # Diferencias relativas
    dif_media_abs = media_ia - media_no_ia
    pct_dif_media = (dif_media_abs / media_no_ia * 100) if media_no_ia > 0 else 0.0

    dif_mediana_abs = mediana_ia - mediana_no_ia
    pct_dif_mediana = (dif_mediana_abs / mediana_no_ia * 100) if mediana_no_ia > 0 else 0.0

    # Pruebas Estadísticas
    # 1. Welch's t-test (no asume varianzas iguales)
    t_stat, p_val_t = stats.ttest_ind(grupo_ia, grupo_no_ia, equal_var=False) if (n_ia > 1 and n_no_ia > 1) else (0.0, 1.0)
    
    # 2. Mann-Whitney U test (no paramétrica)
    u_stat, p_val_u = stats.mannwhitneyu(grupo_ia, grupo_no_ia, alternative='two-sided') if (n_ia > 0 and n_no_ia > 0) else (0.0, 1.0)

    # 3. Tamaño del efecto (d de Cohen)
    cohen_d = calcular_cohen_d(grupo_ia, grupo_no_ia)

    # Clasificación del tamaño del efecto
    d_abs = abs(cohen_d)
    if d_abs < 0.2:
        efecto_desc = "Despreciable"
    elif d_abs < 0.5:
        efecto_desc = "Pequeño"
    elif d_abs < 0.8:
        efecto_desc = "Mediano"
    else:
        efecto_desc = "Grande"

    return {
        "etiqueta": etiqueta,
        "grupo_ia": {
            "n": int(n_ia),
            "media_mxn": round(media_ia, 2),
            "mediana_mxn": round(mediana_ia, 2),
            "desviacion_estandar": round(std_ia, 2),
            "q25": round(float(q25_ia), 2),
            "q75": round(float(q75_ia), 2)
        },
        "grupo_no_ia": {
            "n": int(n_no_ia),
            "media_mxn": round(media_no_ia, 2),
            "mediana_mxn": round(mediana_no_ia, 2),
            "desviacion_estandar": round(std_no_ia, 2),
            "q25": round(float(q25_no_ia), 2),
            "q75": round(float(q75_no_ia), 2)
        },
        "comparativa": {
            "diferencia_media_mxn": round(dif_media_abs, 2),
            "porcentaje_diferencia_media": round(pct_dif_media, 2),
            "diferencia_mediana_mxn": round(dif_mediana_abs, 2),
            "porcentaje_diferencia_mediana": round(pct_dif_mediana, 2)
        },
        "pruebas_hipotesis": {
            "t_student_welch": {
                "estadistico_t": round(float(t_stat), 4),
                "p_valor": round(float(p_val_t), 6),
                "significativo_95": bool(p_val_t < 0.05)
            },
            "mann_whitney_u": {
                "estadistico_u": round(float(u_stat), 4),
                "p_valor": round(float(p_val_u), 6),
                "significativo_95": bool(p_val_u < 0.05)
            },
            "tamano_efecto": {
                "cohen_d": round(cohen_d, 4),
                "interpretacion": efecto_desc
            }
        }
    }
