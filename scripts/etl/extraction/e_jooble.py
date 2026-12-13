import os
import sys
import json
import time
import http.client
import re
from datetime import datetime
from dotenv import load_dotenv

# ==============================================================================
# SCRIPT DE EXTRACCIÓN AUTOMATIZADA - JOOBLE MÉXICO (e_jooble.py)
# Ubicación en tu IDE: scripts/etl/extraction/e_jooble.py
# ==============================================================================

# 1. RESOLUCIÓN DINÁMICA DE RUTAS Y CONFIGURACIÓN DEL PROYECTO
CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))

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

# Agregar scripts/etl al sys.path para importar keywords.py directamente
ETL_DIR = os.path.join(BASE_DIR, "scripts", "etl")
if ETL_DIR not in sys.path:
    sys.path.insert(0, ETL_DIR)

# Importación única y directa desde el módulo centralizado keywords.py
from keywords import obtener_terminos_extraccion, limpiar_texto_unicode

# Cargar variables de entorno (.env)
load_dotenv(os.path.join(BASE_DIR, ".env"))

RAW_PATH = os.path.join(BASE_DIR, "datos", "crudos", "raw_jooble.json")
HOST_JOOBLE = "mx.jooble.org"


def obtener_claves_jooble_dinamicas():
    """
    Detecta automáticamente las 12 claves JOOBLE_API_KEY_1..12 del archivo .env.
    Las ordena numéricamente para consumirlas en secuencia (1,200 solicitudes/día).
    """
    candidatas = {}
    for var_name, value in os.environ.items():
        if var_name.startswith("JOOBLE_API_KEY") and value:
            val_limpio = value.strip().strip('"').strip("'")
            if val_limpio:
                candidatas[var_name] = val_limpio

    def clave_sort_key(nombre):
        match = re.search(r'\d+', nombre)
        if match:
            return (1, int(match.group()))
        return (0, 0)

    variables_ordenadas = sorted(candidatas.keys(), key=clave_sort_key)
    claves = []
    for v in variables_ordenadas:
        if candidatas[v] not in claves:
            claves.append(candidatas[v])

    return claves


def consultar_jooble_api(host, api_key, payload_dict):
    """
    Realiza la consulta POST a mx.jooble.org usando http.client.
    Aplica fallback HTTPS -> HTTP en caso de problemas de socket o certificado.
    """
    body = json.dumps(payload_dict)
    headers = {"Content-type": "application/json"}

    try:
        connection = http.client.HTTPSConnection(host, timeout=20)
        connection.request("POST", f"/api/{api_key}", body, headers)
        response = connection.getresponse()
        status = response.status
        reason = response.reason
        data_raw = response.read().decode("utf-8")
        connection.close()
        return status, reason, data_raw
    except Exception:
        try:
            connection = http.client.HTTPConnection(host, timeout=20)
            connection.request("POST", f"/api/{api_key}", body, headers)
            response = connection.getresponse()
            status = response.status
            reason = response.reason
            data_raw = response.read().decode("utf-8")
            connection.close()
            return status, reason, data_raw
        except Exception as e_inner:
            return 500, str(e_inner), ""


