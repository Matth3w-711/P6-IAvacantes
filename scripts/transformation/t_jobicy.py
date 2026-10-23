from pathlib import Path
import json
import time

import requests


# Directorio raíz del proyecto: se asume que ejecutas el script desde
# cualquier ubicación dentro del proyecto y se busca la raíz por nombre.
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
RAW_FILE = RAW_DIR / "raw_jobicy.json"

API_URL = "https://jobicy.com/api/v2/remote-jobs"
PAGE_SIZE = 200

# Slugs oficiales de Jobicy para sectores tecnológicos.
INDUSTRIES = [
    "engineering",       # Software Engineering
    "data-science",      # Data Science & Analytics
    "cybersecurity",     # Cybersecurity
    "admin",             # DevOps & Infrastructure
    "qa-testing",        # QA & Testing
    "technical-support", # Technical Support
]

HEADERS = {
    "Accept": "application/json",
    "User-Agent": "ESTADIA-job-data-project/1.0",
}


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

    # Escritura temporal para reducir el riesgo de dejar un JSON incompleto.
    temp_file = RAW_FILE.with_suffix(".tmp")
    with temp_file.open("w", encoding="utf-8") as file:
        json.dump(records, file, ensure_ascii=False, indent=2)

    temp_file.replace(RAW_FILE)


def record_key(job: dict) -> str | None:
    job_id = job.get("id")
    if job_id is not None:
        return f"id:{job_id}"

    url = job.get("url")
    if url:
        return f"url:{url}"

    return None


def main() -> None:
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    records = load_existing_records()

    known_keys = {
        key
        for job in records
        if (key := record_key(job)) is not None
    }

    session = requests.Session()
    session.headers.update(HEADERS)

    new_records = []
    total_received = 0

    for industry in INDUSTRIES:
        print(f"\nConsultando Jobicy: {industry}")
        cursor = None
        seen_cursors = set()

        while True:
            params = {
                "count": PAGE_SIZE,
                "geo": "mexico",
                "industry": industry,
            }

            if cursor:
                params["cursor"] = cursor

            response = session.get(
                API_URL,
                params=params,
                timeout=45,
            )
            response.raise_for_status()
            data = response.json()

            if not isinstance(data, dict):
                raise ValueError("Jobicy devolvió una respuesta inesperada.")

            if data.get("success") is False:
                raise RuntimeError(
                    data.get("error", "Jobicy reportó un error.")
                )

            jobs = data.get("jobs", [])
            if not isinstance(jobs, list):
                raise ValueError("El campo 'jobs' no es una lista.")

            total_received += len(jobs)

            for job in jobs:
                if not isinstance(job, dict):
                    continue

                key = record_key(job)

                # Si no hay identificador ni URL, se conserva el registro.
                if key is not None and key in known_keys:
                    continue

                new_records.append(job)

                if key is not None:
                    known_keys.add(key)

            print(
                f"  Recibidas: {len(jobs)} | "
                f"Nuevas acumuladas: {len(new_records)}"
            )

            next_cursor = data.get("nextCursor")

            if not next_cursor or data.get("hasMore") is False:
                break

            if next_cursor in seen_cursors:
                print("  Cursor repetido; se detiene esta categoría.")
                break

            seen_cursors.add(next_cursor)
            cursor = next_cursor

            # Pausa breve entre páginas.
            time.sleep(0.5)

        # Pausa breve entre categorías.
        time.sleep(0.5)

    records.extend(new_records)
    save_records(records)

    print("\nExtracción Jobicy terminada.")
    print(f"Vacantes recibidas en esta ejecución: {total_received}")
    print(f"Vacantes nuevas añadidas: {len(new_records)}")
    print(f"Total acumulado en RAW: {len(records)}")
    print(f"Archivo: {RAW_FILE}")


if __name__ == "__main__":
    main()