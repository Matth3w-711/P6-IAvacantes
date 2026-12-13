import os
import sys
import json
import csv
import re
import unicodedata

# ==============================================================================
# SCRIPT DE TRANSFORMACIÓN AUTOMATIZADA - REMOTE OK (t_remote_ok.py)
# Ubicación en tu IDE: scripts/etl/transformation/t_remote_ok.py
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
RAW_PATH = os.path.join(BASE_DIR, "datos", "crudos", "raw_remote_ok.json")
PROC_PATH = os.path.join(BASE_DIR, "datos", "procesados", "processed_remote_ok.csv")

USD_TO_MXN = 20.0
EUR_TO_MXN = 21.5
HORAS_ANUALES = 2080  # 40 horas/semana * 52 semanas


def es_ubicacion_valida_remote_ok(loc_str, desc_str):
    """
    Evaluación de ubicación para Remote OK:
    - Conserva si menciona explícitamente a México/LATAM.
    - Conserva si es remoto abierto / global (Remote, Worldwide, Anywhere) y NO excluye con países/ciudades ajenas.
    - Descarta si es exclusivo de USA, UK, Europa, Canadá u otros países/ciudades extranjeras.
    """
    loc_clean = limpiar_texto_unicode(loc_str).lower() if loc_str else ""
    desc_clean = limpiar_texto_unicode(desc_str).lower() if desc_str else ""

    # 1. Si menciona México directamente -> VÁLIDA
    patron_mexico = r"\b(mexico|méxico|cdmx|guadalajara|monterrey|jalisco|zapopan)\b"
    if re.search(patron_mexico, loc_clean) or re.search(patron_mexico, desc_clean):
        return True, "Mexico"

    # 2. Descarte por mención a país/región o ciudad extranjera en location
    excluidos_loc = [
        "united states", "usa", "us", "u.s.", "eeuu", "eua", "uk", "united kingdom", "england",
        "europe", "europa", "canada", "canadá", "germany", "berlin", "spain", "españa", "madrid", "barcelona",
        "france", "paris", "australia", "sydney", "melbourne", "toronto", "vancouver", "ontario", "quebec",
        "new york", "los angeles", "san francisco", "california", "redwood city", "seattle", "washington",
        "denver", "colorado", "chicago", "illinois", "salt lake city", "orlando", "florida", "austin", "texas",
        "brazil", "brasil", "argentina", "colombia", "chile", "peru", "perú", "india", "philippines"
    ]
    for exc in excluidos_loc:
        if re.search(rf"\b{re.escape(exc)}\b", loc_clean):
            return False, None

    # 3. Descarte si la descripción exige residencia/autorización exclusiva extranjera
    restricciones_desc = [
        r"\bmust be based in the us\b", r"\bmust be located in the us\b", r"\bus candidates only\b",
        r"\bauthorized to work in the u\.s\b", r"\bauthorized to work in the us\b",
        r"\be-verify\b", r"\bform i-9\b", r"\bbased in the eu\b", r"\bbased in canada\b"
    ]
    for rest in restricciones_desc:
        if re.search(rest, desc_clean):
            return False, None

    # 4. Si la ubicación es remota abierta (Remote, Worldwide, Anywhere)
    if any(term in loc_clean for term in ["remote", "worldwide", "anywhere", "global", "remoto"]) or not loc_clean:
        return True, "Mexico"

    return False, None


