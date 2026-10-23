from pathlib import Path
import json
import re

import requests


def find_project_root() -> Path:
    current = Path(__file__).resolve()
    for parent in current.parents:
        if (parent / "scripts").is_dir() and (parent / "datos").is_dir():
            return parent
    raise FileNotFoundError(
        "No se encontró la raíz del proyecto con las carpetas scripts y datos."
    )


ROOT = find_project_root()
RAW_DIR = ROOT / "datos" / "crudos"
RAW_FILE = RAW_DIR / "raw_remote_ok.json"

API_URL = "https://remoteok.com/api"

HEADERS = {
    "Accept": "application/json",
    "User-Agent": "ESTADIA-job-data-project/1.0",
}

# Términos técnicos para identificar sectores relacionados con computación.
TECH_TERMS = {
    "software", "developer", "development", "programmer",
    "programming", "engineer", "engineering", "dev", "full stack",
    "frontend", "front-end", "backend", "back-end", "web developer",
    "mobile developer", "app developer", "python", "javascript",
    "typescript", "java", "golang", "ruby", "php", "react", "node",
    "database", "sql", "data engineer", "data science", "analytics",
    "machine learning", "artificial intelligence", "ai", "ml",
    "devops", "sys admin", "system administrator", "systems engineer",
    "infrastructure", "cloud", "aws", "azure", "gcp", "linux",
    "network", "networking", "network engineer", "it",
    "information technology", "cybersecurity", "infosec",
    "security engineer", "qa", "quality assurance", "testing",
    "automation engineer", "technical support", "technical",
    "sre", "site reliability", "platform engineer", "embedded",
    "firmware", "computer vision", "data analyst",
}

MEXICO_PATTERN = re.compile(r"\bm[eé]xico\b", re.IGNORECASE)


def load_existing_records() -> list[dict]:
    if not RAW_FILE.exists():
        return []

    with RAW_FILE.open("r", encoding="utf-8") as file:
        data = json.load(file)

    if not isinstance(data, list):
        raise ValueError(
            f"{RAW_FILE} debe contener un arreglo JSON de vacantes."
        )

    return data


def save_records(records: list[dict]) -> None:
    RAW_DIR.mkdir(parents=True, exist_ok=True)

    temp_file = RAW_FILE.with_suffix(".tmp")
    with temp_file.open("w", encoding="utf-8") as file:
        json.dump(records, file, ensure_ascii=False, indent=2)

    temp_file.replace(RAW_FILE)


def record_key(job: dict) -> str | None:
    job_id = job.get("id")
    if job_id is not None:
        return f"id:{job_id}"

    url = job.get("url") or job.get("apply_url")
    if url:
        return f"url:{url}"

    return None


def is_mexico_location(job: dict) -> bool:
    # Se filtra únicamente con el campo de ubicación de la API.
    location = str(job.get("location") or "")
    return bool(MEXICO_PATTERN.search(location))


def is_technical_job(job: dict) -> bool:
    position = str(job.get("position") or "")
    tags = job.get("tags") or []

    if isinstance(tags, str):
        tags_text = tags
    elif isinstance(tags, list):
        tags_text = " ".join(str(tag) for tag in tags)
    else:
        tags_text = ""

    searchable_text = f"{position} {tags_text}".casefold()

    return any(term.casefold() in searchable_text for term in TECH_TERMS)


def main() -> None:
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    records = load_existing_records()

    known_keys = {
        key
        for job in records
        if (key := record_key(job)) is not None
    }

    response = requests.get(
        API_URL,
        headers=HEADERS,
        timeout=60,
    )
    response.raise_for_status()
    data = response.json()

    if not isinstance(data, list):
        raise ValueError("Remote OK devolvió una respuesta inesperada.")

    new_records = []
    jobs_received = 0
    jobs_mexico = 0
    jobs_technical = 0

    for job in data:
        if not isinstance(job, dict):
            # Conserva la respuesta informativa/legal en el RAW
            # únicamente si se trata de un objeto sin estructura de vacante.
            continue

        # Ignora objetos informativos que no son vacantes.
        if not job.get("id") or not job.get("position"):
            continue

        jobs_received += 1

        if not is_mexico_location(job):
            continue
        jobs_mexico += 1

        if not is_technical_job(job):
            continue
        jobs_technical += 1

        key = record_key(job)

        if key is not None and key in known_keys:
            continue

        new_records.append(job)

        if key is not None:
            known_keys.add(key)

    records.extend(new_records)
    save_records(records)

    print("\nExtracción Remote OK terminada.")
    print(f"Vacantes recibidas del feed: {jobs_received}")
    print(f"Vacantes con ubicación en México: {jobs_mexico}")
    print(f"Vacantes de sectores tecnológicos en México: {jobs_technical}")
    print(f"Vacantes nuevas añadidas: {len(new_records)}")
    print(f"Total acumulado en RAW: {len(records)}")
    print(f"Archivo: {RAW_FILE}")


if __name__ == "__main__":
    main()