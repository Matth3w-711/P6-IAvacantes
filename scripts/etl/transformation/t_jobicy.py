import os
import sys
import json
import csv
import re

# ==============================================================================
# SCRIPT DE TRANSFORMACIÓN AUTOMATIZADA - JOBICY (t_jobicy.py)
# Ubicación en tu IDE: scripts/etl/transformation/t_jobicy.py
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
RAW_PATH = os.path.join(BASE_DIR, "datos", "crudos", "raw_jobicy.json")
PROC_PATH = os.path.join(BASE_DIR, "datos", "procesados", "processed_jobicy.csv")

USD_TO_MXN = 20.0
EUR_TO_MXN = 21.5


def extraer_salario_jobicy(item):
    """
    Parsea y homologa el salario a base anual en MXN para Jobicy.
    Soporta campos estructurados (annualSalaryMin, annualSalaryMax, etc.)
    y expresiones regulares sobre la descripción / título en USD, EUR y MXN.
    """
    currency = str(item.get("salaryCurrency") or item.get("currency") or "USD").upper()
    mult_divisa = USD_TO_MXN
    if "EUR" in currency or "EURO" in currency:
        mult_divisa = EUR_TO_MXN
    elif "MXN" in currency or "PESO" in currency:
        mult_divisa = 1.0

    sal_min = item.get("annualSalaryMin") or item.get("salaryMin") or item.get("min_salary")
    sal_max = item.get("annualSalaryMax") or item.get("salaryMax") or item.get("max_salary")

    try:
        if sal_min is not None and sal_max is not None:
            v1, v2 = float(sal_min), float(sal_max)
            if v1 > 0 and v2 > 0:
                prom = (v1 + v2) / 2.0
                if prom < 1000:  # Salario mensual o por hora
                    prom = prom * 12
                ann_mxn = round(prom * mult_divisa, 2)
                if 50000 <= ann_mxn <= 10000000:
                    return ann_mxn
        if sal_min is not None:
            v1 = float(sal_min)
            if v1 > 0:
                if v1 < 1000:
                    v1 = v1 * 12
                ann_mxn = round(v1 * mult_divisa, 2)
                if 50000 <= ann_mxn <= 10000000:
                    return ann_mxn
        if sal_max is not None:
            v2 = float(sal_max)
            if v2 > 0:
                if v2 < 1000:
                    v2 = v2 * 12
                ann_mxn = round(v2 * mult_divisa, 2)
                if 50000 <= ann_mxn <= 10000000:
                    return ann_mxn
    except (ValueError, TypeError):
        pass

    # Plan B: Expresiones Regulares sobre la descripción o título
    title_str = str(item.get("jobTitle") or item.get("title") or "")
    desc_str = str(item.get("jobDescription") or item.get("description") or "")
    texto = (title_str + " " + desc_str).strip()
    if not texto:
        return None

    texto_norm = re.sub(r"(\d)\s+(\d{3})", r"\g<1>\g<2>", texto)
    texto_lc = texto_norm.lower()

    mult_regex = USD_TO_MXN
    if "eur" in texto_lc or "€" in texto_lc:
        mult_regex = EUR_TO_MXN
    elif "mxn" in texto_lc or "peso" in texto_lc:
        mult_regex = 1.0

    # Patrón Rango
    patron_rango = r"(?:[\$€]|MXN|USD|EUR)?\s*([\d,]+(?:\.\d+)?)\s*(?:a|-|–|—|to)\s*(?:[\$€]|MXN|USD|EUR)?\s*([\d,]+(?:\.\d+)?)"
    match_rango = re.search(patron_rango, texto_norm, re.IGNORECASE)

    if match_rango:
        try:
            s1 = match_rango.group(1).replace(",", "")
            s2 = match_rango.group(2).replace(",", "")
            if "." in s1 and len(s1.split(".")[-1]) == 3 and s1.count(".") == 1:
                s1 = s1.replace(".", "")
            if "." in s2 and len(s2.split(".")[-1]) == 3 and s2.count(".") == 1:
                s2 = s2.replace(".", "")
            v1, v2 = float(s1), float(s2)
            prom = (v1 + v2) / 2.0

            if prom > 0:
                if any(p in texto_lc for p in ["hora", "hour", "hr", "/h"]):
                    ann = prom * 2080
                elif any(p in texto_lc for p in ["año", "anual", "year", "yr", "/y", "annually", "annual"]):
                    ann = prom
                elif any(p in texto_lc for p in ["mes", "mensual", "month", "monthly", "/m"]):
                    ann = prom * 12
                elif prom < 150:
                    ann = prom * 2080
                elif prom < 200000:
                    ann = prom * 12
                else:
                    ann = prom

                ann_mxn = ann * mult_regex
                if 50000 <= ann_mxn <= 10000000:
                    return round(ann_mxn, 2)
        except ValueError:
            pass

    # Patrón Único
    patron_unico = r"(?:sueldo|salario|pago|remuneración|monto|salary|compensation|pay|rate)\s*[:=|\-]?\s*(?:de|is|of)?\s*(?:[\$€]|MXN|USD|EUR)?\s*([\d,]+(?:\.\d+)?)"
    match_unico = re.search(patron_unico, texto_norm, re.IGNORECASE)

    if match_unico:
        try:
            s = match_unico.group(1).replace(",", "")
            if "." in s and len(s.split(".")[-1]) == 3 and s.count(".") == 1:
                s = s.replace(".", "")
            v = float(s)
            if v > 0:
                if any(p in texto_lc for p in ["hora", "hour", "hr", "/h"]):
                    ann = v * 2080
                elif any(p in texto_lc for p in ["año", "anual", "year", "yr", "/y", "annually", "annual"]):
                    ann = v
                elif any(p in texto_lc for p in ["mes", "mensual", "month", "monthly", "/m"]):
                    ann = v * 12
                elif v < 150:
                    ann = v * 2080
                elif v < 200000:
                    ann = v * 12
                else:
                    ann = v

                ann_mxn = ann * mult_regex
                if 50000 <= ann_mxn <= 10000000:
                    return round(ann_mxn, 2)
        except ValueError:
            pass

    return None


