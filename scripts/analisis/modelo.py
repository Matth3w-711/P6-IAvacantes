import pandas as pd
import numpy as np
import statsmodels.api as sm
import statsmodels.formula.api as smf

# ==============================================================================
# MÓDULO DE MODELADO ESTADÍSTICO DE REGRESIÓN (modelo.py)
# Ubicación en tu IDE: scripts/analisis/modelo.py
# ==============================================================================

def ejecutar_modelo_ols(df):
    """
    Ajusta un modelo de Regresión Lineal Múltiple (OLS) para evaluar el impacto
    aislado de ia_status sobre el salario anual (annual_salary), controlando
    por las variables confusoras rol y modalidad.
    """
    df_model = df.copy()
    df_model["annual_salary"] = df_model["annual_salary"].astype(float)
    df_model["ia_status"] = df_model["ia_status"].astype(str).str.strip().str.lower()
    df_model["rol"] = df_model["rol"].astype(str).str.strip()
    df_model["modalidad"] = df_model["modalidad"].astype(str).str.strip().str.lower()

    if len(df_model) < 10:
        return {
            "error": "Muestra insuficiente de vacantes para ajustar un modelo estadístico de regresión."
        }

    try:
        formula = "annual_salary ~ C(ia_status) + C(rol) + C(modalidad)"
        model = smf.ols(formula, data=df_model).fit()

        coeficientes = {}
        for param, val in model.params.items():
            pval = float(model.pvalues[param])
            stderr = float(model.bse[param])
            tval = float(model.tvalues[param])
            ci_lower, ci_upper = model.conf_int().loc[param]

            coeficientes[param] = {
                "coeficiente": round(float(val), 2),
                "error_estandar": round(stderr, 2),
                "estadistico_t": round(tval, 4),
                "p_valor": round(pval, 6),
                "ic_95_inferior": round(float(ci_lower), 2),
                "ic_95_superior": round(float(ci_upper), 2),
                "significativo_95": bool(pval < 0.05)
            }

        return {
            "resumen_modelo": {
                "formula": formula,
                "n_observaciones": int(model.nobs),
                "r_cuadrado": round(float(model.rsquared), 4),
                "r_cuadrado_ajustado": round(float(model.rsquared_adj), 4),
                "estadistico_f": round(float(model.fvalue), 4) if model.fvalue is not None else None,
                "p_valor_modelo": round(float(model.f_pvalue), 6) if model.f_pvalue is not None else None
            },
            "coeficientes": coeficientes
        }

    except Exception as e:
        return {
            "error": f"Error ajustando el modelo estadístico OLS: {str(e)}"
        }