def extract_jooble(sleep_sec=1.0):
    claves = obtener_claves_jooble_dinamicas()
    if not claves:
        print("[ERROR] No se encontraron claves JOOBLE_API_KEY en el archivo .env")
        return

    key_idx = 0
    api_key_actual = claves[key_idx]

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
            print(f"[ADVERTENCIA] Al leer {RAW_PATH}: {e}")
            existing_data = []

    registros_previos = len(existing_data)
    # Obtiene dinámicamente la lista de términos directamente desde keywords.py
    terminos_busqueda = obtener_terminos_extraccion("ALL")

    print("=" * 65)
    print("      INICIANDO EXTRACCIÓN DE JOOBLE MÉXICO (mx.jooble.org)")
    print("=" * 65)
    print(f"- Host oficial: {HOST_JOOBLE}")
    print(f"- Claves API detectadas en .env: {len(claves)} (Capacidad: {len(claves)*100} req/día)")
    print(f"- Registros previos en disco: {registros_previos}")
    print(f"- Términos a consultar (desde keywords.py): {len(terminos_busqueda)}\n")

    new_records = []
    today_str = datetime.now().strftime("%Y-%m-%d")
    todas_agotadas = False

    for idx, query in enumerate(terminos_busqueda, 1):
        if todas_agotadas:
            break

        page = 1
        nuevas_en_query = 0

        while True:
            payload = {
                "keywords": query,
                "location": "Mexico",
                "page": page
            }

            status, reason, response_text = consultar_jooble_api(HOST_JOOBLE, api_key_actual, payload)
            print(f"  ↳ [{idx}/{len(terminos_busqueda)}] '{query}' -> Pág {page}... ", end="", flush=True)

            # Rotación de clave si alcanza límite (403, 429)
            if status in [403, 429]:
                print(f"[Aviso] Clave #{key_idx + 1} agotada o restringida (HTTP {status} {reason}).")
                key_idx += 1
                if key_idx < len(claves):
                    api_key_actual = claves[key_idx]
                    print(f"[Rotación] Cambiando a clave #{key_idx + 1} de {len(claves)} ({api_key_actual[:6]}...) y reintentando...")
                    time.sleep(1)
                    continue
                else:
                    print("[Alto Total] Se agotaron todas las claves API de Jooble en el .env.")
                    todas_agotadas = True
                    break

            if status != 200:
                print(f"[{idx}/{len(terminos_busqueda)}] HTTP {status} {reason} en query '{query}' (página {page}).")
                break

            try:
                data = json.loads(response_text)
            except Exception as e:
                print(f"[{idx}/{len(terminos_busqueda)}] Error procesando respuesta JSON en '{query}': {e}")
                break

            jobs = data.get("jobs", [])
            if not jobs:
                break

            added_in_page = 0
            for item in jobs:
                job_id = str(item.get("id", ""))
                if not job_id or job_id in existing_ids:
                    continue

                title_clean = limpiar_texto_unicode(item.get("title", ""))
                snippet_clean = limpiar_texto_unicode(item.get("snippet", ""))
                loc_clean = limpiar_texto_unicode(item.get("location", ""))
                salary_raw = limpiar_texto_unicode(item.get("salary", ""))
                job_url = item.get("link", "")

                texto_todo = (title_clean + " " + snippet_clean + " " + loc_clean).lower()
                modalidad = "remoto" if any(w in texto_todo for w in ["remote", "remoto", "home office", "teletrabajo"]) else "presencial"

                registro = {
                    "id_vacante": job_id,
                    "title": title_clean,
                    "snippet": snippet_clean,
                    "location": loc_clean or "Mexico",
                    "salary_raw": salary_raw,
                    "source": "jooble",
                    "company": limpiar_texto_unicode(item.get("company", "")),
                    "type": limpiar_texto_unicode(item.get("type", "")),
                    "url_vacante": job_url,
                    "modalidad": modalidad,
                    "extraction_date": today_str,
                    "query_usada": query
                }

                existing_ids.add(job_id)
                new_records.append(registro)
                added_in_page += 1
                nuevas_en_query += 1

            print(f"+{added_in_page} nuevas")

            # Detener paginación únicamente si 0 vacantes nuevas fueron agregadas en esta página
            if added_in_page == 0:
                break

            page += 1
            time.sleep(sleep_sec)

        if not todas_agotadas:
            print(f"Término [{idx}/{len(terminos_busqueda)}] '{query}': +{nuevas_en_query} nuevas vacantes (páginas revisadas: {page}).")
        time.sleep(sleep_sec)

    all_data = existing_data + new_records

    with open(RAW_PATH, "w", encoding="utf-8") as f:
        json.dump(all_data, f, ensure_ascii=False, indent=2)

    print("\n--------------------------------------------------")
    print("Extracción de Jooble finalizada exitosamente.")
    print(f"- Total acumulado en disco (raw_jooble.json): {len(all_data)}")
    print(f"- Nuevas vacantes recuperadas en esta sesión: {len(new_records)}")
    print("--------------------------------------------------")


if __name__ == "__main__":
    extract_jooble()
