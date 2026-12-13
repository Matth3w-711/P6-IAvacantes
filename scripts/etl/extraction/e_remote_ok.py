import os
import sys
import json
import time
import requests
import re
import unicodedata
from datetime import datetime

# ==============================================================================
# RESOLUCIÓN DINÁMICA DE RUTAS E IMPORTACIÓN DE KEYWORDS.PY
# ==============================================================================
CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))

# Determinar BASE_DIR y ETL_DIR dinámicamente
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

# Importar la función oficial de extracción de keywords.py
from keywords import obtener_terminos_extraccion  # type: ignore

RAW_PATH = os.path.join(BASE_DIR, "datos", "crudos", "raw_remote_ok.json")

# ==============================================================================
# FUNCIONES AUXILIARES DE LIMPIEZA Y GENERACIÓN DE TAGS
# ==============================================================================
def limpiar_texto_unicode(texto):
    """
    Sanea caracteres Unicode invisibles (Line/Paragraph Separator, espacios de no separación)
    y normaliza comillas y guiones usando secuencias de escape explícitas.
    """
    if not texto:
        return ""
    if not isinstance(texto, str):
        texto = str(texto)
    texto = unicodedata.normalize("NFKC", texto)
    texto = re.sub(r"[\u2028\u2029\u00a0\u200b\u200c\u200d\ufeff]", " ", texto)
    texto = texto.replace("“", '"').replace("”", '"').replace("’", "'").replace("‘", "'")
    texto = texto.replace("–", "-").replace("—", "-")
    return re.sub(r"\s+", " ", texto).strip()


def extraer_tags_desde_keywords():
    """
    Genera la lista de etiquetas de búsqueda para Remote OK a partir del
    catálogo unificado de términos de keywords.py (obtener_terminos_extraccion).
    Normaliza los términos a formato slug (kebab-case).
    """
    tags = set()
    # Tag vacío para consultar el feed general primero
    tags.add("")

    terminos = obtener_terminos_extraccion("ALL")

    for kw in terminos:
        limpio = str(kw).strip().lower()
        slug = re.sub(r"[\s/_]+", "-", limpio)
        slug = re.sub(r"[^a-z0-9\-]", "", slug)
        slug = slug.strip("-")
        if slug and len(slug) >= 2 and not slug.isdigit():
            tags.add(slug)

    return sorted(list(tags))


# ==============================================================================
# PROCESO PRINCIPAL DE EXTRACCIÓN
# ==============================================================================
def extract_remote_ok(sleep_sec=1.0):
    """
    Extrae masivamente las vacantes remotas de Remote OK API
    utilizando dinámicamente el catálogo completo de tags derivado de keywords.py.
    Mantiene el acumulado en disco y evita duplicados por 'id_vacante'.
    """
    os.makedirs(os.path.dirname(RAW_PATH), exist_ok=True)

    existing_data = []
    existing_ids = set()

    if os.path.exists(RAW_PATH):
        try:
            with open(RAW_PATH, "r", encoding="utf-8") as f:
                existing_data = json.load(f)
                for item in existing_data:
                    jid = str(item.get("id_vacante") or item.get("id") or "")
                    if jid:
                        existing_ids.add(jid)
        except Exception as e:
            print(f"Advertencia al leer {RAW_PATH}: {e}")
            existing_data = []

    domain_part = "remoteok"
    base_url = f"https://{domain_part}.com/api"

    tags = extraer_tags_desde_keywords()

    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
        "Accept": "application/json"
    }

    new_records = []
    today_str = datetime.now().strftime("%Y-%m-%d")

    print("=" * 65)
    print("      INICIANDO EXTRACCIÓN DE REMOTE OK API (e_remote_ok.py)")
    print("=" * 65)
    print(f"- Registros previos en disco: {len(existing_data)}")
    print(f"- Total de tags dinámicos generados desde keywords.py: {len(tags)}")

    for idx, tag in enumerate(tags, 1):
        url = f"{base_url}?tag={tag}" if tag else base_url
        tag_label = tag if tag else "[FEED GENERAL]"
        try:
            res = requests.get(url, headers=headers, timeout=15)
            if res.status_code == 429:
                print(f"Límite HTTP 429 alcanzado en Remote OK tras {idx} consultas. Pausando extracción...")
                break
            elif res.status_code != 200:
                print(f"[{idx}/{len(tags)}] HTTP {res.status_code} en tag '{tag_label}'. Omitiendo...")
                continue

            data = res.json()
            if not isinstance(data, list):
                continue

            added_count = 0
            for item in data:
                if not isinstance(item, dict) or "id" not in item:
                    continue

                job_id = str(item.get("id"))
                if not job_id or job_id in existing_ids:
                    continue

                # Omitir logos binarios/imágenes pesadas
                item.pop("company_logo", None)
                item.pop("logo", None)

                # Limpieza de textos Unicode
                pos_clean = limpiar_texto_unicode(item.get("position") or item.get("title", ""))
                desc_clean = limpiar_texto_unicode(item.get("description", ""))
                loc_clean = limpiar_texto_unicode(item.get("location", ""))

                item["id_vacante"] = job_id
                item["position"] = pos_clean
                item["description"] = desc_clean

                job_url = item.get("url", "")
                if not job_url and job_id:
                    job_url = f"https://{domain_part}.com/remote-jobs/{job_id}"
                item["url_vacante"] = job_url

                item["source"] = "remote_ok"
                item["location"] = loc_clean or "Remote"
                item["modalidad"] = "remoto"
                item["extraction_date"] = today_str

                existing_ids.add(job_id)
                new_records.append(item)
                added_count += 1

            if added_count > 0 or idx % 10 == 0 or idx == len(tags):
                print(f"[{idx}/{len(tags)}] Tag '{tag_label}': {len(data)} recibidas (+{added_count} nuevas vacantes agregadas).")

            time.sleep(sleep_sec)

        except Exception as e:
            print(f"Error en consulta [{tag_label}]: {e}")
            continue

    all_data = existing_data + new_records

    with open(RAW_PATH, "w", encoding="utf-8") as f:
        json.dump(all_data, f, ensure_ascii=False, indent=2)

    print("\n--------------------------------------------------")
    print("Extracción de Remote OK API finalizada.")
    print(f"- Vacantes nuevas agregadas en esta ejecución: {len(new_records)}")
    print(f"- Total acumulado en {RAW_PATH}: {len(all_data)}")
    print("--------------------------------------------------")


if __name__ == "__main__":
    extract_remote_ok()
