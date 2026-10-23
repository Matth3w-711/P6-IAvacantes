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

# Determinar el directorio raíz del proyecto (P6-IAvacantes)
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
BASE_DIR = os.path.dirname(os.path.dirname(SCRIPT_DIR))

# Determinar rutas relativas al proyecto de forma dinámica
RAW_PATH = os.path.join(BASE_DIR, "datos", "crudos", "raw_adzuna.json")
if not os.path.exists(os.path.dirname(RAW_PATH)):
    RAW_PATH = os.path.join("datos", "crudos", "raw_adzuna.json")

def extract_adzuna(max_pages=50, sleep_sec=0.5):
    """
    Extrae masivamente todas las vacantes disponibles de la categoría 'it-jobs'
    en Adzuna México navegando dinámicamente página por página.
    Conserva los datos acumulados y evita duplicados por 'id_vacante'.
    """
    if not APP_ID or not APP_KEY:
        print("Error: No se encontraron las credenciales ADZUNA_APP_ID / ADZUNA_APP_KEY en .env")
        return

    os.makedirs(os.path.dirname(RAW_PATH), exist_ok=True)

    existing_data = []
    existing_ids = set()

    if os.path.exists(RAW_PATH):
        try:
            with open(RAW_PATH, "r", encoding="utf-8") as f:
                existing_data = json.load(f)
                for item in existing_data:
                    if "id_vacante" in item:
                        existing_ids.add(str(item["id_vacante"]))
                    elif "id" in item:
                        existing_ids.add(str(item["id"]))
        except Exception as e:
            print(f"Advertencia al leer el archivo de datos crudos existente: {e}")
            existing_data = []

    new_records = []
    today_str = datetime.now().strftime("%Y-%m-%d")
    page = 1

    print(f"Iniciando extracción masiva de Adzuna (it-jobs)... Registros previos en disco: {len(existing_data)}")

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
                print("Límite de peticiones alcanzado (HTTP 429). Deteniendo bucle por cortesía.")
                break
            if response.status_code != 200:
                print(f"HTTP {response.status_code} en página {page}. Deteniendo extracción.")
                break

            data = response.json()
            results = data.get("results", [])

            if not results:
                print(f"No hay más resultados disponibles en la página {page}. Fin de la búsqueda.")
                break

            page_new_count = 0
            for job in results:
                job_id = str(job.get("id"))
                if job_id in existing_ids:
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
                if "remot" in txt or "teletrabajo" in txt or "home office" in txt:
                    job["modalidad"] = "remoto"
                else:
                    job["modalidad"] = "presencial"

                job["extraction_date"] = today_str

                existing_ids.add(job_id)
                new_records.append(job)
                page_new_count += 1

            print(f"Página {page}: {len(results)} vacantes encontradas ({page_new_count} nuevas).")

            page += 1
            time.sleep(sleep_sec)

        except Exception as e:
            print(f"Error en la petición en página {page}: {e}")
            break

    all_data = existing_data + new_records

    with open(RAW_PATH, "w", encoding="utf-8") as f:
        json.dump(all_data, f, ensure_ascii=False, indent=2)

    print(f"\nExtracción masiva finalizada.")
    print(f"- Registros nuevos agregados hoy: {len(new_records)}")
    print(f"- Total acumulado en {RAW_PATH}: {len(all_data)}")

if __name__ == "__main__":
    extract_adzuna()
