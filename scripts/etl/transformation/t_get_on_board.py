import os
import sys
import json
import csv
import re
import unicodedata

# ==============================================================================
# SCRIPT DE TRANSFORMACIÓN AUTOMATIZADA - GET ON BOARD (t_get_on_board.py)
# Ubicación en tu IDE: scripts/etl/transformation/t_get_on_board.py
# ==============================================================================

CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))

# Buscar dinámicamente el directorio raíz del proyecto (P6-IAvacantes) fuera de 'scripts'
if "scripts" in CURRENT_DIR:
    dir_check = CURRENT_DIR
    BASE_DIR = CURRENT_DIR
    while dir_check != os.path.dirname(dir_check):
        if os.path.basename(dir_check) == "scripts":
            BASE_DIR = os.path.dirname(dir_check)
            break
        dir_check = os.path.dirname(dir_check)
else:
    BASE_DIR = CURRENT_DIR

# Agregar scripts/etl al sys.path para importar keywords.py
ETL_DIR = os.path.join(BASE_DIR, "scripts", "etl")
if ETL_DIR not in sys.path:
    sys.path.insert(0, ETL_DIR)

from keywords import es_puesto_ti, detectar_rol_y_puesto, evaluar_exclusividad_ia, limpiar_texto_unicode

# Rutas oficiales relativas a la raíz del proyecto
RAW_PATH = os.path.join(BASE_DIR, "datos", "crudos", "raw_get_on_board.json")
PROC_PATH = os.path.join(BASE_DIR, "datos", "procesados", "processed_get_on_board.csv")

# -----------------------------------------------------------------------------
# PARÁMETROS FINANCIEROS Y CONSTANTES DEL PROYECTO
# -----------------------------------------------------------------------------
USD_TO_MXN = 20.0
MESES_ANUALES = 12


def es_ubicacion_valida_gob(item):
    """
    Criterio de Ubicación:
    - Válida si menciona explícitamente a México en URL, descripción o país/ciudad.
    - Válida si es remoto abierto (fully_remote o remote flag) aplicable a México/LATAM
      y no impone residencia exclusiva en el extranjero (ej. USA only, Europe only).
    - Descartada si es presencial o híbrida exclusiva de otra ciudad/país fuera de México.
    """
    url_val = str(item.get("url_vacante", "")).lower()
    desc_val = limpiar_texto_unicode(item.get("description", "")).lower()
    loc_val = limpiar_texto_unicode(item.get("location", "")).lower()
    mod_val = item.get("remote_modality", "")
    rem_val = item.get("remote", False)
    zone_val = str(item.get("remote_zone") or "").lower()

    # 1. Si menciona México directamente en cualquier campo -> VÁLIDA
    patron_mexico = r"\b(mexico|méxico|cdmx|guadalajara|monterrey|jalisco|zapopan|queretaro|puebla|mexicali)\b"
    if re.search(patron_mexico, url_val) or re.search(patron_mexico, desc_val) or re.search(patron_mexico, loc_val):
        return True, "mexico"

    # 2. Descarte por restricciones explícitas de residencia extranjera en descripción
    restricciones_desc = [
        r"\bmust be based in the us\b", r"\bmust be located in the us\b", r"\bus candidates only\b",
        r"\bauthorized to work in the u\.s\b", r"\bauthorized to work in the us\b",
        r"\be-verify\b", r"\bform i-9\b", r"\bbased in the eu\b", r"\bbased in canada\b"
    ]
    for rest in restricciones_desc:
        if re.search(rest, desc_val):
            return False, None

    # 3. Si es Remoto abierto (fully_remote o remote flag activo)
    if rem_val or mod_val == "fully_remote":
        if any(z in zone_val for z in ["usa only", "us only", "europe only", "canada only"]):
            return False, None
        return True, "mexico"

    # 4. Presencial o híbrida sin mención a México -> Descartada
    return False, None


def normalizar_salario_gob(item):
    """
    Normalización de salario a MXN anual:
    Get on Board entrega salarios en USD mensuales.
    Fórmula: promedio_mensual_usd * 12 meses * 20.0 MXN/USD
    """
    sal_min = item.get("min_salary")
    sal_max = item.get("max_salary")

    try:
        min_val = float(sal_min) if sal_min is not None else 0.0
        max_val = float(sal_max) if sal_max is not None else 0.0

        if min_val > 0.0 or max_val > 0.0:
            if min_val > 0.0 and max_val > 0.0:
                prom_mensual = (min_val + max_val) / 2.0
            else:
                prom_mensual = max(min_val, max_val)

            ann_sal_mxn = round(prom_mensual * MESES_ANUALES * USD_TO_MXN, 2)
            return ann_sal_mxn
    except (ValueError, TypeError):
        pass

    return None


