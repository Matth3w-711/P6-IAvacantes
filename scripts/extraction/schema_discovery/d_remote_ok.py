from collections import defaultdict
import requests

URL = "https://remoteok.com/api"
TIMEOUT = 60


def firma_estructura(registro):
    return tuple(sorted(registro.keys()))


def resumir_registros(registros, titulo):
    estadisticas = defaultdict(lambda: {
        "registros": 0,
        "tipos": set(),
        "nulos": 0,
        "vacios": 0
    })

    for registro in registros:
        for campo, valor in registro.items():
            info = estadisticas[campo]
            info["registros"] += 1
            info["tipos"].add(type(valor).__name__)

            if valor is None:
                info["nulos"] += 1
            elif valor == "" or valor == [] or valor == {}:
                info["vacios"] += 1

            if "ejemplo" not in info:
                info["ejemplo"] = repr(valor)[:200]

    print(f"\n{'=' * 80}")
    print(titulo)
    print("=" * 80)
    print("Registros analizados:", len(registros))
    print("Campos diferentes:", len(estadisticas))

    for campo, info in sorted(estadisticas.items()):
        print(f"\nCampo: {campo}")
        print(
            f"  Presente en {info['registros']}/"
            f"{len(registros)} registros"
        )
        print("  Tipos:", ", ".join(sorted(info["tipos"])))
        print("  Valores nulos:", info["nulos"])
        print("  Valores vacíos:", info["vacios"])
        print("  Ejemplo:", info.get("ejemplo", "(sin ejemplo)"))


def main():
    print("=" * 80)
    print("SCHEMA DISCOVERY - REMOTE OK")
    print("=" * 80)

    try:
        response = requests.get(
            URL,
            headers={"User-Agent": "Mozilla/5.0"},
            timeout=TIMEOUT
        )

        response.raise_for_status()
        data = response.json()

        print("HTTP:", response.status_code)
        print("Tipo de respuesta:", type(data).__name__)
        print("Elementos recibidos:", len(data) if isinstance(data, list) else "N/A")
        print("Content-Type:", response.headers.get("Content-Type"))
        print("Link de paginación:", response.headers.get("Link", "(no informado)"))

        if not isinstance(data, list):
            print("\nLa respuesta no es una lista JSON.")
            print(response.text[:3000])
            return

        objetos = [item for item in data if isinstance(item, dict)]
        otros = [item for item in data if not isinstance(item, dict)]

        print("Objetos JSON:", len(objetos))
        print("Elementos de otros tipos:", len(otros))

        # Resumen global: incluye también los elementos informativos.
        resumir_registros(objetos, "ESQUEMA GLOBAL DE TODOS LOS OBJETOS")

        # Agrupar por estructura exacta para detectar variantes.
        grupos = defaultdict(list)

        for objeto in objetos:
            grupos[firma_estructura(objeto)].append(objeto)

        print("\n" + "=" * 80)
        print("ESTRUCTURAS DIFERENTES EN LA RESPUESTA")
        print("=" * 80)
        print("Cantidad de estructuras distintas:", len(grupos))

        for numero, (firma, registros) in enumerate(
            sorted(grupos.items(), key=lambda grupo: -len(grupo[1])),
            start=1
        ):
            print(f"\nEstructura {numero}")
            print("Número de registros:", len(registros))
            print("Campos:", list(firma))
            print("Ejemplo:", repr(registros[0])[:1000])

        # Clasificación diagnóstica, no extracción definitiva.
        posibles_vacantes = [
            objeto for objeto in objetos
            if "position" in objeto or "company" in objeto
        ]

        informativos = [
            objeto for objeto in objetos
            if objeto not in posibles_vacantes
        ]

        print("\nPosibles registros de vacantes:", len(posibles_vacantes))
        print("Otros objetos informativos:", len(informativos))

        if posibles_vacantes:
            resumir_registros(
                posibles_vacantes,
                "CAMPOS DE LOS POSIBLES REGISTROS DE VACANTES"
            )

        print("\n" + "=" * 80)
        print("DIAGNÓSTICO DE PAGINACIÓN")
        print("=" * 80)
        print("URL consultada:", response.url)
        print("Cabecera Link:", response.headers.get("Link", "(no informada)"))
        print("Cabecera total de resultados:",
              response.headers.get("X-Total-Count", "(no informada)"))

        claves_globales = set()
        for objeto in objetos:
            claves_globales.update(objeto.keys())

        indicadores = {
            "next", "nextCursor", "hasMore", "next_page",
            "nextPage", "total_pages", "totalPages", "page"
        }

        encontrados = claves_globales.intersection(indicadores)
        print("Posibles campos de paginación:", sorted(encontrados) or "(no encontrados)")
        print(
            "Nota: la ausencia de estos indicadores no demuestra por sí sola "
            "que no exista paginación; debe confirmarse en la documentación."
        )

    except requests.RequestException as error:
        print("Error HTTP:", error)
    except ValueError as error:
        print("Error al interpretar JSON:", error)


if __name__ == "__main__":
    main()