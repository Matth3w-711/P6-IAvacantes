from collections import defaultdict
import requests

URL = "https://jobicy.com/api/v2/remote-jobs"
TIMEOUT = 60


def obtener_tipo(valor):
    return type(valor).__name__


def valor_vacio(valor):
    return (
        valor is None
        or valor == ""
        or valor == []
        or valor == {}
    )


def analizar_registro(registro, estadisticas, indice):
    campos_en_registro = set()

    def recorrer(valor, ruta):
        campos_en_registro.add(ruta)

        estadisticas[ruta]["tipos"].add(obtener_tipo(valor))

        if valor is None:
            estadisticas[ruta]["nulos"] += 1
        elif valor_vacio(valor):
            estadisticas[ruta]["vacios"] += 1

        if "ejemplo" not in estadisticas[ruta]:
            estadisticas[ruta]["ejemplo"] = repr(valor)[:200]

        if isinstance(valor, dict):
            for clave, contenido in valor.items():
                recorrer(contenido, f"{ruta}.{clave}")

        elif isinstance(valor, list):
            for elemento in valor:
                if isinstance(elemento, dict):
                    for clave, contenido in elemento.items():
                        recorrer(contenido, f"{ruta}[].{clave}")

    for clave, valor in registro.items():
        recorrer(valor, clave)

    for campo in campos_en_registro:
        estadisticas[campo]["registros"] += 1


def main():
    print("=" * 80)
    print("SCHEMA DISCOVERY - JOBICY")
    print("=" * 80)

    session = requests.Session()
    cursor = None
    cursores_utilizados = set()
    estadisticas = defaultdict(lambda: {
        "registros": 0,
        "tipos": set(),
        "nulos": 0,
        "vacios": 0
    })

    total_vacantes = 0
    numero_pagina = 0

    try:
        while True:
            params = {}

            if cursor:
                params["cursor"] = cursor

            response = session.get(
                URL,
                params=params,
                timeout=TIMEOUT
            )

            response.raise_for_status()
            data = response.json()
            numero_pagina += 1

            if not isinstance(data, dict):
                print("La respuesta no es un objeto JSON.")
                print(response.text[:2000])
                return

            if data.get("success") is False:
                print("La API informó un error:", data)
                return

            jobs = data.get("jobs", [])

            print(f"\n--- Página {numero_pagina} ---")
            print("HTTP:", response.status_code)
            print("Versión API:", data.get("apiVersion"))
            print("Campos del objeto principal:", list(data.keys()))
            print("jobCount:", data.get("jobCount"))
            print("Vacantes recibidas en esta página:", len(jobs))
            print("hasMore:", data.get("hasMore"))
            print("nextCursor presente:", bool(data.get("nextCursor")))
            print("Última actualización:", data.get("lastUpdate"))
            print("Filtros declarados:", data.get("appliedFilters"))

            if not isinstance(jobs, list):
                print("El campo jobs no es una lista.")
                return

            for job in jobs:
                if isinstance(job, dict):
                    total_vacantes += 1
                    analizar_registro(
                        job,
                        estadisticas,
                        total_vacantes
                    )

            siguiente_cursor = data.get("nextCursor")

            if not siguiente_cursor:
                print("\nNo hay otro cursor disponible.")
                break

            if siguiente_cursor in cursores_utilizados:
                print("\nAVISO: la API repitió un cursor. Se detiene el recorrido.")
                break

            cursores_utilizados.add(siguiente_cursor)
            cursor = siguiente_cursor

        print("\n" + "=" * 80)
        print("RESUMEN DEL ESQUEMA DE JOBICY")
        print("=" * 80)
        print("Páginas consultadas:", numero_pagina)
        print("Total de registros examinados:", total_vacantes)
        print("Campos y rutas encontrados:", len(estadisticas))

        for campo, info in sorted(estadisticas.items()):
            print(f"\nCampo: {campo}")
            print(
                f"  Presente en {info['registros']}/"
                f"{total_vacantes} registros"
            )
            print("  Tipos:", ", ".join(sorted(info["tipos"])))
            print("  Valores nulos:", info["nulos"])
            print("  Valores vacíos:", info["vacios"])
            print("  Ejemplo:", info.get("ejemplo", "(sin ejemplo)"))

    except requests.RequestException as error:
        print("Error HTTP:", error)
    except ValueError as error:
        print("Error al interpretar JSON:", error)
    finally:
        session.close()


if __name__ == "__main__":
    main()