def transform_get_on_board():
    """
    Transforma el archivo crudo raw_get_on_board.json en el dataset procesado processed_get_on_board.csv.
    Aplica la prioridad de descarte: Ubicación -> Salario -> Puesto no TI.
    Conserva en el dataset las vacantes TI válidas incluso si su puesto general es 'sin coincidencias'.
    """
    if not os.path.exists(RAW_PATH):
        print(f"[ERROR] No se encontró el archivo de origen en: {RAW_PATH}")
        return

    os.makedirs(os.path.dirname(PROC_PATH), exist_ok=True)

    if os.path.exists(PROC_PATH):
        os.remove(PROC_PATH)

    with open(RAW_PATH, "r", encoding="utf-8") as f:
        raw_data = json.load(f)

    rows = []
    descartadas_ubicacion = 0
    descartadas_salario = 0
    descartadas_puesto = 0
    descartadas_sin_coincidencia = 0
    idx_valid = 1

    print("=" * 65)
    print("      INICIANDO TRANSFORMACIÓN DE GET ON BOARD (t_get_on_board.py)")
    print("=" * 65)
    print(f"-> Total registros cargados desde raw_get_on_board.json: {len(raw_data)}")

    for item in raw_data:
        title_raw = str(item.get("title", ""))
        desc_raw = str(item.get("description", ""))
        job_url = str(item.get("url_vacante") or item.get("url") or "")
        ext_date = str(item.get("extraction_date", ""))

        title_clean = limpiar_texto_unicode(title_raw)
        desc_clean = limpiar_texto_unicode(desc_raw)

        # -------------------------------------------------------------
        # FILTRO 1: UBICACIÓN (México o Remoto elegible)
        # -------------------------------------------------------------
        es_valida_loc, loc_final = es_ubicacion_valida_gob(item)
        if not es_valida_loc:
            descartadas_ubicacion += 1
            continue

        # -------------------------------------------------------------
        # FILTRO 2: SALARIO (Evaluación estructurada USD -> MXN anual)
        # -------------------------------------------------------------
        annual_sal = normalizar_salario_gob(item)

        if annual_sal is None or annual_sal <= 0.0:
            descartadas_salario += 1
            continue

        # -------------------------------------------------------------
        # FILTRO 3: PUESTO TECNOLÓGICO (es_puesto_ti)
        # -------------------------------------------------------------
        if not es_puesto_ti(title_clean):
            descartadas_puesto += 1
            continue

        # -------------------------------------------------------------
        # ESTANDARIZACIÓN DE ROL Y PUESTO GENERAL
        # -------------------------------------------------------------
        rol, puesto_general = detectar_rol_y_puesto(title_clean, desc_clean)

        if puesto_general == "sin coincidencias":
            descartadas_sin_coincidencia += 1

        # -------------------------------------------------------------
        # EVALUACIÓN DE IA Y EXCLUSIVIDAD
        # -------------------------------------------------------------
        ia_status, exclusividad, ia_terms = evaluar_exclusividad_ia(title_clean, desc_clean, puesto_general)

        mod_val = item.get("remote_modality", "remoto")
        modalidad_str = "remoto" if item.get("remote", False) or mod_val == "fully_remote" else "presencial"

        rows.append({
            "id_general": f"get_on_board{idx_valid}",
            "url_vacante": job_url,
            "source": "getonbrd",
            "extraction_date": ext_date,
            "titulo": title_clean,
            "rol": rol,
            "puesto": puesto_general,
            "exclusividad": exclusividad,
            "annual_salary": float(annual_sal),
            "salary_currency": "MXN",
            "ia_status": ia_status,
            "ia_terms": ia_terms,
            "modalidad": modalidad_str,
            "location": loc_final or "mexico"
        })

        idx_valid += 1

    headers = [
        "id_general", "url_vacante", "source", "extraction_date",
        "titulo", "rol", "puesto", "exclusividad", "annual_salary",
        "salary_currency", "ia_status", "ia_terms", "modalidad", "location"
    ]

    with open(PROC_PATH, "w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=headers)
        writer.writeheader()
        writer.writerows(rows)

    print("\nTransformación finalizada exitosamente.")
    print(f"- Descartadas por Ubicación no válida: {descartadas_ubicacion}")
    print(f"- Descartadas por falta de Salario: {descartadas_salario}")
    print(f"- Descartadas por Puesto No TI (Blacklist/No Whitelist): {descartadas_puesto}")
    print(f"- Registros procesados VÁLIDOS conservados: {len(rows)}")
    print(f"- Vacantes aprobadas con Puesto 'sin coincidencias': {descartadas_sin_coincidencia}")
    print(f"-> Archivo generado: {PROC_PATH}")
    print("=" * 65)


if __name__ == "__main__":
    transform_get_on_board()
