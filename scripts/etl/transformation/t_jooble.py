import os
import sys
import json
import csv
import re

# ==============================================================================
# SCRIPT DE TRANSFORMACIÓN AUTOMATIZADA - JOOBLE (t_jooble.py)
# Ubicación en tu IDE: scripts/etl/transformation/t_jooble.py
# ==============================================================================

# 1. RESOLUCIÓN DINÁMICA DE RUTAS Y CONFIGURACIÓN DEL PROYECTO
CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))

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

ETL_DIR = os.path.join(BASE_DIR, "scripts", "etl")
if ETL_DIR not in sys.path:
    sys.path.insert(0, ETL_DIR)

from keywords import es_puesto_ti, detectar_rol_y_puesto, evaluar_exclusividad_ia, limpiar_texto_unicode

RAW_PATH = os.path.join(BASE_DIR, "datos", "crudos", "raw_jooble.json")
PROC_PATH = os.path.join(BASE_DIR, "datos", "procesados", "processed_jooble.csv")


def extraer_salario_jooble(salary_raw, snippet_raw=""):
    """
    Parsea y homologa el salario a base anual en MXN.
    Soporta divisas (USD, EUR, MXN), periodicidad (hora, día, mes, año)
    y rangos o montos fijos tanto de salary_raw como de regex en snippet_raw.
    """
    USD_TO_MXN = 20.0
    EUR_TO_MXN = 21.5

    sal_clean = str(salary_raw or "").strip()
    snip_clean = str(snippet_raw or "").strip()

    texto = (sal_clean + " " + snip_clean).strip()
    if not texto:
        return None

    # Normalizar espacios en números (ej. "20 000" -> "20000")
    sal_clean = re.sub(r'(\d)\s+(\d{3})', r'\1\2', sal_clean)
    snip_clean = re.sub(r'(\d)\s+(\d{3})', r'\1\2', snip_clean)
    texto = (sal_clean + " " + snip_clean).strip()

    multiplicador_divisa = 1.0
    texto_lc = texto.lower()
    if "usd" in texto_lc or "dolares" in texto_lc or "dólares" in texto_lc:
        multiplicador_divisa = USD_TO_MXN
    elif "eur" in texto_lc or "euros" in texto_lc or "€" in texto_lc:
        multiplicador_divisa = EUR_TO_MXN

    target_text = sal_clean if sal_clean else snip_clean
    target_lc = target_text.lower()

    val_mes = None
    val_anual = None
    val_hora = None

    # Patron 1: Rango
    patron_rango = r"[\$€]?\s*([\d\.,]+)\s*(?:a|-|–|—|to)\s*[\$€]?\s*([\d\.,]+)"
    match_rango = re.search(patron_rango, target_text, re.IGNORECASE)

    if match_rango:
        try:
            s1 = match_rango.group(1).replace(",", "")
            s2 = match_rango.group(2).replace(",", "")
            if "." in s1 and len(s1.split(".")[-1]) == 3 and s1.count(".") == 1:
                s1 = s1.replace(".", "")
            if "." in s2 and len(s2.split(".")[-1]) == 3 and s2.count(".") == 1:
                s2 = s2.replace(".", "")
            v1 = float(s1)
            v2 = float(s2)
            prom = (v1 + v2) / 2.0

            if any(p in target_lc for p in ["hora", "hour", "hr", "/h"]):
                val_hora = prom
            elif any(p in target_lc for p in ["año", "anual", "year", "yr", "/y"]):
                val_anual = prom
            else:
                val_mes = prom
        except ValueError:
            pass

    if val_mes is None and val_anual is None and val_hora is None:
        # Patron 2: Valor único
        patron_unico = r"(?:sueldo|salario|pago|remuneración|monto)?\s*[\$€]?\s*([\d\.,]{4,10})"
        match_unico = re.search(patron_unico, target_text, re.IGNORECASE)
        if match_unico:
            try:
                s = match_unico.group(1).replace(",", "")
                if "." in s and len(s.split(".")[-1]) == 3 and s.count(".") == 1:
                    s = s.replace(".", "")
                v = float(s)
                if any(p in target_lc for p in ["hora", "hour", "hr", "/h"]):
                    val_hora = v
                elif any(p in target_lc for p in ["año", "anual", "year", "yr", "/y"]):
                    val_anual = v
                else:
                    if v < 1000:
                        val_hora = v
                    elif v > 150000 and multiplicador_divisa == 1.0:
                        val_anual = v
                    else:
                        val_mes = v
            except ValueError:
                pass

    if val_anual is not None:
        sal_anual_mxn = val_anual * multiplicador_divisa
    elif val_mes is not None:
        sal_anual_mxn = (val_mes * 12.0) * multiplicador_divisa
    elif val_hora is not None:
        sal_anual_mxn = (val_hora * 2080.0) * multiplicador_divisa
    else:
        return None

    if 30000 <= sal_anual_mxn <= 10000000:
        return round(sal_anual_mxn, 2)
    return None


