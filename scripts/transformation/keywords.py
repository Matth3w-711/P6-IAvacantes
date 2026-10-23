import re

# ==============================================================================
# MÓDULO CENTRALIZADO DE PALABRAS CLAVE Y FILTROS (keywords.py - v3)
# ==============================================================================
# Este módulo consolida TODOS los términos formales de Data Science, Machine Learning
# e Inteligencia Artificial junto con los términos coloquiales, comerciales y
# modelos generativos de IA, así como la Lista Negra y Lista Blanca ampliadas.
# ==============================================================================

# ------------------------------------------------------------------------------
# 1. PALABRAS CLAVE DE INTELIGENCIA ARTIFICIAL Y CIENCIA DE DATOS (IA_KEYWORDS)
# ------------------------------------------------------------------------------
IA_KEYWORDS = [
    # Conceptos Generales y Subcampos Tradicionales
    "inteligencia artificial", "artificial intelligence", "machine learning",
    "deep learning", "aprendizaje automatico", "aprendizajes automaticos",
    "redes neuronales", "neural networks", "data science", "ciencia de datos",
    "generative ai", "genai", "ia generativa", "prompt engineering", "prompts",
    "rag", "retrieval augmented generation", "vision por computadora", "computer vision",
    "procesamiento de lenguaje natural", "natural language processing",

    # Acrónimos y Siglas
    "ia", "ai", "llm", "llms", "gpt", "nlp", "pln", "cv",

    # Herramientas y Modelos de IA Populares / Coloquiales / Comerciales
    "chatgpt", "chat gpt", "gpt-4", "gpt4", "gpt-3.5", "gpt-4o",
    "gemini", "notebooklm", "claude", "copilot", "github copilot",
    "midjourney", "dall-e", "dalle", "stable diffusion", "perplexity",
    "whisper", "sora", "mistral", "llama", "llama2", "llama3", "ollama",

    # Empresas, Ecosistemas, Frameworks y Librerías de IA / ML / DS
    "openai", "anthropic", "langchain", "llamaindex", "llama-index",
    "huggingface", "hugging face", "tensorflow", "pytorch", "keras",
    "scikit-learn", "sklearn", "pandas", "numpy", "scipy", "xgboost",
    "lightgbm", "spacy", "nltk", "opencv", "mlflow", "kubeflow"
]

# ------------------------------------------------------------------------------
# 2. CAPA 1: LISTA NEGRA DE PUESTOS NO TECNOLÓGICOS (TITULO_BLACKLIST)
# Excluye vacantes operativas, administrativas, comerciales o de otros sectores.
# ------------------------------------------------------------------------------
TITULO_BLACKLIST = [
    # Ventas, Comercio, Asesoría Comercial y Atención Presencial
    r"\bventas?\b", r"\bvendedor\w*\b", r"\bpromotor\w*\b", r"\bcambaceo\b",
    r"\btelemarketing\b", r"\bcall center\b", r"\bcomercial\b", r"\bstore\b",
    r"\btienda\b", r"\bcounter\b", r"\bsears\b", r"\bretail\b", r"\bmonitoreo\b",
    r"\basesor\w*\b", r"\bpricing\b", r"\bstrategic accounts\b", r"\bsubscriptions\b",

    # Logística Operativa, Transporte, Reparto y Flotillas
    r"\brepartidor\w*\b", r"\bchofer\w*\b", r"\bchoferes\b", r"\bmensajero\w*\b",
    r"\bflotilla\b", r"\bdriver\b", r"\bdelivery\b", r"\brider\b", r"\bpaqueteria\b",
    r"\bpaquetería\b", r"\bgasolina\b", r"\bruta\b",

    # Almacén, Operaciones Manuales, Planta, Producción y Mantenimiento Mecánico
    r"\balmacen\w*\b", r"\balmacén\w*\b", r"\bmontacarguista\w*\b", r"\bempacador\w*\b",
    r"\bsurtidor\w*\b", r"\bcarga\b", r"\bdescarga\b", r"\bcedis\b", r"\bpasillero\b",
    r"\boperador\w*\b", r"\boperadores\b", r"\bmecanico\w*\b", r"\bmecánico\w*\b",
    r"\bayudante\w*\b", r"\bauxiliar de almacen\w*\b", r"\bproduccion\b", r"\bproducción\b",
    r"\bcalidad\b", r"\bfacilities\b", r"\bestimaciones\b", r"\blimpieza\b",
    r"\bmaster planner\b", r"\bdibujante\b", r"\bmina\b", r"\bsubterranea\b", r"\bsubterránea\b",

    # Administración Tradicional, Finanzas, Contabilidad, Nómina y Legal
    r"\bcontador\w*\b", r"\bcontabilidad\b", r"\btesoreria\b", r"\btesorería\b",
    r"\bauditor\w*\b", r"\bcaja\b", r"\bcajero\w*\b", r"\bcajera\w*\b",
    r"\brecursos humanos\b", r"\brr hh\b", r"\brrhh\b", r"\bcompras\b", r"\bcomprador\w*\b",
    r"\bpayroll\b", r"\baccounts payable\b", r"\blegal\b",

    # Servicios de Salud, Limpieza, Seguridad y General
    r"\benfermero\w*\b", r"\bmedico\w*\b", r"\bmédico\w*\b", r"\bguardia\b",
    r"\bcamarista\b", r"\bmesero\w*\b", r"\bcocinero\w*\b", r"\bestilista\b",
    r"\bcardiologo\w*\b", r"\bcardiólogo\w*\b", r"\bhealthcare\b", r"\bmedical\b",
    r"\bcoach\b", r"\bcommunications\b", r"\bcomunicaciones\b",

    # Oficios, Contenido y Medios
    r"\bartes graficas\b", r"\bartes gráficas\b", r"\bguillotinista\b", r"\bcarpintero\b",
    r"\bvoice contributor\b", r"\bsession director\b"
]

