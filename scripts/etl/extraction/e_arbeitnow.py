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
RAW_PATH = os.path.join(BASE_DIR, "datos", "crudos", "raw_arbeitnow.json")


# ==============================================================================
# FUNCIONES AUXILIARES DE LIMPIEZA Y SANITIZACIÓN
# ==============================================================================
def sanitizar_cadena_profunda(val):
    """
    Sanea caracteres Unicode invisibles (usando escapes explícitos para no romper editores)
    y normaliza saltos de línea y comillas.
    """
    if not val:
        return ""
    if not isinstance(val, str):
        val = str(val)
    val = unicodedata.normalize("NFKC", val)
    val = re.sub(r"[\u2028\u2029\u00a0\u200b\u200c\u200d\ufeff]", " ", val)
    val = val.replace("\r\n", "\n").replace("\r", "\n")
    val = val.replace("“", '"').replace("”", '"').replace("’", "'").replace("‘", "'")
    val = val.replace("–", "-").replace("—", "-")
    return val.strip()


def sanitizar_objeto_recursivo(obj):
    if isinstance(obj, dict):
        return {k: sanitizar_objeto_recursivo(v) for k, v in obj.items()}
    elif isinstance(obj, list):
        return [sanitizar_objeto_recursivo(item) for item in obj]
    elif isinstance(obj, str):
        return sanitizar_cadena_profunda(obj)
    return obj


# ==============================================================================
# PROCESO PRINCIPAL DE EXTRACCIÓN
# ==============================================================================
def extract_arbeitnow(sleep_sec=1.0, max_pages=None):
    """
    Extrae masivamente todas las vacantes de la API pública de Arbeitnow.
    Conserva los datos acumulados en datos/crudos/raw_arbeitnow.json y evita duplicados por 'id_vacante'.
    Si max_pages es None, recorre de forma ilimitada hasta llegar al final natural del catálogo.
    """
    os.makedirs(os.path.dirname(RAW_PATH), exist_ok=True)

    existing_data = []
    existing_ids = set()

    # Lectura del acumulado previo en datos/crudos/raw_arbeitnow.json
    if os.path.exists(RAW_PATH):
        try:
            with open(RAW_PATH, "r", encoding="utf-8") as f:
                existing_data = json.load(f)
                for item in existing_data:
                    jid = str(item.get("id_vacante") or item.get("slug") or item.get("id") or "")
                    if jid:
                        existing_ids.add(jid)
        except Exception as e:
            print(f"[ADVERTENCIA] Error al leer {RAW_PATH}: {e}")
            existing_data = []

    domain_host = "www.arbeitnow.com"
    endpoint = f"https://{domain_host}/api/job-board-api"
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
        "Accept": "application/json"
    }

    new_records = []
    today_str = datetime.now().strftime("%Y-%m-%d")
    page = 1
    total_requests = 0

    print("=" * 65)
    print("      INICIANDO EXTRACCIÓN DE ARBEITNOW API (e_arbeitnow.py)")
    print("=" * 65)
    print(f"- Ruta de destino oficial: {RAW_PATH}")
    print(f"- Registros previos en disco: {len(existing_data)}")
    print(f"- Límite de paginación: {'Ilimitado (Catálogo completo)' if max_pages is None else f'{max_pages} páginas'}")

    while True:
        if max_pages is not None and page > max_pages:
            print(f"Límite manual alcanzado ({max_pages} páginas). Deteniendo paginación.")
            break

        url = f"{endpoint}?page={page}"
        try:
            total_requests += 1
            res = requests.get(url, headers=headers, timeout=15)
            
            if res.status_code == 429:
                print("Límite de peticiones alcanzado (HTTP 429). Esperando 10 segundos...")
                time.sleep(10)
                continue
            elif res.status_code != 200:
                print(f"HTTP {res.status_code} en página {page}. Deteniendo paginación.")
                break

            data = res.json()
            jobs = data.get("data", [])

            if not jobs:
                print(f"\n[FIN DEL CATÁLOGO] La página {page} devolvió 0 vacantes.")
                break

            added_in_page = 0
            for item in jobs:
                job_id = str(item.get("slug") or item.get("id") or item.get("url") or "")
                if not job_id or job_id in existing_ids:
                    continue

                title = item.get("title", "")
                description = item.get("description", "")
                location = item.get("location", "")
                company = item.get("company_name", "")
                job_url = item.get("url", "")
                is_remote = item.get("remote", False)

                texto_todo = (str(title) + " " + str(description) + " " + str(location)).lower()
                modalidad = "remoto" if is_remote or any(w in texto_todo for w in ["remote", "remoto", "home office", "teletrabajo"]) else "presencial"

                registro = {
                    "id_vacante": job_id,
                    "title": title,
                    "description": description,
                    "company": company,
                    "location": location or "Remote / Global",
                    "remote": is_remote,
                    "modalidad": modalidad,
                    "source": "arbeitnow",
                    "url_vacante": job_url,
                    "tags": item.get("tags", []),
                    "job_types": item.get("job_types", []),
                    "created_at": item.get("created_at"),
                    "extraction_date": today_str
                }

                clean_registro = sanitizar_objeto_recursivo(registro)
                existing_ids.add(job_id)
                new_records.append(clean_registro)
                added_in_page += 1

            print(f"  Página {page}: {len(jobs)} vacantes recibidas (+{added_in_page} nuevas agregadas).")

            meta = data.get("meta", {})
            last_page = meta.get("last_page")
            next_link = data.get("links", {}).get("next")

            if not next_link or (last_page is not None and page >= last_page):
                print("\n[FIN DEL CATÁLOGO] Última página de Arbeitnow alcanzada.")
                break

            page += 1
            time.sleep(sleep_sec)

        except Exception as e:
            print(f"[ERROR] En consulta de página {page}: {e}")
            break

    # Consolidar datos acumulados sin sobrescribir ni borrar los anteriores
    all_data = existing_data + new_records

    with open(RAW_PATH, "w", encoding="utf-8") as f:
        json.dump(all_data, f, ensure_ascii=False, indent=2)

    print("\n--------------------------------------------------")
    print("Extracción de ArbeitNow API finalizada exitosamente.")
    print(f"- Vacantes nuevas agregadas hoy: {len(new_records)}")
    print(f"- Total acumulado en {RAW_PATH}: {len(all_data)}")
    print("--------------------------------------------------")


if __name__ == "__main__":
    extract_arbeitnow()
