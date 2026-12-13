import os
import sys
import json
import time
import requests
import re
import unicodedata
from datetime import datetime

# ==============================================================================
# RESOLUCIÓN DINÁMICA DE RUTAS Y CONFIGURACIÓN DEL PROYECTO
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

# Ruta exacta y fija del archivo raw en la carpeta oficial del proyecto
RAW_PATH = os.path.join(BASE_DIR, "datos", "crudos", "raw_get_on_board.json")


# ==============================================================================
# FUNCIONES AUXILIARES DE LIMPIEZA Y SANITIZACIÓN
# ==============================================================================
def limpiar_texto_unicode(texto):
    """
    Sanea caracteres Unicode invisibles (usando escapes explícitos para no romper editores)
    y normaliza saltos de línea y comillas.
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


# ==============================================================================
# PROCESO PRINCIPAL DE EXTRACCIÓN
# ==============================================================================
def extract_get_on_board(sleep_sec=1.0):
    """
    Extrae masivamente todas las vacantes de las 5 categorías tecnológicas oficiales de Get on Board.
    Conserva los datos acumulados en datos/crudos/raw_get_on_board.json y evita duplicados por 'id_vacante'.
    """
    os.makedirs(os.path.dirname(RAW_PATH), exist_ok=True)

    existing_data = []
    existing_ids = set()

    # Lectura del acumulado previo en datos/crudos/raw_get_on_board.json
    if os.path.exists(RAW_PATH):
        try:
            with open(RAW_PATH, "r", encoding="utf-8") as f:
                existing_data = json.load(f)
                for item in existing_data:
                    jid = str(item.get("id_vacante") or item.get("id") or "")
                    if jid:
                        existing_ids.add(jid)
        except Exception as e:
            print(f"[ADVERTENCIA] Error al leer {RAW_PATH}: {e}")
            existing_data = []

    # 5 Categorías tecnológicas oficiales de Get on Board
    categories = [
        "programming",
        "data-science-analytics",
        "cybersecurity",
        "sysadmin-devops-qa",
        "ai-machine-learning"
    ]

    host_gob = "www.getonbrd.com"
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
        "Accept": "application/json"
    }

    new_records = []
    today_str = datetime.now().strftime("%Y-%m-%d")

    print("=" * 65)
    print("      INICIANDO EXTRACCIÓN DE GET ON BOARD API (e_get_on_board.py)")
    print("=" * 65)
    print(f"- Ruta de destino oficial: {RAW_PATH}")
    print(f"- Registros previos en disco: {len(existing_data)}")
    print(f"- Categorías a consultar: {len(categories)}")

    total_requests = 0

    for cat in categories:
        page = 1
        print(f"\nConsultando categoría: {cat}")
        consecutive_duplicates_or_empty = 0

        while True:
            url = f"https://{host_gob}/api/v0/categories/{cat}/jobs?per_page=50&page={page}"

            try:
                total_requests += 1
                res = requests.get(url, headers=headers, timeout=15)

                if res.status_code == 429:
                    print("Límite de peticiones alcanzado (HTTP 429). Esperando 10 segundos...")
                    time.sleep(10)
                    continue
                elif res.status_code != 200:
                    print(f"HTTP {res.status_code} en categoría {cat} (pág {page}). Pasando a la siguiente categoría.")
                    break

                data = res.json()
                jobs = data.get("data", [])

                if not jobs or len(jobs) == 0:
                    print(f"  Fin del catálogo alcanzado para {cat} (página {page} devolvió 0 resultados).")
                    break

                added_in_page = 0
                for item in jobs:
                    job_id = str(item.get("id", ""))
                    if not job_id or job_id in existing_ids:
                        continue

                    attrs = item.get("attributes", {})
                    links = item.get("links", {})

                    title_clean = limpiar_texto_unicode(attrs.get("title", ""))
                    desc_clean = limpiar_texto_unicode(attrs.get("description", ""))

                    job_url = links.get("public_url", "")
                    if not job_url:
                        job_url = f"https://{host_gob}/jobs/{job_id}"

                    country = attrs.get("country", "")
                    remote_mod = attrs.get("remote_modality", "")
                    remote_bool = attrs.get("remote", False)
                    remote_zone = attrs.get("remote_zone", "")

                    loc_parts = []
                    if country:
                        loc_parts.append(country)
                    if remote_zone:
                        loc_parts.append(f"Zone: {remote_zone}")
                    location_str = ", ".join(loc_parts) if loc_parts else "No especificada"

                    min_salary = attrs.get("min_salary")
                    max_salary = attrs.get("max_salary")

                    record = {
                        "id_vacante": job_id,
                        "title": title_clean,
                        "description": desc_clean,
                        "location": location_str,
                        "remote": remote_bool,
                        "remote_modality": remote_mod,
                        "remote_zone": remote_zone,
                        "min_salary": min_salary,
                        "max_salary": max_salary,
                        "source": "getonbrd",
                        "company": limpiar_texto_unicode(attrs.get("company", {}).get("data", {}).get("attributes", {}).get("name", "")),
                        "url_vacante": job_url,
                        "tags": attrs.get("tags", []),
                        "extraction_date": today_str
                    }

                    new_records.append(record)
                    existing_ids.add(job_id)
                    added_in_page += 1

                print(f"  Pág {page}: {len(jobs)} vacantes recibidas (+{added_in_page} nuevas agregadas).")

                if added_in_page == 0:
                    consecutive_duplicates_or_empty += 1
                    if consecutive_duplicates_or_empty >= 2:
                        print(f"  Catálogo repetitivo detectado en {cat} (dos páginas consecutivas con 100% duplicados). Deteniendo categoría.")
                        break
                else:
                    consecutive_duplicates_or_empty = 0

                page += 1
                time.sleep(sleep_sec)

            except Exception as e:
                print(f"[ERROR] Al consultar {cat} pág {page}: {e}")
                break

    # Consolidar datos acumulados sin sobrescribir ni borrar los anteriores
    all_data = existing_data + new_records

    with open(RAW_PATH, "w", encoding="utf-8") as f:
        json.dump(all_data, f, ensure_ascii=False, indent=2)

    print("\n--------------------------------------------------")
    print("Extracción de Get on Board API finalizada exitosamente.")
    print(f"- Solicitudes realizadas a la API: {total_requests}")
    print(f"- Vacantes nuevas agregadas hoy: {len(new_records)}")
    print(f"- Total acumulado en {RAW_PATH}: {len(all_data)}")
    print("--------------------------------------------------")


if __name__ == "__main__":
    extract_get_on_board(sleep_sec=1.0)
