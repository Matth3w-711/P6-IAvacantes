
import json
from datetime import datetime
from pathlib import Path

import requests


SOURCE = "jobicy"
API_URL = "https://jobicy.com/api/v2/remote-jobs"
PAGE_SIZE = 200


INDUSTRIES = [
    "engineering", "data-science", "cybersecurity",
    "admin", "qa-testing", "technical-support",
]


LOGO_FIELDS = {"companyLogo"}


def find_project_root():
    """Encuentra la raíz del proyecto."""
    current = Path(__file__).resolve()

    for parent in current.parents:
        if (parent / "scripts").is_dir() and (parent / "datos").is_dir():
            return parent

    raise FileNotFoundError(
        "No se encontró la raíz del proyecto con las carpetas "
        "'scripts' y 'datos'."
    )


PROJECT_ROOT = find_project_root()
RAW_DIR = PROJECT_ROOT / "datos" / "crudos"
RAW_FILE = RAW_DIR / "raw_jobicy.json"


def initialize_raw_file():
    """Crea la carpeta y el JSON si todavía no existen."""
    RAW_DIR.mkdir(parents=True, exist_ok=True)

    if not RAW_FILE.exists():
        RAW_FILE.write_text("[]", encoding="utf-8")


def load_records():
    """Carga las vacantes almacenadas."""
    initialize_raw_file()

    with RAW_FILE.open("r", encoding="utf-8") as file:
        records = json.load(file)

    if not isinstance(records, list):
        raise ValueError("El archivo RAW debe contener una lista JSON.")

    return records


def save_records(records):
    """Guarda los registros de forma segura."""
    temporary_file = RAW_FILE.with_suffix(".tmp")

    with temporary_file.open("w", encoding="utf-8") as file:
        json.dump(
            records,
            file,
            ensure_ascii=False,
            indent=2,
        )

    temporary_file.replace(RAW_FILE)


def list_to_text(value):
    """Convierte una lista en texto separado por comas."""
    if not isinstance(value, list):
        return value

    values = []

    for item in value:
        if isinstance(item, (dict, list)):
            values.append(
                json.dumps(item, ensure_ascii=False)
            )
        elif item is not None:
            values.append(str(item))

    return ", ".join(values)


def prepare_job(job, extraction_date):
    """Limpia y prepara una vacante antes de guardarla."""
    prepared = job.copy()

    # Elimina el campo de logo antes de guardar.
    for field in LOGO_FIELDS:
        prepared.pop(field, None)

    # Convierte todos los campos que contengan listas a texto.
    for field, value in list(prepared.items()):
        if isinstance(value, list):
            prepared[field] = list_to_text(value)

    # Conserva los campos originales y añade los metadatos.
    prepared["vacancy_url"] = (
        prepared.get("url")
        or prepared.get("vacancy_url")
    )
    prepared["source"] = SOURCE
    prepared["extraction_date"] = extraction_date

    return prepared


def record_key(job):
    """Genera una clave para detectar duplicados."""
    job_id = job.get("id") or job.get("jobId")

    if job_id is not None:
        return f"id:{job_id}"

    url = job.get("url") or job.get("vacancy_url")

    if url:
        return f"url:{url.strip().rstrip('/')}"

    return None


def normalize_existing_records(records):
    """Actualiza los registros RAW que ya estaban guardados."""
    normalized = []
    known_keys = set()

    for record in records:
        if not isinstance(record, dict):
            continue

        extraction_date = record.get("extraction_date")

        if not extraction_date:
            extraction_date = datetime.now().astimezone().isoformat(
                timespec="seconds"
            )

        prepared = prepare_job(record, extraction_date)
        key = record_key(prepared)

        if key is not None and key in known_keys:
            continue

        normalized.append(prepared)

        if key is not None:
            known_keys.add(key)

    return normalized, known_keys


def fetch_jobs():
    """Consulta la API de Jobicy y recorre las páginas disponibles."""
    jobs_by_key = {}
    jobs_without_key = []
    cursor = None
    seen_cursors = set()

    while True:
        params = {
            "geo": "mexico",
            "count": PAGE_SIZE,
        }

        if cursor is not None:
            params["cursor"] = cursor

        response = requests.get(
            API_URL,
            params=params,
            timeout=30,
        )
        response.raise_for_status()

        data = response.json()
        jobs = data.get("jobs", [])

        if not isinstance(jobs, list):
            raise ValueError(
                "La respuesta de Jobicy no contiene una lista válida "
                "en el campo 'jobs'."
            )

        for job in jobs:
            if not isinstance(job, dict):
                continue

            key = record_key(job)

            if key is None:
                jobs_without_key.append(job)
            else:
                jobs_by_key[key] = job

        has_more = data.get("hasMore", False)
        next_cursor = data.get("nextCursor")

        if not has_more or next_cursor is None:
            break

        if next_cursor in seen_cursors:
            print("Se detectó un cursor repetido. Se detiene la paginación.")
            break

        seen_cursors.add(next_cursor)
        cursor = next_cursor

    return list(jobs_by_key.values()) + jobs_without_key


def main():
    print("Iniciando extracción de Jobicy...")

    records = load_records()
    records, known_keys = normalize_existing_records(records)

    extraction_date = datetime.now().astimezone().isoformat(
        timespec="seconds"
    )

    jobs = fetch_jobs()

    new_records = []

    for job in jobs:
        prepared = prepare_job(job, extraction_date)
        key = record_key(prepared)

        if key is not None and key in known_keys:
            continue

        new_records.append(prepared)

        if key is not None:
            known_keys.add(key)

    records.extend(new_records)
    save_records(records)

    print(f"Vacantes recibidas de Jobicy: {len(jobs)}")
    print(f"Vacantes nuevas guardadas: {len(new_records)}")
    print(f"Total de registros en RAW: {len(records)}")
    print(f"Archivo guardado en: {RAW_FILE}")


if __name__ == "__main__":
    main()