# ------------------------------------------------------------------------------
# 3. CAPA 2: LISTA BLANCA DE PUESTOS TECNOLÓGICOS (TITULO_WHITELIST)
# Incluye roles técnicos, desarrollo, datos, infraestructura, soporte y plataformas.
# ------------------------------------------------------------------------------
TITULO_WHITELIST = [
    # Desarrollo de Software y Programación
    r"\bdeveloper[s]?\b", r"\bdesarrollador\w*\b", r"\bengineer[s]?\b", r"\bingeniero\w*\b",
    r"\bingenieria\b", r"\bingeniería\b", r"\bsoftware\b", r"\bprogrammer[s]?\b",
    r"\bprogramador\w*\b", r"\bcoder[s]?\b", r"\bcoding\b", r"\bcode\b",
    r"\bfrontend\b", r"\bfront-end\b", r"\bbackend\b", r"\bback-end\b",
    r"\bfullstack\b", r"\bfull-stack\b", r"\bweb\b", r"\bmobile\b", r"\bmovil\b", r"\bmóvil\b",
    r"\barchitect[s]?\b", r"\barquitecto\w*\b", r"\bengineering\b", r"\bengr\b", r"\bsdet\b",
    r"\bapplication[s]?\b", r"\baplicacion\w*\b", r"\baplicación\w*\b",

    # Datos, Analítica, Business Intelligence e IA
    r"\bdata\b", r"\bdatos\b", r"\banalyst[s]?\b", r"\banalista\w*\b",
    r"\bbi\b", r"\bbusiness intelligence\b", r"\bai\b", r"\bia\b",
    r"\bmachine learning\b", r"\bdeep learning\b", r"\bapis?\b",

    # Infraestructura, Cloud, Redes y Ciberseguridad
    r"\bcloud\b", r"\bdevops\b", r"\bsre\b", r"\bsysadmin\b", r"\bsystem administrator\b",
    r"\bnetwork\w*\b", r"\bredes\b", r"\bciberseguridad\b", r"\bcybersecurity\b",
    r"\bsecurity\b", r"\bseguridad\b", r"\bdatabase\b", r"\bdba\b", r"\bbase de datos\b",
    r"\bbases de datos\b", r"\binfrastructure\b", r"\binfraestructura\b",
    r"\bplatform[s]?\b", r"\bplataforma\w*\b", r"\bserver[s]?\b", r"\bservidor\w*\b",

    # Calidad (QA), Soporte, Automatización y Telecomunicaciones
    r"\bqa\b", r"\btesting\b", r"\btester[s]?\b", r"\bautomation\b", r"\bsupport\b",
    r"\bsoporte\b", r"\bdesktop support\b", r"\bhelpdesk\b", r"\bhelp desk\b",
    r"\btelecom\b", r"\btelecomunicaciones\b",

    # Títulos Generales de TI, Gestión Tecnológica y Producto
    r"\btech\b", r"\btechnical\b", r"\btecnico\w*\b", r"\btécnico\w*\b",
    r"\btechnology\b", r"\btecnologia\b", r"\btecnología\b", r"\bsistemas\b",
    r"\bsistema\b", r"\bit\b", r"\bti\b", r"\bscrum\b", r"\bagile\b",
    r"\bproduct owner\b", r"\bproduct manager\b", r"\bpmo\b", r"\bux\b", r"\bui\b", r"\bux/ui\b",
    r"\bdigital\b", r"\bproduct\b", r"\bproducto\b", r"\bdocumentation\b", r"\bdocumentacion\b", r"\bdocumentación\b",

    # ERPs, CRMs, Plataformas y Herramientas Especializadas
    r"\bsap\b", r"\bsalesforce\b", r"\boracle\b", r"\berp\b", r"\bcrm\b", r"\bmurex\b",
    r"\bsharepoint\b", r"\bcyberark\b", r"\biam\b", r"\bpam\b", r"\bmainframe\b",
    r"\bshopify\b", r"\bnet suite\b", r"\bnetsuite\b"
]

# ------------------------------------------------------------------------------
# 4. FUNCIONES AUXILIARES REUTILIZABLES
# ------------------------------------------------------------------------------
def es_puesto_ti(titulo):
    """
    Valida si el título de la vacante corresponde al sector tecnológico.
    Aplica la doble capa: Lista Negra (exclusión) y Lista Blanca (inclusión).
    """
    if not titulo:
        return False
        
    titulo_lc = str(titulo).lower()
    
    # Capa 1: Si coincide con la Lista Negra, se descarta inmediatamente
    for pat in TITULO_BLACKLIST:
        if re.search(pat, titulo_lc):
            return False
            
    # Capa 2: Si coincide con la Lista Blanca, se conserva
    for pat in TITULO_WHITELIST:
        if re.search(pat, titulo_lc):
            return True
            
    return False


def detectar_terminos_ia(texto):
    """
    Escanea el texto (título + descripción) buscando palabras clave de IA.
    Retorna la tupla (ia_status, ia_terms) con el estatus ('si'/'no') y los términos encontrados.
    """
    if not texto:
        return "no", ""
        
    texto_lc = str(texto).lower()
    encontrados = []
    
    for kw in IA_KEYWORDS:
        # Búsqueda por palabra completa
        if re.search(r"\b" + re.escape(kw) + r"\b", texto_lc):
            encontrados.append(kw)
            
    if encontrados:
        return "si", ", ".join(encontrados)
    else:
        return "no", ""
