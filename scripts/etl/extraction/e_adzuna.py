import os
import sys
import json
import time
import requests
from datetime import datetime
from dotenv import load_dotenv

load_dotenv()

APP_ID = os.getenv("ADZUNA_APP_ID")
APP_KEY = os.getenv("ADZUNA_APP_KEY")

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

# Ruta exacta del archivo raw en la carpeta oficial del proyecto
RAW_PATH = os.path.join(BASE_DIR, "datos", "crudos", "raw_adzuna.json")


def extract_adzuna(max_pages=50, sleep_sec=0.5):
    """
    Extrae masivamente las vacantes disponibles de la categoría 'it-jobs'
    en Adzuna México navegando página por página.
    Conserva los datos acumulados en datos/crudos/raw_adzuna.json y evita duplicados por 'id_vacante'.
    """
    if not APP_ID or not APP_KEY:
        print("[ERROR] No se encontraron las credenciales ADZUNA_APP_ID / ADZUNA_APP_KEY en el archivo .env")
        return

    # Asegurar que el directorio datos/crudos/ exista en la raíz del proyecto
    os.makedirs(os.path.dirname(RAW_PATH), exist_ok=True)

    existing_data = []
    existing_ids = set()

    # Lectura del acumulado previo en datos/crudos/raw_adzuna.json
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

    new_records = []
    today_str = datetime.now().strftime("%Y-%m-%d")
    page = 1

    print("=" * 65)
    print("      INICIANDO EXTRACCIÓN DE ADZUNA API (e_adzuna.py)")
    print("=" * 65)
    print(f"- Ruta de destino oficial: {RAW_PATH}")
    print(f"- Registros previos en disco: {len(existing_data)}")

    while page <= max_pages:
        url = f"https://api.adzuna.com/v1/api/jobs/mx/search/{page}"
        params = {
            "app_id": APP_ID,
            "app_key": APP_KEY,
            "results_per_page": 50,
            "category": "it-jobs"
        }

        try:
            response = requests.get(url, params=params, timeout=15)
            if response.status_code == 429:
                print("Límite de peticiones alcanzado (HTTP 429). Deteniendo extracción por cortesía.")
                break
            if response.status_code != 200:
                print(f"HTTP {response.status_code} en página {page}. Deteniendo extracción.")
                break

            data = response.json()
            results = data.get("results", [])

            if not results:
                print(f"Fin del catálogo alcanzado (página {page} devolvió 0 vacantes).")
                break

            page_new_count = 0
            for job in results:
                job_id = str(job.get("id", ""))
                if not job_id or job_id in existing_ids:
                    continue

                # Omitir campos no requeridos explícitamente
                job.pop("company", None)
                job.pop("created", None)

                # Inyectar campos estandarizados para la capa ETL
                job["id_vacante"] = job_id
                job["url_vacante"] = job.get("redirect_url", "")
                job["source"] = "adzuna"
                job["location"] = "Mexico"

                txt = (str(job.get("title", "")) + " " + str(job.get("description", ""))).lower()
                if any(w in txt for w in ["remot", "teletrabajo", "home office"]):
                    job["modalidad"] = "remoto"
                else:
                    job["modalidad"] = "presencial"

                job["extraction_date"] = today_str

                existing_ids.add(job_id)
                new_records.append(job)
                page_new_count += 1

            print(f"  Página {page}: {len(results)} vacantes recibidas (+{page_new_count} nuevas agregadas).")

            page += 1
            time.sleep(sleep_sec)

        except Exception as e:
            print(f"[ERROR] En consulta de página {page}: {e}")
            break

    # Consolidar datos acumulados sin sobrescribir ni borrar los anteriores
    all_data = existing_data + new_records

    with open(RAW_PATH, "w", encoding="utf-8") as f:
        json.dump(all_data, f, ensure_ascii=False, indent=2)

    print("--------------------------------------------------")
    print("Extracción de Adzuna API finalizada exitosamente.")
    print(f"- Nuevas vacantes agregadas hoy: {len(new_records)}")
    print(f"- Total acumulado en {RAW_PATH}: {len(all_data)}")
    print("--------------------------------------------------")


if __name__ == "__main__":
    extract_adzuna()