def transform_jobicy():
    """
    Transforma el archivo crudo raw_jobicy.json en el dataset procesado processed_jobicy.csv.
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
    print("      INICIANDO TRANSFORMACIÓN DE JOBICY (t_jobicy.py)")
    print("=" * 65)
    print(f"-> Total registros cargados desde raw_jobicy.json: {len(raw_data)}")

    for item in raw_data:
        title_raw = str(item.get("jobTitle") or item.get("title") or "")
        desc_raw = str(item.get("jobDescription") or item.get("description") or "")
        location_raw = str(item.get("jobGeo") or item.get("location") or "")
        job_url = str(item.get("url_vacante") or item.get("url") or item.get("jobUrl") or "")
        ext_date = str(item.get("extraction_date", ""))
        modalidad_raw = str(item.get("modalidad", "remoto"))

        title_clean = limpiar_texto_unicode(title_raw)
        desc_clean = limpiar_texto_unicode(desc_raw)

        # -------------------------------------------------------------
        # FILTRO 1: UBICACIÓN (México o Remoto elegible)
        # -------------------------------------------------------------
        texto_ub = (title_clean + " " + desc_clean + " " + location_raw).lower()

        # Descarte si restringe explícitamente a EE.UU., Europa o Canadá sin acceso a México
        restricciones_excluyentes = ["usa only", "us candidates only", "must be based in us", "eu candidates only"]
        if any(r in texto_ub for r in restricciones_excluyentes):
            descartadas_ubicacion += 1
            continue

        if not ("mexico" in texto_ub or "méxico" in texto_ub or "remoto" in texto_ub or "remote" in texto_ub or "anywhere" in texto_ub or "latam" in texto_ub or "worldwide" in texto_ub):
            descartadas_ubicacion += 1
            continue

        # -------------------------------------------------------------
        # FILTRO 2: SALARIO (Evaluación estructurada + Regex)
        # -------------------------------------------------------------
        annual_sal = extraer_salario_jobicy(item)

        if annual_sal is None:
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
            "id_general": f"jobicy{idx_valid}",
            "url_vacante": job_url,
            "source": "jobicy",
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
    transform_jobicy()
