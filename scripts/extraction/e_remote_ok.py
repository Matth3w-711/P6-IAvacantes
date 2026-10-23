
import json
import re
from datetime import datetime
from pathlib import Path

import requests

SOURCE = "remote_ok"
API_URL = "https://remoteok.com/api"

TECH_TAGS = [
    "dev", "engineer", "technical", "software", "python", "javascript",
    "typescript", "java", "golang", "ruby", "php", "react", "node",
    "full stack", "frontend", "backend", "mobile", "saas", "data",
    "data science", "machine learning", "ai", "devops", "sys admin",
    "linux", "aws", "gcp", "network", "infosec", "security", "qa",
    "testing", "automation", "technical support", "sre", "database",
]

LOGO_FIELDS = {"logo", "company_logo"}

TECH_PATTERN = re.compile(
    r"\b("
    r"software|developer|development|engineer|engineering|"
    r"programmer|programming|python|javascript|typescript|"
    r"java|golang|ruby|php|react|node|frontend|front-end|"
    r"backend|back-end|full[\s-]?stack|mobile|data science|"
    r"data engineer|data analyst|machine learning|"
    r"artificial intelligence|\bai\b|devops|sysadmin|"
    r"system administrator|linux|aws|gcp|cloud|network|"
    r"cybersecurity|security|infosec|quality assurance|"
    r"\bqa\b|testing|automation|site reliability|"
    r"\bsre\b|database|technical support|it support|"
    r"technical account manager"
    r")\b",
    re.IGNORECASE,
)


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
RAW_FILE = RAW_DIR / "raw_remote_ok.json"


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

    # Elimina los campos de logos antes de guardar.
    for field in LOGO_FIELDS:
        prepared.pop(field, None)

    # Convierte todos los campos que contengan listas a texto.
    for field, value in list(prepared.items()):
        if isinstance(value, list):
            prepared[field] = list_to_text(value)

    # Añade metadatos sin eliminar los campos originales.
    prepared["vacancy_url"] = (
        prepared.get("url")
        or prepared.get("apply_url")
        or prepared.get("vacancy_url")
    )
    prepared["source"] = SOURCE
    prepared["extraction_date"] = extraction_date

    return prepared


def record_key(job):
    """Genera una clave para detectar duplicados."""
    job_id = job.get("id") or job.get("slug")

    if job_id is not None:
        return f"id:{job_id}"

    url = (
        job.get("url")
        or job.get("apply_url")
        or job.get("vacancy_url")
    )

    if url:
        return f"url:{url.strip().rstrip('/')}"

    return None


def is_mexico_location(job):
    """Comprueba si la ubicación menciona México."""
    location = str(job.get("location") or "").strip().lower()

    return bool(
        re.search(r"mexico|m[eé]xico|mexican", location)
    )


def is_technical_job(job):
    """Filtra vacantes relacionadas con tecnología."""
    title = str(job.get("position") or job.get("title") or "")
    description = str(job.get("description") or "")
    tags = job.get("tags", "")

    if isinstance(tags, list):
        tags = ", ".join(str(tag) for tag in tags)

    searchable_text = f"{title} {tags} {description}"

    return bool(TECH_PATTERN.search(searchable_text))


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
    """Consulta Remote OK mediante varias etiquetas tecnológicas."""
    jobs_by_key = {}
    jobs_without_key = []

    headers = {
        "User-Agent": "Mozilla/5.0 (compatible; EstadiaVacancies/1.0)"
    }

    for tag in TECH_TAGS:
        print(f"Consultando etiqueta: {tag}")

        response = requests.get(
            API_URL,
            params={"tag": tag},
            headers=headers,
            timeout=30,
        )
        response.raise_for_status()

        data = response.json()

        if not isinstance(data, list):
            print(f"Respuesta inesperada para la etiqueta: {tag}")
            continue

        # Remote OK puede incluir un objeto informativo al principio.
        for job in data:
            if not isinstance(job, dict):
                continue

            if not (job.get("id") or job.get("position") or job.get("url")):
                continue

            if not is_mexico_location(job):
                continue

            if not is_technical_job(job):
                continue

            key = record_key(job)

            if key is None:
                jobs_without_key.append(job)
            else:
                jobs_by_key[key] = job

    return list(jobs_by_key.values()) + jobs_without_key


def main():
    print("Iniciando extracción de Remote OK...")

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

    print(f"Vacantes recibidas y filtradas: {len(jobs)}")
    print(f"Vacantes nuevas guardadas: {len(new_records)}")
    print(f"Total de registros en RAW: {len(records)}")
    print(f"Archivo guardado en: {RAW_FILE}")


if __name__ == "__main__":
    main()