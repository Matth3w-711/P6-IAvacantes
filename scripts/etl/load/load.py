import os
import sys
import glob
import json
import pandas as pd

# ==============================================================================
# SCRIPT DE CARGA Y CONSOLIDACIÓN DE DATASETS FINALES (load.py)
# Ubicación en tu IDE: scripts/etl/load.py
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

# Agregar scripts/analisis al sys.path para importar metricas.py
ANALISIS_DIR = os.path.join(BASE_DIR, "scripts", "analisis")
if ANALISIS_DIR not in sys.path:
    sys.path.insert(0, ANALISIS_DIR)

from metricas import calcular_outliers_iqr_por_puesto, consolidar_reporte_metricas_json

# Rutas estándar del proyecto
PROCESADOS_DIR = os.path.join(BASE_DIR, "datos", "procesados")
FINAL_DIR = os.path.join(BASE_DIR, "datos", "final")
RESULTADOS_DIR = os.path.join(BASE_DIR, "resultados")

# 2. DEFINICIÓN DE COLUMNAS OFICIALES (Secuencia exacta de 13 columnas incluyendo 'outlier')
MAIN_COLUMNS = [
    "id_general",
    "url_vacante",
    "source",
    "extraction_date",
    "rol",
    "puesto",
    "exclusividad",
    "annual_salary",
    "salary_currency",
    "outlier",
    "ia_status",
    "modalidad",
    "location"
]

AUX_COLUMNS = [
    "id_general",
    "rol",
    "puesto",
    "ia_terms"
]