def extraer_salario_remote_ok(item, desc_clean="", title_clean=""):
    """
    Parsea y homologa el salario a base anual en MXN para Remote OK.
    Primero evalúa los campos estructurados (salary_min, salary_max).
    Si faltan o son 0, utiliza expresiones regulares inteligentes sobre la descripción.
    """
    sal_min = item.get("salary_min")
    sal_max = item.get("salary_max")
    ann_sal = None

    try:
        min_val = float(sal_min) if sal_min is not None else 0
        max_val = float(sal_max) if sal_max is not None else 0

        if min_val > 0 or max_val > 0:
            if min_val > 0 and max_val > 0:
                prom = (min_val + max_val) / 2.0
            else:
                prom = max(min_val, max_val)
            ann_sal = round(prom * USD_TO_MXN, 2)
    except (ValueError, TypeError):
        ann_sal = None

    if ann_sal is not None and ann_sal >= 50000.0:
        return ann_sal

    # Plan B: Regex inteligente sobre descripción y título
    texto = (str(title_clean or "") + " " + str(desc_clean or "")).strip()
    if not texto:
        return None

    # 1. Rango por hora: ej. "$30 - $50 / hr"
    patron_rango_hora = r"\$\s*(\d{1,3}(?:\.\d{1,2})?)\s*(?:-|to|a)\s*\$\s*(\d{1,3}(?:\.\d{1,2})?)\s*(?:\/|\s*per\s*|\s*al?\s*)(?:hr|hour|hora)"
    match_rh = re.search(patron_rango_hora, texto, re.IGNORECASE)
    if match_rh:
        try:
            h_min = float(match_rh.group(1))
            h_max = float(match_rh.group(2))
            if 10.0 <= h_min <= 300.0 and 10.0 <= h_max <= 300.0:
                h_prom = (h_min + h_max) / 2.0
                return round(h_prom * HORAS_ANUALES * USD_TO_MXN, 2)
        except ValueError:
            pass

    # 2. Tarifa horaria única: ej. "$40 per hour"
    patron_hora_unica = r"\$\s*(\d{1,3}(?:\.\d{1,2})?)\s*(?:\/|\s*per\s*|\s*al?\s*)(?:hr|hour|hora)"
    match_hu = re.search(patron_hora_unica, texto, re.IGNORECASE)
    if match_hu:
        try:
            h_val = float(match_hu.group(1))
            if 10.0 <= h_val <= 300.0:
                return round(h_val * HORAS_ANUALES * USD_TO_MXN, 2)
        except ValueError:
            pass

    # 3. Rango en miles (k): ej. "$100k - $140k"
    patron_rango_k = r"\$\s*(\d{2,3})\s*k\s*(?:-|to|a)\s*\$\s*(\d{2,3})\s*k"
    match_k = re.search(patron_rango_k, texto, re.IGNORECASE)
    if match_k:
        try:
            min_val = float(match_k.group(1)) * 1000
            max_val = float(match_k.group(2)) * 1000
            prom = (min_val + max_val) / 2.0
            return round(prom * USD_TO_MXN, 2)
        except ValueError:
            pass

    # 4. Rango numérico estándar: ej. "$80,000 - $120,000"
    patron_rango = r"\$\s*([\d,]+)\s*(?:-|to|a)\s*\$\s*([\d,]+)"
    match_rango = re.search(patron_rango, texto, re.IGNORECASE)
    if match_rango:
        try:
            min_val = float(match_rango.group(1).replace(",", ""))
            max_val = float(match_rango.group(2).replace(",", ""))
            if min_val >= 20000 and max_val >= 20000:
                prom = (min_val + max_val) / 2.0
                return round(prom * USD_TO_MXN, 2)
            elif 1500 <= min_val < 20000 and 1500 <= max_val < 20000:
                prom = (min_val + max_val) / 2.0
                return round(prom * 12.0 * USD_TO_MXN, 2)
        except ValueError:
            pass

    # 5. Salario explícito anual: ej. "salary of $120,000"
    patron_unico = r"(?:annual salary|base salary|salary)\s*(?:is|of|:)?\s*\$\s*([\d,]+)"
    match_unico = re.search(patron_unico, texto, re.IGNORECASE)
    if match_unico:
        try:
            val = float(match_unico.group(1).replace(",", ""))
            if val >= 20000:
                return round(val * USD_TO_MXN, 2)
            elif 1500 <= val < 20000:
                return round(val * 12.0 * USD_TO_MXN, 2)
        except ValueError:
            pass

    return None


def transform_remote_ok():
    """
    Transforma el archivo crudo raw_remote_ok.json en el dataset procesado processed_remote_ok.csv.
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
    print("      INICIANDO TRANSFORMACIÓN DE REMOTE OK (t_remote_ok.py)")
    print("=" * 65)
    print(f"-> Total registros cargados desde raw_remote_ok.json: {len(raw_data)}")

    for item in raw_data:
        title_raw = str(item.get("position") or item.get("title") or "")
        desc_raw = str(item.get("description", ""))
        location_raw = str(item.get("location", ""))
        job_url = str(item.get("url_vacante") or item.get("url") or "")
        ext_date = str(item.get("extraction_date", ""))
        modalidad_raw = str(item.get("modalidad", "remoto"))

        title_clean = limpiar_texto_unicode(title_raw)
        desc_clean = limpiar_texto_unicode(desc_raw)

        # -------------------------------------------------------------
        # FILTRO 1: UBICACIÓN (México o Remoto elegible)
        # -------------------------------------------------------------
        es_valida, loc_final = es_ubicacion_valida_remote_ok(location_raw, desc_clean)
        if not es_valida:
            descartadas_ubicacion += 1
            continue

        # -------------------------------------------------------------
        # FILTRO 2: SALARIO (Evaluación estructurada + Regex)
        # -------------------------------------------------------------
        annual_sal = extraer_salario_remote_ok(item, desc_clean, title_clean)

        if annual_sal is None or annual_sal < 50000.0:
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

        rows.append({
            "id_general": f"remote_ok{idx_valid}",
            "url_vacante": job_url,
            "source": "remote_ok",
            "extraction_date": ext_date,
            "titulo": title_clean,
            "rol": rol,
            "puesto": puesto_general,
            "exclusividad": exclusividad,
            "annual_salary": annual_sal,
            "salary_currency": "MXN",
            "ia_status": ia_status,
            "ia_terms": ia_terms,
            "modalidad": modalidad_raw,
            "location": "mexico"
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
    transform_remote_ok()
