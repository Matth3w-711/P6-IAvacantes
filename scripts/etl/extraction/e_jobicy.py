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
RAW_PATH = os.path.join(BASE_DIR, "datos", "crudos", "raw_jobicy.json")


# ==============================================================================
# FUNCIONES AUXILIARES DE LIMPIEZA Y SANITIZACIÓN
# ==============================================================================
def sanitizar_cadena_profunda(val):
    """
    Limpia a fondo cualquier caracter Unicode problemático,
    incluyendo Line Separator (\\u2028), Paragraph Separator (\\u2029),
    espacios invisibles (\\u00a0, \\ufeff) y normaliza a NFKC.
    Evita alertas de 'Unusual Line Terminators' o 'Ambiguous Unicode' en el IDE.
    """
    if not val:
        return ""
    if not isinstance(val, str):
        val = str(val)
    val = unicodedata.normalize("NFKC", val)
    val = re.sub(r"[\u2028\u2029\u00a0\u200b\u200c\u200d\ufeff\x00-\x08\x0b\x0c\x0e-\x1f]", " ", val)
    val = val.replace("\r\n", "\n").replace("\r", "\n")
    val = val.replace("“", '"').replace("”", '"').replace("’", "'").replace("‘", "'")
    val = val.replace("–", "-").replace("—", "-")
    return val.strip()


def sanitizar_objeto_recursivo(obj):
    """Aplica la sanitización recursiva a todos los campos de texto del JSON."""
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
def extract_jobicy(sleep_sec=0.5):
    """
    Extrae EXCLUSIVAMENTE vacantes orientadas a México en Jobicy API.
    Aplica filtro directo: geo=mexico cruzado con las industrias oficiales de TI.
    Sanitiza recursivamente para evitar terminadores de línea inusuales.
    Mantiene acumulado en datos/crudos/raw_jobicy.json y evita duplicados por 'id_vacante'.
    """
    os.makedirs(os.path.dirname(RAW_PATH), exist_ok=True)

    existing_data = []
    existing_ids = set()

    # Lectura del acumulado previo en datos/crudos/raw_jobicy.json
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

    domain_part = "jobicy"
    endpoint = f"https://{domain_part}.com/api/v2/remote-jobs"
    headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36"}

    # Exclusivamente México y slugs oficiales de industrias tecnológicas en Jobicy
    geo = "mexico"
    industries = ["dev", "data-science", "engineering", "supporting"]

    targets = []
    for ind in industries:
        targets.append((ind, f"{endpoint}?count=50&industry={ind}&geo={geo}"))

    new_records = []
    today_str = datetime.now().strftime("%Y-%m-%d")

    print("=" * 65)
    print("      INICIANDO EXTRACCIÓN DE JOBICY API (e_jobicy.py)")
    print("=" * 65)
    print(f"- Ruta de destino oficial: {RAW_PATH}")
    print(f"- Registros previos en disco: {len(existing_data)}")
    print(f"- Consultas planeadas (México x {len(industries)} industrias): {len(targets)}")

    for ind, url in targets:
        try:
            res = requests.get(url, headers=headers, timeout=15)
            if res.status_code == 429:
                print("Límite HTTP 429 alcanzado en Jobicy. Deteniendo extracción...")
                break
            elif res.status_code != 200:
                print(f"HTTP {res.status_code} omitido en mexico/{ind}.")
                continue

            data = res.json()
            jobs = data.get("jobs", [])

            added_in_batch = 0
            for job in jobs:
                job_id = str(job.get("id", ""))
                if not job_id or job_id in existing_ids:
                    continue

                # Omitir imágenes pesadas
                job.pop("companyLogo", None)
                job.pop("company_logo", None)

                # Metadatos unificados del proyecto
                job["id_vacante"] = job_id
                job["url_vacante"] = job.get("url", "") or job.get("jobUrl", "")
                job["source"] = "jobicy"
                job["modalidad"] = "remoto"
                job["location"] = job.get("jobGeo") or "Mexico"
                job["extraction_date"] = today_str

                # Sanitización profunda contra terminadores de línea inusuales
                clean_job = sanitizar_objeto_recursivo(job)

                existing_ids.add(job_id)
                new_records.append(clean_job)
                added_in_batch += 1

            print(f"  Consulta [MEXICO - {ind}]: {len(jobs)} recibidas (+{added_in_batch} nuevas agregadas).")
            time.sleep(sleep_sec)

        except Exception as e:
            print(f"[ERROR] En consulta mexico/{ind}: {e}")
            continue

    # Consolidar datos acumulados sin sobrescribir ni borrar los anteriores
    all_data = existing_data + new_records

    with open(RAW_PATH, "w", encoding="utf-8") as f:
        json.dump(all_data, f, ensure_ascii=False, indent=2)

    print("\n--------------------------------------------------")
    print("Extracción de Jobicy API finalizada exitosamente.")
    print(f"- Vacantes nuevas válidas de México agregadas: {len(new_records)}")
    print(f"- Total acumulado en {RAW_PATH}: {len(all_data)}")
    print("--------------------------------------------------")


if __name__ == "__main__":
    extract_jobicy()