def consolidar_datasets():
    print("=" * 65)
    print("      EJECUTANDO CARGA Y CONSOLIDACIÓN DE DATASETS (load.py)")
    print("=" * 65)

    # A. Verificar existencia de la carpeta de procesados
    if not os.path.exists(PROCESADOS_DIR):
        print(f"[ERROR] No se encontró la carpeta de procesados: {PROCESADOS_DIR}")
        return

    # B. Buscar todos los archivos .csv en datos/procesados/ (dinámico por fuente)
    archivos_csv = glob.glob(os.path.join(PROCESADOS_DIR, "*.csv"))

    if not archivos_csv:
        print(f"[ADVERTENCIA] No se encontraron archivos .csv en: {PROCESADOS_DIR}")
        return

    print(f"-> Archivos procesados encontrados ({len(archivos_csv)}):")
    for f in sorted(archivos_csv):
        print(f"   - {os.path.basename(f)}")

    # C. Leer y concatenar todos los CSVs procesados
    dataframes = []
    for f in sorted(archivos_csv):
        try:
            df_temp = pd.read_csv(f, dtype=str)
            if not df_temp.empty:
                dataframes.append(df_temp)
        except Exception as e:
            print(f"[ERROR] No se pudo leer {os.path.basename(f)}: {e}")

    if not dataframes:
        print("[ERROR] No se pudo cargar ningún dataframe válido.")
        return

    df_consolidado = pd.concat(dataframes, ignore_index=True)
    total_recuperados = len(df_consolidado)
    print(f"\n-> Total de registros procesados recuperados: {total_recuperados}")

    # D. DESGLOSE DE VACANTES POR FUENTE EN TERMINAL
    conteo_fuentes_dict = {}
    print("\n--------------------------------------------------")
    print("DESGLOSE DE VACANTES PROCESADAS POR FUENTE:")
    print("--------------------------------------------------")
    if "source" in df_consolidado.columns:
        conteo_fuentes = df_consolidado["source"].value_counts()
        for fuente, cantidad in conteo_fuentes.items():
            print(f"  • {fuente:<15}: {cantidad:>6} vacantes")
            conteo_fuentes_dict[fuente] = int(cantidad)
    else:
        print("  [ADVERTENCIA] Columna 'source' no encontrada para realizar el desglose.")
    print("--------------------------------------------------")

    # E. FILTRAR VACANTES "SIN COINCIDENCIAS"
    filtro_sc = (
        df_consolidado["rol"].isna() |
        df_consolidado["puesto"].isna() |
        (df_consolidado["rol"].astype(str).str.strip().str.lower() == "sin coincidencias") |
        (df_consolidado["puesto"].astype(str).str.strip().str.lower() == "sin coincidencias")
    )
    descartadas_sc_count = int(filtro_sc.sum())
    df_clean = df_consolidado[~filtro_sc].copy()

    if descartadas_sc_count > 0:
        print(f"\n[FILTRO SC] Se excluyeron {descartadas_sc_count} vacantes con 'sin coincidencias'.")
        print(f"            Registros aptos: {len(df_clean)}")
    else:
        print("\n[FILTRO SC] 0 vacantes con 'sin coincidencias' encontradas. Registros aptos: 100%")

    # F. ESTANDARIZACIÓN DE FORMATOS Y CAMPOS
    # 1. exclusividad: Estandarizar 'si' -> 'sí' (con tilde)
    df_clean["exclusividad"] = df_clean["exclusividad"].astype(str).str.strip().str.lower()
    df_clean["exclusividad"] = df_clean["exclusividad"].replace({"si": "sí", "sí": "sí", "no": "no"})

    # 2. annual_salary: Redondear a entero (int) sin decimales para corregir interpretación en Power BI
    df_clean["annual_salary"] = df_clean["annual_salary"].astype(float).round().astype(int)

    # 3. salary_currency: Estandarizar 'MXN'
    df_clean["salary_currency"] = "MXN"

    # G. CÁLCULO DE OUTLIERS POR PUESTO (IQR)
    df_evaluado_outliers, puestos_limites = calcular_outliers_iqr_por_puesto(df_clean)
    num_outliers = int((df_evaluado_outliers["outlier"] == "sí").sum())

    print(f"\n[OUTLIERS IQR] Detección finalizada:")
    print(f"     • Vacantes evaluadas                   : {len(df_evaluado_outliers):>6}")
    print(f"     • Outliers identificados (outlier='sí'): {num_outliers:>6}")
    print(f"     • Vacantes limpias finales (outlier='no'): {len(df_evaluado_outliers) - num_outliers:>6}")

    # H. FILTRAR OUTLIERS PARA DATASETS FINALES
    df_final_sin_outliers = df_evaluado_outliers[df_evaluado_outliers["outlier"] == "no"].copy()

    # I. ASEGURAR CARPETAS DE DESTINO
    os.makedirs(FINAL_DIR, exist_ok=True)
    os.makedirs(RESULTADOS_DIR, exist_ok=True)

    # J. GENERAR main_dataset.csv (13 columnas oficiales, sin outliers)
    cols_main_existentes = [c for c in MAIN_COLUMNS if c in df_final_sin_outliers.columns]
    df_main = df_final_sin_outliers[cols_main_existentes].copy()
    df_main["annual_salary"] = df_main["annual_salary"].astype(float).round().astype(int)

    main_path = os.path.join(FINAL_DIR, "main_dataset.csv")
    df_main.to_csv(main_path, index=False, encoding="utf-8-sig")
    print(f"\n[OK] main_dataset.csv generado exitosamente ({len(df_main)} filas, sin outliers)")
    print(f"     Ubicación: {main_path}")

    # K. GENERAR aux_dataset.csv (Desanidado / 1 término por fila, sin outliers)
    cols_aux_existentes = [c for c in AUX_COLUMNS if c in df_final_sin_outliers.columns]
    df_aux = df_final_sin_outliers[cols_aux_existentes].copy()

    vacantes_unicas_ia = 0
    filas_desanidadas = 0

    if "ia_terms" in df_aux.columns:
        df_aux = df_aux[df_aux["ia_terms"].notna() & (df_aux["ia_terms"].astype(str).str.strip() != "")].copy()
        vacantes_unicas_ia = len(df_aux)

        # Desanidar términos por coma
        df_aux["ia_terms"] = df_aux["ia_terms"].astype(str).str.split(",")
        df_aux = df_aux.explode("ia_terms")
        df_aux["ia_terms"] = df_aux["ia_terms"].str.strip()
        df_aux = df_aux[df_aux["ia_terms"] != ""]
        filas_desanidadas = len(df_aux)

    aux_path = os.path.join(FINAL_DIR, "aux_dataset.csv")
    df_aux.to_csv(aux_path, index=False, encoding="utf-8-sig")
    print(f"\n[OK] aux_dataset.csv generado exitosamente (Desanidado / 1 término por fila)")
    print(f"     • Vacantes únicas con IA (filas base)     : {vacantes_unicas_ia:>6}")
    print(f"     • Términos individuales (filas divididas) : {filas_desanidadas:>6}")
    print(f"     Ubicación: {aux_path}")

    # L. GENERAR resultados/metricas.json VIA METRICAS.PY
    reporte_metricas = consolidar_reporte_metricas_json(
        df_raw_consolidado=df_consolidado,
        df_clean_all=df_evaluado_outliers,
        df_clean_no_outliers=df_final_sin_outliers,
        conteo_fuentes=conteo_fuentes_dict
    )

    json_path = os.path.join(RESULTADOS_DIR, "metricas.json")
    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(reporte_metricas, f, ensure_ascii=False, indent=2)

    print(f"\n[OK] metricas.json generado exitosamente en carpeta resultados/")
    print(f"     Ubicación: {json_path}")
    print("=" * 65)


if __name__ == "__main__":
    consolidar_datasets()
