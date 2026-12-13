import os
import sys
import json
import csv
import re

# ==============================================================================
# SCRIPT DE TRANSFORMACIÓN AUTOMATIZADA - ARBEITNOW (t_arbeitnow.py)
# Ubicación en tu IDE: scripts/etl/transformation/t_arbeitnow.py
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
RAW_PATH = os.path.join(BASE_DIR, "datos", "crudos", "raw_arbeitnow.json")
PROC_PATH = os.path.join(BASE_DIR, "datos", "procesados", "processed_arbeitnow.csv")


def extraer_salario_arbeitnow(desc_clean="", title_clean=""):
    """
    Parsea y homologa el salario a base anual en MXN para Arbeitnow.
    Soporta divisas (USD, EUR, MXN), periodicidad (hora, mes, año)
    y rangos o montos fijos mediante expresiones regulares sobre la descripción y el título.
    """
    USD_TO_MXN = 20.0
    EUR_TO_MXN = 21.5

    texto = (str(title_clean or "") + " " + str(desc_clean or "")).strip()
    if not texto:
        return None

    # Normalizar números con espacios internos (ej. '25 000' -> '25000')
    texto_norm = re.sub(r"(\d)\s+(\d{3})", r"\g<1>\g<2>", texto)
    texto_lc = texto_norm.lower()

    # Detectar divisa
    multiplicador_divisa = 1.0
    if "eur" in texto_lc or "euro" in texto_lc or "€" in texto_lc:
        multiplicador_divisa = EUR_TO_MXN
    elif "usd" in texto_lc or "dolar" in texto_lc or "dólar" in texto_lc or "dollar" in texto_lc:
        multiplicador_divisa = USD_TO_MXN
    elif "$" in texto_lc and not ("mxn" in texto_lc or "peso" in texto_lc):
        multiplicador_divisa = USD_TO_MXN

    # Patrón 1: Rango (ej. €50,000 - €70,000 o $3,000 to $5,000 per month)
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

                ann_mxn = ann * multiplicador_divisa
                if 50000 <= ann_mxn <= 10000000:
                    return round(ann_mxn, 2)
        except ValueError:
            pass

    # Patrón 2: Único (ej. Salary: €60,000 o Pay: $4000 per month)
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

                ann_mxn = ann * multiplicador_divisa
                if 50000 <= ann_mxn <= 10000000:
                    return round(ann_mxn, 2)
        except ValueError:
            pass

    return None


def transform_arbeitnow():
    """
    Transforma el archivo crudo raw_arbeitnow.json en el dataset procesado processed_arbeitnow.csv.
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
    print("      INICIANDO TRANSFORMACIÓN DE ARBEITNOW (t_arbeitnow.py)")
    print("=" * 65)
    print(f"-> Total registros cargados desde raw_arbeitnow.json: {len(raw_data)}")

    for item in raw_data:
        title_raw = str(item.get("title", ""))
        desc_raw = str(item.get("description", ""))
        location_raw = str(item.get("location", ""))
        job_url = str(item.get("url_vacante") or item.get("url") or "")
        ext_date = str(item.get("extraction_date", ""))
        modalidad_raw = str(item.get("modalidad", "presencial"))
        is_remote_flag = item.get("remote", False)

        title_clean = limpiar_texto_unicode(title_raw)
        desc_clean = limpiar_texto_unicode(desc_raw)

        # -------------------------------------------------------------
        # FILTRO 1: UBICACIÓN (México o Remoto elegible)
        # -------------------------------------------------------------
        texto_ub = (title_clean + " " + desc_clean + " " + location_raw).lower()
        if not (is_remote_flag or "mexico" in texto_ub or "méxico" in texto_ub or "remoto" in texto_ub or "remote" in texto_ub or "anywhere" in texto_ub or "latam" in texto_ub):
            descartadas_ubicacion += 1
            continue

        # -------------------------------------------------------------
        # FILTRO 2: SALARIO (Evaluación por Expresiones Regulares)
        # -------------------------------------------------------------
        annual_sal = extraer_salario_arbeitnow(desc_clean, title_clean)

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
            "id_general": f"arbeitnow{idx_valid}",
            "url_vacante": job_url,
            "source": "arbeitnow",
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
    transform_arbeitnow()
