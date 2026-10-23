import os
import sys
import json
import csv
import re

# Asegurar que el directorio del script está en sys.path para importar keywords.py
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

from keywords import es_puesto_ti, detectar_terminos_ia

# Determinar el directorio raíz del proyecto (P6-IAvacantes)
BASE_DIR = os.path.dirname(os.path.dirname(SCRIPT_DIR))

# Determinar rutas relativas al proyecto de forma dinámica
RAW_PATH = os.path.join(BASE_DIR, "datos", "crudos", "raw_adzuna.json")
if not os.path.exists(RAW_PATH):
    RAW_PATH = os.path.join("datos", "crudos", "raw_adzuna.json")

PROC_PATH = os.path.join(BASE_DIR, "datos", "procesados", "processed_adzuna.csv")

def extraer_salario_regex(texto):
    """
    Busca patrones salariales en el texto de la descripción cuando la API no entrega salario estructurado.
    Retorna el salario promedio anualizado en MXN si encuentra coincidencia.
    """
    if not texto:
        return None
    
    texto_str = str(texto)
    
    # Patron para rango mensual: ej. "$20,000 a $25,000" o "20000 - 25000"
    patron_rango = r"\$\s*([\d,]+)\s*(?:a|-)\s*\$\s*([\d,]+)"
    match_rango = re.search(patron_rango, texto_str, re.IGNORECASE)
    if match_rango:
        try:
            min_val = float(match_rango.group(1).replace(",", ""))
            max_val = float(match_rango.group(2).replace(",", ""))
            if 5000 <= min_val <= 200000 and 5000 <= max_val <= 200000:
                prom_mensual = (min_val + max_val) / 2
                return round(prom_mensual * 12, 2)
        except ValueError:
            pass

    # Patron para sueldo unico mensual: ej. "Sueldo $25,000" o "Salario: $30000"
    patron_unico = r"(?:sueldo|salario|pago)\s*(?:de)?\s*\$\s*([\d,]+)"
    match_unico = re.search(patron_unico, texto_str, re.IGNORECASE)
    if match_unico:
        try:
            val = float(match_unico.group(1).replace(",", ""))
            if 5000 <= val <= 200000:
                return round(val * 12, 2)
        except ValueError:
            pass

    return None

def transform_adzuna():
    if not os.path.exists(RAW_PATH):
        print(f"Error: No se encontró el archivo de origen en {RAW_PATH}")
        return

    os.makedirs(os.path.dirname(PROC_PATH), exist_ok=True)

    if os.path.exists(PROC_PATH):
        os.remove(PROC_PATH)

    with open(RAW_PATH, "r", encoding="utf-8") as f:
        raw_data = json.load(f)

    rows = []
    descartadas_salario = 0
    descartadas_puesto = 0
    idx_valid = 1

    for item in raw_data:
        puesto_str = str(item.get("title", "")).strip()
        desc_str = str(item.get("description", ""))

        # -------------------------------------------------------------
        # FILTRO 1: SALARIO (Evaluación primaria por ser el campo crítico)
        # -------------------------------------------------------------
        sal_min = item.get("salary_min")
        sal_max = item.get("salary_max")

        if sal_min is not None and sal_max is not None:
            ann_sal = round((sal_min + sal_max) / 2, 2)
        elif sal_min is not None:
            ann_sal = sal_min
        elif sal_max is not None:
            ann_sal = sal_max
        else:
            # Plan B: Intentar rescatar salario por Regex en la descripción
            ann_sal = extraer_salario_regex(desc_str)

        # Si tras ambos intentos NO hay salario, se descarta PRIMERO
        if ann_sal is None:
            descartadas_salario += 1
            continue

        # -------------------------------------------------------------
        # FILTRO 2: PUESTO (Validación desde módulo keywords.py)
        # -------------------------------------------------------------
        if not es_puesto_ti(puesto_str):
            descartadas_puesto += 1
            continue

        # -------------------------------------------------------------
        # DETECCIÓN DE IA Y ASIGNACIÓN DE ID SECUENCIAL CONTINUO
        # -------------------------------------------------------------
        texto_completo = puesto_str + " " + desc_str
        ia_status, ia_terms = detectar_terminos_ia(texto_completo)

        rows.append({
            "id_general": f"adzuna{idx_valid}",
            "url_vacante": item.get("url_vacante") or item.get("redirect_url", ""),
            "source": "adzuna",
            "extraction_date": item.get("extraction_date", ""),
            "puesto": puesto_str,
            "annual_salary": ann_sal,
            "salary_currency": "MXN",
            "ia_status": ia_status,
            "ia_terms": ia_terms,
            "modalidad": item.get("modalidad", "presencial"),
            "location": "Mexico"
        })
        
        idx_valid += 1

    headers = [
        "id_general", "url_vacante", "source", "extraction_date",
        "puesto", "annual_salary", "salary_currency", "ia_status",
        "ia_terms", "modalidad", "location"
    ]

    with open(PROC_PATH, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=headers)
        w.writeheader()
        w.writerows(rows)

    print(f"Transformación finalizada con éxito.")
    print(f"- Total procesadas: {len(raw_data)}")
    print(f"- Descartadas PRIMERO por falta de salario: {descartadas_salario}")
    print(f"- Descartadas DESPUÉS por puesto no TI: {descartadas_puesto}")
    print(f"- Conservadas VÁLIDAS: {len(rows)} (con IDs de adzuna1 a adzuna{len(rows)})")

if __name__ == "__main__":
    transform_adzuna()