def transform_jooble():
    print("=" * 65)
    print("      INICIANDO TRANSFORMACIÓN DE JOOBLE (t_jooble.py)")
    print("=" * 65)

    if not os.path.exists(RAW_PATH):
        print(f"[ERROR] No se encontró el archivo de origen en: {RAW_PATH}")
        return

    os.makedirs(os.path.dirname(PROC_PATH), exist_ok=True)

    with open(RAW_PATH, "r", encoding="utf-8") as f:
        raw_data = json.load(f)

    print(f"-> Total registros cargados desde raw_jooble.json: {len(raw_data)}")

    rows = []
    descartadas_ubicacion = 0
    descartadas_salario = 0
    descartadas_puesto = 0
    sin_coincidencias_count = 0
    idx_valid = 1
    ids_vistos = set()

    for item in raw_data:
        job_id = str(item.get("id_vacante") or item.get("id") or "")
        if job_id and job_id in ids_vistos:
            continue
        if job_id:
            ids_vistos.add(job_id)

        title_raw = str(item.get("title", ""))
        snippet_raw = str(item.get("snippet", ""))
        location_raw = str(item.get("location", ""))
        salary_raw = item.get("salary_raw", "")
        job_url = str(item.get("url_vacante") or item.get("link") or "")
        ext_date = str(item.get("extraction_date", ""))
        modalidad_raw = str(item.get("modalidad", "presencial"))

        title_clean = limpiar_texto_unicode(title_raw)
        snippet_clean = limpiar_texto_unicode(snippet_raw)

        # -------------------------------------------------------------
        # FILTRO 1: UBICACIÓN (México o Remoto elegible)
        # -------------------------------------------------------------
        texto_ub = (title_clean + " " + snippet_clean + " " + location_raw).lower()
        if not ("mexico" in texto_ub or "méxico" in texto_ub or "remoto" in texto_ub or "remote" in texto_ub or "anywhere" in texto_ub or "latam" in texto_ub):
            descartadas_ubicacion += 1
            continue

        # -------------------------------------------------------------
        # FILTRO 2: SALARIO (Evaluación primaria por ser el campo crítico)
        # -------------------------------------------------------------
        annual_sal = extraer_salario_jooble(salary_raw, snippet_clean)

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
        rol, puesto_general = detectar_rol_y_puesto(title_clean, snippet_clean)

        if puesto_general == "sin coincidencias":
            sin_coincidencias_count += 1

        # -------------------------------------------------------------
        # EVALUACIÓN DE IA Y EXCLUSIVIDAD
        # -------------------------------------------------------------
        ia_status, exclusividad, ia_terms = evaluar_exclusividad_ia(title_clean, snippet_clean, puesto_general)

        rows.append({
            "id_general": f"jooble{idx_valid}",
            "url_vacante": job_url,
            "source": "jooble",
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

    print(f"\nTransformación finalizada exitosamente.")
    print(f"- Descartadas por Ubicación no válida: {descartadas_ubicacion}")
    print(f"- Descartadas por falta de Salario: {descartadas_salario}")
    print(f"- Descartadas por Puesto No TI (Blacklist/No Whitelist): {descartadas_puesto}")
    print(f"- Registros procesados VÁLIDOS conservados: {len(rows)}")
    print(f"- Vacantes aprobadas con Puesto 'sin coincidencias': {sin_coincidencias_count}")
    print(f"-> Archivo generado: {PROC_PATH}")
    print("=" * 65)


if __name__ == "__main__":
    transform_jooble()
