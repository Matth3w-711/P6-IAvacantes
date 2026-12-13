import os
import sys
import json
import csv
import re

# ==============================================================================
# SCRIPT DE TRANSFORMACIÓN AUTOMATIZADA - ADZUNA (t_adzuna.py)
# Ubicación en tu IDE: scripts/etl/transformation/t_adzuna.py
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
RAW_PATH = os.path.join(BASE_DIR, "datos", "crudos", "raw_adzuna.json")
PROC_PATH = os.path.join(BASE_DIR, "datos", "procesados", "processed_adzuna.csv")


def extraer_salario_adzuna(sal_min, sal_max, desc_clean=""):
    """
    Parsea y homologa el salario a base anual en MXN.
    Primero evalúa los campos estructurados de la API (salary_min, salary_max).
    Si faltan o son nulos, aplica expresiones regulares sobre la descripción.
    """
    try:
        if sal_min is not None and sal_max is not None:
            v1, v2 = float(sal_min), float(sal_max)
            if v1 > 0 and v2 > 0:
                return round((v1 + v2) / 2.0, 2)
        if sal_min is not None:
            v1 = float(sal_min)
            if v1 > 0:
                return round(v1, 2)
        if sal_max is not None:
            v2 = float(sal_max)
            if v2 > 0:
                return round(v2, 2)
    except (ValueError, TypeError):
        pass

    # Plan B: Extracción por Regex en la descripción limpia
    texto_str = str(desc_clean or "").strip()
    if not texto_str:
        return None

    # Normalizar números con espacios internos (ej. '25 000' -> '25000')
    texto_str = re.sub(r"(\d)\s+(\d{3})", r"\1\2", texto_str)
    texto_lc = texto_str.lower()

    # Patrón Rango: ej. "$20,000 a $30,000" o "20000 - 30000"
    patron_rango = r"(?:[\$€]|MXN|USD)?\s*([\d,]+(?:\.\d+)?)\s*(?:a|-|–|—|to)\s*(?:[\$€]|MXN|USD)?\s*([\d,]+(?:\.\d+)?)"
    match_rango = re.search(patron_rango, texto_str, re.IGNORECASE)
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
            if 5000 <= prom <= 300000:
                if any(p in texto_lc for p in ["año", "anual", "year", "yr", "/y"]):
                    return round(prom, 2)
                else:
                    return round(prom * 12.0, 2)
        except ValueError:
            pass

    # Patrón Único: ej. "Sueldo de $25,000" o "Salario: $30000"
    patron_unico = r"(?:sueldo|salario|pago|remuneración|monto)\s*(?:de)?\s*(?:[\$€]|MXN|USD)?\s*([\d,]+(?:\.\d+)?)"
    match_unico = re.search(patron_unico, texto_str, re.IGNORECASE)
    if match_unico:
        try:
            s = match_unico.group(1).replace(",", "")
            if "." in s and len(s.split(".")[-1]) == 3 and s.count(".") == 1:
                s = s.replace(".", "")
            v = float(s)
            if 5000 <= v <= 300000:
                if any(p in texto_lc for p in ["año", "anual", "year", "yr", "/y"]):
                    return round(v, 2)
                else:
                    return round(v * 12.0, 2)
        except ValueError:
            pass

    return None


def transform_adzuna():
    """
    Transforma el archivo crudo raw_adzuna.json en el dataset procesado processed_adzuna.csv.
    Aplica la prioridad de descarte: Ubicación -> Salario -> Puesto no TI.
    CONSERVA las vacantes con puesto 'sin coincidencias' para permitir ampliar keywords.py.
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
    vacantes_sin_coincidencia = 0
    idx_valid = 1

    print("=" * 65)
    print("      INICIANDO TRANSFORMACIÓN DE ADZUNA (t_adzuna.py)")
    print("=" * 65)
    print(f"-> Total registros cargados desde raw_adzuna.json: {len(raw_data)}")

    for item in raw_data:
        title_raw = str(item.get("title", ""))
        desc_raw = str(item.get("description", ""))
        location_raw = str(item.get("location", ""))
        job_url = str(item.get("url_vacante") or item.get("redirect_url") or "")
        ext_date = str(item.get("extraction_date", ""))
        modalidad_raw = str(item.get("modalidad", "presencial"))

        title_clean = limpiar_texto_unicode(title_raw)
        desc_clean = limpiar_texto_unicode(desc_raw)

        # -------------------------------------------------------------
        # FILTRO 1: UBICACIÓN (México o Remoto elegible)
        # -------------------------------------------------------------
        texto_ub = (title_clean + " " + desc_clean + " " + location_raw).lower()
        if not ("mexico" in texto_ub or "méxico" in texto_ub or "remoto" in texto_ub or "remote" in texto_ub or "anywhere" in texto_ub or "latam" in texto_ub):
            descartadas_ubicacion += 1
            continue

        # -------------------------------------------------------------
        # FILTRO 2: SALARIO (Evaluación primaria por ser el campo crítico)
        # -------------------------------------------------------------
        sal_min = item.get("salary_min")
        sal_max = item.get("salary_max")
        annual_sal = extraer_salario_adzuna(sal_min, sal_max, desc_clean)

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

        # NO SE ELIMINAN: Si es 'sin coincidencias', se contabiliza y conserva
        if puesto_general == "sin coincidencias":
            vacantes_sin_coincidencia += 1

        # -------------------------------------------------------------
        # EVALUACIÓN DE IA Y EXCLUSIVIDAD
        # -------------------------------------------------------------
        ia_status, exclusividad, ia_terms = evaluar_exclusividad_ia(title_clean, desc_clean, puesto_general)

        rows.append({
            "id_general": f"adzuna{idx_valid}",
            "url_vacante": job_url,
            "source": "adzuna",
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
    print(f"- Descartadas por Puesto No TI (Blacklist): {descartadas_puesto}")
    print(f"- Registros procesados VÁLIDOS conservados: {len(rows)}")
    print(f"- Vacantes aprobadas con Puesto 'sin coincidencias' (conservadas): {vacantes_sin_coincidencia}")
    print(f"-> Archivo generado: {PROC_PATH}")
    print("=" * 65)


if __name__ == "__main__":
    transform_adzuna()
