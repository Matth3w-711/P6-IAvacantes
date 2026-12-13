# coordina y lleva a cabo todos los procesos de ETL (en lugar de hacerlo manualmente uno por uno).

import os
import sys
import glob
import time
import subprocess

# ==============================================================================
# SCRIPT MAESTRO DE ORQUESTACIÓN ETL - PIPELINE AUTOMATIZADO (etl.py)
# Ubicación en tu IDE: scripts/etl/etl.py
# ==============================================================================

# 1. RESOLUCIÓN DINÁMICA DE LA RAÍZ DEL PROYECTO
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

# Rutas principales del pipeline ETL
EXTRACTION_DIR = os.path.join(BASE_DIR, "scripts", "etl", "extraction")
TRANSFORMATION_DIR = os.path.join(BASE_DIR, "scripts", "etl", "transformation")

# Buscar load.py tanto en scripts/etl/load.py como en scripts/etl/load/load.py
LOAD_SCRIPT = os.path.join(BASE_DIR, "scripts", "etl", "load.py")
if not os.path.exists(LOAD_SCRIPT):
    LOAD_SCRIPT = os.path.join(BASE_DIR, "scripts", "etl", "load", "load.py")


def obtener_scripts_validos(directorio):
    """
    Escanea dinámicamente una carpeta y devuelve una lista ordenada de scripts .py válidos.
    Filtra automáticamente carpetas (como __pycache__) y archivos especiales (_*).
    """
    if not os.path.exists(directorio):
        return []

    scripts = []
    for item in sorted(os.listdir(directorio)):
        full_path = os.path.join(directorio, item)
        # Solo incluir archivos .py reales que no empiecen con guion bajo (_) y omitir carpetas como __pycache__
        if os.path.isfile(full_path) and item.endswith(".py") and not item.startswith("_"):
            scripts.append(full_path)
            
    return scripts


def ejecutar_script(script_path):
    """Ejecuta un script individual en un proceso hijo aislado de Python."""
    nombre_script = os.path.basename(script_path)
    print(f"\n▶ Ejecutando: {nombre_script} ...")
    start_time = time.time()
    
    try:
        # Ejecutar en proceso hijo aislado compartiendo stdout/stderr para ver los prints en terminal
        res = subprocess.run([sys.executable, script_path], check=True)
        elapsed = time.time() - start_time
        print(f"✔ {nombre_script} finalizado con éxito en {elapsed:.2f}s")
        return True
    except subprocess.CalledProcessError as e:
        print(f"❌ [ERROR] Falló la ejecución de {nombre_script} (Código de salida: {e.returncode})")
        return False
    except Exception as e:
        print(f"❌ [ERROR] Excepción inesperada en {nombre_script}: {e}")
        return False


def run_etl_pipeline():
    start_total = time.time()

    print("=" * 70)
    print("      INICIANDO PIPELINE AUTOMATIZADO ETL (P6-IAvacantes)")
    print("=" * 70)

    # --------------------------------------------------------------------------
    # ETAPA 1: EXTRACCIÓN DINÁMICA
    # --------------------------------------------------------------------------
    print("\n" + "#" * 70)
    print("# FASE 1: EXTRACCIÓN DE DATOS CRUDOS")
    print("#" * 70)

    scripts_extraccion = obtener_scripts_validos(EXTRACTION_DIR)
    if not scripts_extraccion:
        print(f"[ADVERTENCIA] No se encontraron scripts de extracción en: {EXTRACTION_DIR}")
    else:
        print(f"-> Scripts de extracción encontrados ({len(scripts_extraccion)}):")
        for s in scripts_extraccion:
            print(f"   • {os.path.basename(s)}")

        for script in scripts_extraccion:
            exito = ejecutar_script(script)
            if not exito:
                print(f"\n[ABORTANDO PIPELINE] Se interrumpió el proceso por error en extracción.")
                return

    # --------------------------------------------------------------------------
    # ETAPA 2: TRANSFORMACIÓN DINÁMICA
    # --------------------------------------------------------------------------
    print("\n" + "#" * 70)
    print("# FASE 2: TRANSFORMACIÓN Y LIMPIEZA DE DATOS")
    print("#" * 70)

    scripts_transformacion = obtener_scripts_validos(TRANSFORMATION_DIR)
    if not scripts_transformacion:
        print(f"[ADVERTENCIA] No se encontraron scripts de transformación en: {TRANSFORMATION_DIR}")
    else:
        print(f"-> Scripts de transformación encontrados ({len(scripts_transformacion)}):")
        for s in scripts_transformacion:
            print(f"   • {os.path.basename(s)}")

        for script in scripts_transformacion:
            exito = ejecutar_script(script)
            if not exito:
                print(f"\n[ABORTANDO PIPELINE] Se interrumpió el proceso por error en transformación.")
                return

    # --------------------------------------------------------------------------
    # ETAPA 3: CARGA Y CONSOLIDACIÓN FINAL
    # --------------------------------------------------------------------------
    print("\n" + "#" * 70)
    print("# FASE 3: CARGA Y CONSOLIDACIÓN DE DATASETS FINALES")
    print("#" * 70)

    if os.path.exists(LOAD_SCRIPT):
        exito_load = ejecutar_script(LOAD_SCRIPT)
        if not exito_load:
            print(f"\n[ADVERTENCIA] La fase de Carga (load.py) finalizó con errores.")
    else:
        print(f"[ERROR] No se encontró el script de carga en: {LOAD_SCRIPT}")

    elapsed_total = time.time() - start_total
    print("\n" + "=" * 70)
    print(f"      PIPELINE ETL COMPLETADO EXITOSAMENTE EN {elapsed_total:.2f} SEGUNDOS")
    print("=" * 70)


if __name__ == "__main__":
    run_etl_pipeline()
