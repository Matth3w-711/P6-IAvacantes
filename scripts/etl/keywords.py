import os
import sys
import re
import unicodedata

# ==============================================================================
# MÓDULO CENTRALIZADO DE PALABRAS CLAVE Y FILTROS DEL SECTOR TECNOLÓGICO (keywords11.py)
# ==============================================================================

WHITELIST_KEYWORDS = {
    # 1. VALIDO: Términos amplios y acortaciones para extracción en APIs y admisión
    "VALIDO": [
        'desarrollador', 'developer', 'dev', 'software', 'soft', 'sw', 'sistemas', 'sistema',
        'sys', 'system', 'systems', 'programador', 'programmer', 'prog', 'ingeniero',
        'engineer', 'eng', 'engr', 'ing', 'tecnologia', 'technology', 'tech', 'datos', 'data',
        'it', 'ti', 'informática', 'informatic', 'computación', 'computing', 'cloud',
        'nube', 'ciberseguridad', 'cybersecurity', 'sec', 'security', 'seguridad',
        'telecom', 'telecomunicaciones', 'redes', 'red', 'net', 'network', 'networks',
        'inteligencia artificial', 'artificial intelligence', 'ia', 'ai', 'machine learning',
        'ml', 'llm', 'genai', 'deep learning', 'dl', 'base de datos', 'bases de datos',
        'database', 'db', 'dba', 'qa', 'quality analyst', 'software quality & issue convergence', '2033 software quality', 'analista de pruebas', 'testing', 'tester', 'automation', 'ops',
        'devops', 'sre', 'bi', 'business intelligence', 'web', 'app', 'mobile',
        'movil', 'móvil', 'ui', 'ux', 'ux/ui', 'backend', 'frontend', 'fullstack',
        'arquitecto', 'architect', 'analista', 'analyst', 'soporte', 'support',
        'python', 'java', 'sql', 'javascript', 'aws', 'azure', 'docker', 'openai', 'gpt', 'pytorch',
        'python', 'java', 'sql', 'javascript', 'aws', 'azure', 'docker', 'openai', 'gpt', 'pytorch'
    ],

    # 2. ROL: Mapeo de [rol] -> [puesto general] (Canónico en Español) -> 'variantes'
    "ROL": {
        "Datos": {
            "Ingeniero de Datos": [
            'data engineering', 'practicante de ingeniería de datos', 'practicante de datos', 'plataforma de datos',
                'data engineer', 'ingeniero de datos', 'etl developer', 'desarrollador etl',
                'big data engineer', 'ingeniero de big data', 'data pipeline engineer',
                'data warehouse engineer', 'sql developer', 'desarrollador sql',
                'analytics engineer', 'ingeniero de analitica', 'ingeniero de analítica',
                'data engineering specialist', 'data integration engineer', 'data dev', 'it data & analytics engineering', 'ingeniero/a de datos y analytics', 'ingeniero de analytics', 'databricks engineer', 'arquitecto databricks', 'databricks architect', 'data product engineer', 'data platform engineer', 'ingeniero de plataforma de datos', 'dataops', 'dataops engineer', 'operaciones de datos'
            ],
            "Analista de Datos": [
            'generative ai analyst', 'ai analyst', 'data specialist',
                'data analyst', 'analista de datos', 'data consultant', 'senior data consultant', 'data analytics analyst',
                'big data analyst', 'analista de big data', 'data governance analyst',
                'analista de gobierno de datos', 'analista de información', 'data reporting analyst',
                'analista de datos e informacion', 'analista sr. de bi', 'analista de business intelligence', 'business intelligence specialist', 'data insights analyst', 'data quality & insights analyst', 'especialista martech y data analytics', 'especialista de datos bi', 'especialista de datos', 'global payments data optimization analyst', 'operations data management analyst', 'supply chain systems & analytics leader', 'analista customer insights', 'data analysis and systems', 'analista bi', 'analista de data', 'especialista en datos y machine learning', 'technical coordinator, data creators', 'datos ibm i series'
            ],
            "Científico de Datos": [
                'data scientist', 'cientifico de datos', 'científico de datos',
                'machine learning scientist', 'ml scientist', 'lead data scientist',
                'sr data scientist', 'data science specialist', 'ciencia de datos', 'consultor ciencia de datos', 'analista senior de riesgo operacional con ia/ml'
            ],
            "Ingeniero de Machine Learning": [
            'ingeniero machine learning', 'machine learning architect', 'ml architect', 'inteligencia artificial y machine learning', 'machine learning',
                'machine learning engineer', 'ingeniero de machine learning',
                'ml engineer', 'ingeniero ml', 'ml dev', 'ai trainer',
                'computer vision engineer', 'ingeniero de vision por computadora',
                'ingeniero de visión por computadora', 'cv engineer'
            ],
            "Científico de Investigación en IA": [
                'ai research scientist', 'cientifico de investigacion en ia',
                'científico de investigación en ia', 'ai researcher', 'investigador de ia',
                'research engineer ai', 'ai research'
            ],
            "Analista de Business Intelligence": [
            'power bi', 'data/power bi',
                'bi analyst', 'analista de bi', 'business intelligence analyst',
                'analista de inteligencia de negocios', 'bi developer', 'ingeniero de bi', 'desarrollador bi',
                'tableau analyst', 'power bi analyst', 'bi architect', 'arquitecto de bi',
                'business intelligence developer', 'especialista bi'
            ],
            "Arquitecto de Datos": [
            'enterprise data and ai', 'data and ai',
                'data architect', 'arquitecto de datos', 'data modeler', 'data manager', 'modelador de datos',
                'enterprise data architect', 'principal data architect'
            ],
            "Administrador de Bases de Datos": [
                'database administrator', 'administrador de base de datos',
                'administrador de bases de datos', 'dba', 'database engineer',
                'ingeniero de base de datos', 'base de datos', 'bases de datos', 'database'
            ]
        },

        "Software": {
            "Diseñador UX/UI": [
                'diseñador ux/ui', 'disenador ux/ui', 'ux/ui designer', 'ui/ux designer',
                'ux designer', 'ui designer', 'ux researcher', 'ux cx researcher',
                'producto digital ux', 'remote ui/ux designer', 'disenador ux/ui', 'diseñador ux/ui'
            ],
            "Arquitecto de Software": [
            'domain architect', 'director it', 'director de ti', 'software architec',
                'software architect', 'soluciones ti y preventa', 'arquitecto de software', 'it-architect', 'system engineering manager', 'solution architect',
                'arquitecto de soluciones', 'solutions architect', 'technical architect',
                'arquitecto técnico', 'enterprise architect', 'arquitecto empresarial',
                'system architect', 'arquitecto de sistemas', 'presales architect', 'principal java architect', 'architectural design sr analyst', 'remote senior design systems architect', 'senior design systems architect',
                'arquitecto de preventa', 'tech lead', 'architect solution', 'lead architect',
                'ingeniero de preventa', 'preventa ti', 'ingeniero de soluciones'
            ],
            "Desarrollador Backend": [
            'oracle ebs', 'analista funcional oracle', 'oracle fusion', 'zoho', 'consultor crm', 'analista de sap', 'analista sap', 'mulesoft',
                'backend developer', 'desarrollador backend', 'backend engineer',
                'ingeniero backend', 'programador backend', 'backend dev', 'back-end developer',
                'python developer', 'desarrollador python', 'java developer', 'desarrollador java',
                'node developer', 'node.js developer', 'php developer', 'desarrollador php',
                'c# developer', 'desarrollador c#', '.net developer', 'desarrollador .net', '.net / cloud', '.net', 'net / cloud', '.net / cloud', '.net', 'net / cloud', 'ingeniero de apis rest', 'ab initio production support', 'tech consultant: data & automation', 'it specialist,sap',
                'golang developer', 'ruby developer', 'backend', 'back-end', 'analista de apis', 'arquitecto de integraciones', 'enterprise integration engineer', 'it integration engineer', 'senior integration engineer', 'senior digital platforms integration engineer', 'senior sap cpi', 'workato enterprise automation', 'workato integration engineer', 'sap configuration engineer', 'python ai automation', 'liveops (machine learning) engineer', 'remote mexican spanish expert', 'consultor de analytics cloud y python', 'consultor java', '.net / cloud', '.net', 'net / cloud', 'desarrolladores de software', 'desarrollo de software full stack', 'prácticas remotas en desarrollo', 'remote react native & node.js', 'spei software lead', 'forward deployed engineer', 'web master', 'laravel engineer', 'laravel developer', 'desarrollador laravel', 'go developer', 'desarrollador go', 'consultor java', '.net / cloud', '.net', 'net / cloud', 'desarrolladores de software', 'desarrollo de software full stack', 'prácticas remotas en desarrollo', 'remote react native & node.js', 'spei software lead', 'forward deployed engineer', 'web master', 'consultor de implementación java'
            ],
            "Desarrollador Frontend": [
            'front end engineer', 'front-end engineer',
                'frontend developer', 'desarrollador frontend', 'frontend engineer',
                'ingeniero frontend', 'programador frontend', 'frontend dev', 'front-end developer',
                'react developer', 'desarrollador react', 'angular developer', 'desarrollador angular',
                'vue developer', 'desarrollador vue', 'javascript developer', 'desarrollador javascript',
                'typescript developer', 'desarrollador typescript', 'frontend', 'front-end'
            ],
            "Desarrollador Full Stack": [
            'full stack python', 'full stack php', 'despliegue y operaciones de software',
                'fullstack developer', 'full stack web engineer', 'desarrollador fullstack', 'full stack developer',
                'desarrollador full stack', 'fullstack engineer', 'ingeniero fullstack',
                'full stack engineer', 'ingeniero full stack', 'programador fullstack',
                'fullstack dev', 'fullstack', 'full-stack', 'fullstack engineer', 'full stack engineer', 'python/react', 'laravel & react', 'full-stack engineer'
            ],
            "Desarrollador Móvil": [
                'mobile developer', 'desarrollador movil', 'desarrollador móvil',
                'ios developer', 'desarrollador ios', 'android developer', 'desarrollador android',
                'flutter developer', 'react native developer', 'mobile engineer',
                'ingeniero movil', 'ingeniero móvil', 'mobile dev'
            ],
            "Desarrollador Web": [
                'web developer', 'desarrollador web', 'programador web', 'web designer',
                'diseñador web', 'wordpress developer', 'desarrollador wordpress', 'webmaster'
            ],
            "Ingeniero de Software": [
            'software development engineer', 'sdk engineer', 'sdk developer', 'community engineer', 'software engineering manager', 'implementation engineer', 'solution engineer', 'software business track', 'gtm engineer', 'founding gtm engineer', 'go-to-market engineer', 'software business', 'applikations-entwickler', 'applikationsentwickler', 'product builder', 'solutions engineer', 'sde', 'systems builder', 'ai product engineer', 'product engineer', 'adobe experience platform', 'aep engineer', 'proyectos de implementación', 'desarrollo de software', 'líder técnico de desarrollo', 'lider tecnico de desarrollo', 'technical lead', 'software atm', 'implementación de software', 'implementacion de software',
                'software engineer', 'ingeniero de software', 'software developer',
                'desarrollador de software', 'programador de software', 'developer',
                'desarrollador', 'programmer', 'programador', 'coder', 'coding', 'code',
                'application developer', 'desarrollador de aplicaciones', 'dev',
                'software dev', 'sw engineer', 'swe', 'software quality engineer', 'founding engineer', 'staff engineer', 'principal engineer', 'lead engineer', 'senior computer engineer', 'typescript engineer'
            ],
            "Desarrollador de Sistemas Embebidos": [
                'embedded systems engineer', 'ingeniero de sistemas embebidos', 'embedded',
                'firmware engineer', 'ingeniero de firmware', 'embedded developer', 'embedded dev',
                'desarrollador embebido', 'embedded engineer', 'embedded Systems', 'Embedded Systems'
            ],
            "Ingeniero de Pruebas y QA": [
                'qa engineer', 'ingeniero de qa', 'qa analyst', 'analista de qa',
                'software tester', 'probador de software', 'sdet',
                'software development engineer in test', 'software engineer in test',
                'automation engineer', 'ingeniero de automatizacion', 'ingeniero de automatización',
                'qa automation engineer', 'qa lead', 'tester', 'testing', 'qa', 'quality analyst', 'software quality & issue convergence', '2033 software quality', 'analista de pruebas', 'test engineer', 'functional test engineer', 'ingeniero de pruebas', 'probador de software', 'qa automation', 'automation engineer', 'ingeniero en automatización', 'automatizaciones + ai', 'ingeniero de automatización', 'quality & issue convergence', 'quality engineer',
                'test engineer', 'functional test engineer', 'ingeniero en automatización', 'automatizaciones + ai',
                'ingeniero automatización', 'ingeniero en automatizacion', 'ingeniero automatizacion'
            ],
            "Ingeniero de Prompts": [
                'prompt engineer', 'ingeniero de prompts', 'especialista en prompts',
                'prompt specialist'
            ],
            "Ingeniero NLP y LLM": [
                'nlp engineer', 'ingeniero de nlp', 'llm engineer', 'ingeniero de llm',
                'llm developer', 'desarrollador de llm', 'rag engineer', 'ingeniero de rag', 'genai engineer', 'copilot engineer', 'ai context engineer', 'ai developer', 'desarrollador de ia', 'cloud ai & automation engineering lead', 'ai agent engineer', 'llm - gen ai engineers', 'ingeniero/a de ia', 'hands-on ai security lead', 'ai-driven training', 'ai engineer', 'ingeniero de ia', 'ingeniero en ia', 'ai retrieval', 'retrieval engineer', 'analista soluciones ia', 'analista de ia', 'ai support engineer',
                'natural language processing engineer',
                'ingeniero de procesamiento de lenguaje natural',
                'genai engineer', 'ia engineer', 'ai engineer', 'copilot engineer',
                'ai context engineer', 'ai developer', 'desarrollador de ia', 'cloud ai & automation engineering lead', 'ai agent engineer', 'llm - gen ai engineers', 'ingeniero/a de ia', 'hands-on ai security lead', 'ai-driven training'
            ]
        },

        "Nube": {
            "Ingeniero Cloud": [
            'ingeniero de plataformas cloud', 'ingeniero de plataformas', 'cloud platform engineer', 'automation specialist',
                'cloud engineer', 'ingeniero cloud', 'ingeniero de la nube',
                'aws engineer', 'azure engineer', 'gcp engineer', 'cloud consultant',
                'consultor cloud', 'cloud administrator', 'administrador cloud',
                'cloud solution architect', 'cloud operations engineer',
                'tier 3 support engineer', 'cloud ops', 'operaciones en la nube',
                'ingeniero de operaciones en la nube'
            ],
            "Ingeniero DevOps": [
                'devops engineer', 'ingeniero devops', 'devops specialist',
                'devsecops engineer', 'devops lead', 'devops'
            ],
            "Ingeniero de Confiabilidad (SRE)": [
                'site reliability engineer', 'sre', 'ingeniero de confiabilidad'
            ],
            "Arquitecto Cloud": [
                'cloud architect', 'infrastructure & security lead', 'arquitecto cloud', 'arquitecto de la nube',
                'paas engineer', 'aws architect', 'azure architect', 'gcp architect', 'especialista servicios de ti en la nube sr', 'especialista en azure cloud', 'senior observability engineer', 'senior it engineer', 'supervisor sysops cloud'
            ],
            "Ingeniero de Plataforma": [
                'platform engineer', 'ingeniero de plataforma'
            ],
            "Administrador de Sistemas": [
            'it operations specialist', 'technical support engineer', 'head of support', 'head of global support', 'it associate', 'product support representative', 'product support', 'it service desk agent', 'microsoft 365 engineer', 'microsoft 365 project engineer', 'microsoft 365', 'm365 engineer', 'service desk agent', 'it service', 'soporte a usuarios ti', 'administrador erp', 'sap b1', 'onsite support manager', 'soporte e implementación erp', 'implementación erp', 'software support expert', 'analista service desk', 'sase', 'sse', 'asistente it', 'becario de ti', 'auxiliar de sistemas', 'soporte en sitio', 'soporte e infraestructura', 'ingeniero soporte ti', 'technical support analyst', 'soporte jr', 'operaciones infraestructura ti', 'cableado infra ti', 'infraestructura it', 'infraestructura de ti', 'system administrator', 'web hosting', 'soporte web hosting', 'gerente de it', 'lider de proyectos jr ti', 'pm project ti', 'líder de proyecto jr ti',
                'systems administrator', 'administrador de sistemas', 'sysadmin',
                'infrastructure engineer', 'ingeniero de infraestructura',
                'systems engineer', 'ingeniero de sistemas', 'administrador de servidores',
                'server admin', 'especialista de soporte ti', 'senior it specialist', 'business systems and automation', 'ingeniero de aplicaciones', 'ingeniero it', 'ingeniero de soporte', 'ingeniero de servicios msp', 'ingeniero de tecnología', 'ingeniero de tecnologia', 'líder de entrega de proyectos de infraestructura', 'líder de operaciones e infraestructura', 'microsoft 365 level 3 support', 'application support', 'application support specialist', 'field service engineer', 'hybrid tech support', 'it senior support specialist', 'soporte en accesos', 'soporte en videovigilancia', 'operacion y soporte', 'soporte sistemas', 'servidores', 'server', 'sys admin', 'ingeniero en sistemas', 'ingeniero en sistema', 'ingeniero de sistemas', 'ingeniero de sistema', 'ingeniería en sistemas', 'ingenieria en sistemas', 'ing en sistemas', 'ing. en sistemas', 'ing de sistemas', 'ing. de sistemas', 'analista de sistemas', 'analista en sistemas', 'analista de sistemas sr', 'analista de sistemas jr', 'analista ti sistemas', 'analista de soporte de aplicaciones', 'analista de soporte a aplicaciones', 'soporte a aplicaciones', 'application support analyst', 'app support analyst', 'production support analyst', 'systems analyst', 'system analyst', 'it analyst', 'analista de ti', 'analista de integraciones', 'analista de soporte', 'técnico en sistemas', 'tecnico en sistemas', 'auxiliar tecnico en sistemas', 'msp engineer', 'administrador de nube', 'especialista en soporte ti', 'tecnico de sistemas criticos', 'sistemas y soporte', 'coordinador de ti', 'gerente de proyectos de inteligencia artificial', 'coordinadora del área de informática', 'it support analyst', 'it support specialist', 'ingeniero de soporte ti', 'soporte empresarial ti', 'especialista de soporte a desarrollo', 'administrador aix', 'administrador azure', 'administrador de infraestructura', 'auxiliar en sistemas', 'becario de sistemas', 'director ti', 'gerente de ti', 'it operations lead', 'it operations engineer', 'ingeniero linux', 'ingeniero noc', 'ingeniero ti', 'ingeniero computación', 'soporte a infraestructura', 'supervisor de operaciones de data center', 'técnico it', 'auxiliar tecnico en sistema', 'ingeniero msp', 'implementación de sistemas', 'implementacion de sistemas'
            ],
            "Ingeniero MLOps": [
            'aiops engineer', 'aiops', 'ai operations lead', 'ai operations engineer', 'ingeniero mlops',
                'mlops engineer', 'ingeniero de mlops', 'machine learning ops engineer',
                'ai infrastructure engineer'
            ],
            "Arquitecto de IA": [
            'enterprise agentic automation', 'agentic automation', 'ai lead', 'senior ai lead', 'ai & automation specialist', 'ai automation strategist',
                'ai architect', 'arquitecto de ia', 'arquitecto de inteligencia artificial',
                'ai solutions architect', 'arquitecto de soluciones de ia'
            ]
        },

        "Seguridad": {
            "Analista de Ciberseguridad": [
            'soc n1', 'soc n2', 'trend micro', 'edr siem',
                'cybersecurity analyst', 'analista de ciberseguridad',
                'information security analyst', 'analista de seguridad de la información',
                'security analyst', 'analista de seguridad', 'soc analyst', 'analista de soc',
                'ciberseguridad', 'cybersecurity', 'sec analyst', 'analista de riesgos y vulnerabilidades ti', 'grc analyst', 'hybrid technical pm for security assurance', 'especialista en seguridad ti', 'product support engineer - cloud security', 'senior ai security agent engineer', 'senior enterprise security services consultant', 'ingeniero(a) de seguridad', 'analista soc', 'analista soc n2', 'analista soc tier 2', 'informationssicherheit', 'bsi it-grundschutz', 'especialista arquitectura de seguridad ti', 'especialista junior en seguridad de infraestructura', 'especialista de seguridad de riesgos', 'remote browser security', 'identity engineer', 'iam engineer', 'analista de seguridad', 'ingeniero de seguridad', 'security engineer', 'information security', 'seguridad de la información'
            ],
            "Ingeniero de Ciberseguridad": [
            'application security', 'seguridad de software', 'preventa microsoft security',
                'security engineer', 'ingeniero de seguridad', 'cybersecurity engineer',
                'ingeniero de ciberseguridad', 'application security engineer',
                'app security engineer', 'app security', 'network security engineer',
                'ingeniero de seguridad de red', 'sec engineer'
            ],
            "Pentester y Hacker Ético": [
                'pentester', 'penetration tester', 'probador de penetracion',
                'probador de penetración', 'ethical hacker', 'hacker etico',
                'hacker ético', 'vulnerability assessment analyst'
            ],
            "Arquitecto de Ciberseguridad": [
                'security architect', 'arquitecto de seguridad',
                'cybersecurity architect', 'arquitecto de ciberseguridad'
            ],
            "Especialista IAM y PAM": [
                'iam specialist', 'especialista iam', 'pam specialist',
                'especialista pam', 'identity and access management',
                'gestion de identidades y accesos', 'gestión de identidades y accesos',
                'cyberark consultant', 'consultor cyberark', 'cyberark', 'intune'
            ]
        },

        "Redes": {
            "Ingeniero de Redes": [
                'network engineer', 'ingeniero de redes', 'network administrator',
                'administrador de redes', 'network specialist', 'especialista en redes',
                'analista de redes', 'network analyst', 'network', 'networks', 'redes', 'red',
                'net eng'
            ],
            "Ingeniero de Telecomunicaciones": [
            'contact center', 'genesys', 'avaya', 'n2 contact center', 'cisco webex', 'cpaas',
                'telecom engineer', 'ingeniero de telecomunicaciones',
                'wireless engineer', 'ingeniero de redes inalámbricas',
                '5g engineer', 'ingeniero 5g', 'rf engineer',
                'ingeniero de radiofrecuencia', 'telecomunicaciones', 'telecom'
            ],
            "Arquitecto de Redes": [
                'network architect', 'arquitecto de redes'
            ]
        }
    }
}

# ------------------------------------------------------------------------------
# 2. LISTA NEGRA DE PUESTOS NO TECNOLÓGICOS (BLACKLIST_KEYWORDS)
# ------------------------------------------------------------------------------
BLACKLIST_KEYWORDS = [
    'forecasting analyst',
    'forecasting',
    'market analyst',
    'content reviewer',
    'video annotation',
    'ai content reviewer',
    # Directivos, Gerencias, Jefaturas y Reclutamiento no operativos de TI
    'gerente de sistemas', 'coordinador de sistemas', 'director, software engineering', 'gerente de sistemas it',
    'coordinador sistema', 'coordinación empresarial', 'gerencia de sistemas', 'jefe de sistemas', 'jefe de ti',
    'jefe de tecnología', 'jefe de tecnologia', 'coordinador de ti', 'gerente de aire acondicionado',
    'director de sistemas', 'gerente de proyectos de ti', 'gerente de proyectos ti', 'jefe de infraestructura',
    r'reclutad\w*', 'reclutamiento', 'reclutamiento y selección',
    # Finanzas, Administración, Compras, Licitaciones, Aspel, Facturación, Seguridad Industrial
    'analista de soporte administrativo', 'auxiliar soporte administrativo', 'soporte administrativo',
    'administrativo facturación', 'facturación', 'facturacion', 'sistema aspel', 'mesa de control', 'licitaciones',
    'licitaciones advanced', 'planeación de mantenimiento', 'revenue', 'supplier fsq', 'order management',
    'sales engineer', 'pre-sales', 'preventa ti', 'preventa senior', 'tech sourcing', 'sourcing leader',
    'autorizador bancario', 'analista de transacciones bancarias', 'facturacion electronica', 'facturación electrónica',
    'auxiliares de seguridad', 'auxiliar de seguridad', 'seguridad industrial', 'seguridad patrimonial',
    # Ingenierías No-TI (Mecánica, Drenaje, Industrial, Climatización, Autopistas, Campo, Automotriz, etc.)
    'drenaje', 'manufactura', 'mechanical engineer', 'ingeniero mecánico', 'ingeniero mecatrónico', 'textil',
    'layout engineer', 'pcb layout', 'hbm verification', 'hbm', 'fea engineer', 'adas performance',
    'failure analysis', 'factory transformation', 'substation', 'plc', 'sistema contra incendio',
    'sistemas contra incendio', 'instalaciones eléctricas', 'ingeniero civil', 'supervisor de operacion',
    'autopistas', 'ingeniero de campo', 'mantenimiento industrial', 'climatización', 'climatizacion',
    'aire acondicionado', 'mecánica', 'mecanica', 'procesos industriales', 'diseño mecánico', 'diseno mecanico',
    'hardware engineer', 'digital pdte', 'automotrices', 'automotriz', 'sistema otm', 'otm',
    # Soporte Técnico Operativo y Atención Telefónica/Help Desk
    'customer support', 'customer service', 'customer success', 'atencion al cliente',
    'atención al cliente', 'call center', 'telemarketing', 'client engagement',
    'chat representative', 'help desk representative', 'front of house', r'scooper\w*',
    'soporte tecnico', 'soporte técnico', 'helpdesk', 'help desk', 'desktop support',
    'técnico de soporte', 'tecnico de soporte', 'atención a usuarios',
    # Comerciales, Ventas y Reclutamiento / Talento
    'ventas?', r'vendedor\w*', r'promotor\w*', 'cambaceo', 'comercial', 'store',
    'tienda', 'counter', 'sears', 'retail', 'monitoreo', r'asesor\w*', 'pricing',
    'strategic accounts', 'subscriptions', 'marketing', 'mercadotecnia',
    'product marketing', 'content writing', 'content creator', r'copywriter\w*',
    'social media', 'account executive', 'account manager', 'key account',
    'business development', 'sdr', 'bdr', 'growth', 'recruiter', r'reclutad\w*',
    'talent acquisition', 'recursos humanos', 'rr hh', 'rrhh', 'human resources',
    'people operations', 'people coordinator', 'it recruiter', 'tech recruiter',
    'tech sales', 'vendedor de tecnología',
    # Transporte, Logística y Almacén
    r'repartidor\w*', r'chofer\w*', 'choferes', r'mensajero\w*', 'flotilla', 'driver',
    'delivery', 'rider', 'paqueteria', 'paquetería', 'gasolina', 'ruta', 'transport',
    'warehouse', r'almacen\w*', r'almacén\w*', r'montacarguista\w*', r'empacador\w*',
    r'surtidor\w*', 'carga', 'descarga', 'cedis', 'pasillero', r'operador\w*',
    'operadores', r'mecanico\w*', r'mecánico\w*', r'ayudante\w*', r'auxiliar de almacen\w*',
    # Técnicos de Campo / Oficios Físicos / Ingeniería No-TI
    'tecnicos de campo', 'técnicos de campo', 'instalador de cableado', 'instalador de fibra óptica',
    'instalador de antenas', 'antenista', 'field technician', 'field engineer',
    'electrical', r'eléctric\w*', r'mecatrónic\w*', r'mechatronic\w*', 'plc', 'substation',
    r'civil\w*', 'diseño industrial', 'industrial design', 'autopistas', 'mantenimiento industrial',
    'ingeniero de campo', 'control y automatización', 'control y automatizacion', 'opc production',
    # Administración, Finanzas y Legales (Corporativo Tradicional)
    r'contador\w*', 'contabilidad', 'tesoreria', 'tesorería', r'auditor\w*', 'caja',
    r'cajero\w*', r'cajera\w*', 'compras', r'comprador\w*', 'payroll', 'accounts payable',
    'legal', 'paralegal', 'contracts manager', 'budget associate', 'tax', 'impuestos',
    'cfo', 'controller', 'auxiliar administrativo', 'asistente administrativo',
    # Gobernanza, Ética y Legales no técnicos
    'etica', 'ética', 'ethics', 'ai ethics', 'especialista en etica', 'especialista en ética',
    'ai safety analyst', 'compliance', 'governance', 'gobierno de ia', 'gobierno de datos',
    # Directivos y Alta Dirección
    'cto', 'chief technology officer', 'chief data officer', 'cdo', 'chief information officer',
    'cio', 'vicepresident', 'vicepresidente', 'director de ti', 'director de tecnología',
    'director de tecnologia', 'vp of engineering', 'head of tech',
    # Gestión Tech / Management / Scrum / Product
    'product manager', 'scrum master', 'it pm', 'it project manager', 'project manager',
    'gerente de proyecto', 'gerente de producto', 'product owner', 'agile coach',
    'pmo lead', 'program manager',
    # Salud, Servicios, Hostelería, Educación y Varios
    r'enfermero\w*', r'medico\w*', r'médico\w*', 'guardia', 'camarista', r'mesero\w*',
    r'cocinero\w*', 'estilista', r'cardiologo\w*', r'cardiólogo\w*', 'healthcare',
    'medical', 'radiologist', 'pharmacy', 'coach', 'communications', 'comunicaciones',
    'travel', 'turismo', 'hotel', 'booking', 'appointment setter', r'tutor\w*',
    r'profesor\w*', 'teacher', 'canguro', 'niñera', 'artes graficas', 'artes gráficas',
    'guillotinista', 'carpintero', 'voice contributor', 'session director',
    r'podcast\w*', 'video editor', 'photo editor', 'data entry', 'panelist',
    'produccion', 'producción', 'calidad', 'facilities', 'estimaciones', 'limpieza',
    'master planner', 'dibujante', 'mina', 'subterranea', 'subterránea', 'assembler',
    'manufacturing', 'quarry', 'conserje', 'janitor', 'pedreiro', 'albañil', 'baker',
    'pest control', r'linesperson\w*',
    'analista fiscal', 'analista contable', 'cuentas por pagar', 'egresos',
    'conciliacion', 'conciliación', 'nominas', 'nóminas',
    'bookkeeper', 'accountant', 'ap analyst', 'ar analyst',
    'fp&a', 'fpya', 'financial analyst', 'spei analyst',
    'aml analyst', 'anti-money laundering', 'aclaraciones', 'pagos',
    'facturación', 'facturacion', 'aspel', 'pago de impuestos',
    'cost management analyst', 'e-commerce accounting', 'auditor', 'licitaciones',
    'licitacion', 'sales analyst', 'pre sales analyst', 'customs analyst',
    'exportaciones', 'sourcing analyst', 'category manager', 'procurement',
    'empleabilidad', 'personal y nomina', 'imss', 'infonavit',
    'campaña e incentivos', 'mro sourcing', 'quimico', 'químico',
    'quimica', 'química', 'alimentos', 'transporte',
    'solar', 'fotovoltaico', 'fotovoltaica', 'gastroenterology',
    'pharmaceutical', 'metrologia', 'metrología', 'aires acondicionados',
    'tratamiento de agua', 'sonido', 'impresion', 'impresión',
    'mantenimiento preventivo', 'fsq engineer', 'npi engineer', 'hvac',
    'iso 9001', 'quality system', 'iatf', 'process engineer',
    'tecnico de procesos', 'ingeniero de procesos', 'ingeniero industrial',
    'ingeniero de puesta en marcha', 'mantenimientos', 'emisiones', 'planta interna',
    'panificación', 'panificacion', 'gerente financiero', 'pmo senior',
    'it senior executive', 'capability center general manager', 'gestión documental',
    'gestion documental', 'capturista', 'emergency specialist',
    'onsite support technician', 'service desk analyst', 'bilingual technical support',
    'general manager', 'executive', '^ingeniero$', '^engineer$',
    '^analyst i$', '^lic o ing quimico$', 'microbiología', 'microbiologia',
    'hsms', 'metalmecánica', 'metalmecanica', 'costos y presupuestos',
    'costos unitarios', 'obras hidráulicas', 'obras hidraulicas', 'diseño geométrico',
    'diseño geometrico', 'análisis de falla', 'analisis de falla',
    'inserción publicitaria', 'insercion publicitaria', 'línea de reparación',
    'linea de reparacion', 'proyectista', 'flexibilidad', 'site engineer',
    'cost engineer', 'bim manager', 'safety engineer', 'analista de finanzas',
    'transportation', 'retention forecasting', 'measurement strategy', 'ad ops lead',
    'captura de datos', 'product complexity', 'electronico', 'electrónico',
    'electrónica', 'electronica', 'automatización', 'automatizacion',
    'análisis de fallas', 'analisis de fallas', 'memory cad', 'video control',
    'audio, vídeo', 'operacion de contenidos', 'operación de contenidos',
    'asset management', 'system validation', 'production control analyst',
    'quality projects', 'production services', 'systems senior analyst',
    'strategic partnerships', 'payer industry', 'channel solutions', 'pasante, ingeniero',
    'administración de proyectos', 'administracion de proyectos',
    'analista de planeación', 'analista de planeacion', 'sistema de gestión',
    'sistema de gestion', 'business analyst', 'business support analyst',
    'contra analyst', 'coordinador supervisor', 'sales compensation', 'hris analyst',
    'it business analyst', 'strategy & operations', 'enterprise sales operations',
    'ap senior analyst', 'analyst ccb', 'abl - analistas', 'application analyst i',
    'arquitecto administrador', 'asistente de seguridad', 'engineer i, process',
    'ingeniero de servicio', 'ingeniero de procesos', 'ingeniero en procesos',
    'ingeniero operaciones', 'ingeniero procesos', 'ingeniero residente', 'ingeniero jr',
    'preventa ti', 'sr engineer', 'tÉcnico lÍder', 'técnico líder',
    'tpv', 'terminal punto de venta', 'analista de rh', 'talent sourcer',
    'capacitación y desarrollo', 'controles internos', 'sox', 'viaticos',
    'viáticos', 'qtc analyst', 'channel manager', 'interior stylist',
    'cinematic ai', 'graphic designer', 'instructional designer', 'content specialist',
    'analista seo', 'wfm analyst', 'wfm', 'workforce management', 'customer retention', 'product analyst', 'agroinsumos', 'proyectos y costos', 'infraestructura logística',
    'gestión de transportes', 'topógrafo', 'topografo', 'minería',
    'mineria', 'superintendente', 'trainee ing. industrial', 'recien egresado', 'digital media',
    'recién egresado', 'data rater', 'data collector', 'web browser researcher',
    'ai deployment strategist', 'b2b operations analyst', 'investigacion y desarrollo', 'ingeniero arquitecto',
    'finance analyst', 'ing. industrial', 'ing.industrial', 'people analytics',
    'hr ai', 'inteligencia de mercado', 'planeación estratégica', 'planeacion estrategica',
    'industrial de procesos', 'indusgtrial', 'coordinador de seguridad', 'data creators',
    'casa de bolsa', r'^\s*arquitecto\s*$', 'inventarios', 'servicio al cliente',
    'atención a clientes', 'atencion a clientes', 'hidrosanitarios', 'instalaciones especiales',
    'sales business manager', 'naves industriales', 'analista de producto', 'digital administrtsivo',
    'administrtivo', 'administrativo it',
    '^\\s*analista\\s*$'
    # Nuevas adiciones para Arbeitnow y vacantes generales no-TI
    'people ops', 'recruitment', 'supply chain', 'management & technology consultant',
    'thermal solutions', 'thermal engineer', 'supplier performance', 'customer ops',
    'complaints analyst', 'client value partner', 'process intelligence',
    'integrity engineer', 'people ops analyst', 'benefits', 'value engineer', 'b2c support',
]

# ------------------------------------------------------------------------------
# 3. PALABRAS CLAVE DE INTELIGENCIA ARTIFICIAL Y EXCLUSIVIDAD (IA_KEYWORDS)
# ------------------------------------------------------------------------------
IA_KEYWORDS = {
    # 3.1 GENERAL: Términos, conceptos, modelos y librerías de IA para determinar ia_status e ia_terms
    "GENERAL": [
        'inteligencia artificial', 'artificial intelligence', 'machine learning',
        'deep learning', 'aprendizaje automatico', 'aprendizajes automaticos',
        'redes neuronales', 'neural networks', 'data science', 'ciencia de datos',
        'generative ai', 'genai', 'ia generativa', 'prompt engineering', 'prompts', 'rag',
        'retrieval augmented generation', 'vision por computadora', 'computer vision',
        'procesamiento de lenguaje natural', 'natural language processing', 'ia', 'ai',
        'llm', 'llms', 'gpt', 'nlp', 'pln', 'cv', 'chatgpt', 'chat gpt', 'gpt-4', 'gpt4',
        'gpt-3.5', 'gpt-4o', 'gemini', 'notebooklm', 'claude', 'copilot', 'github copilot',
        'midjourney', 'dall-e', 'dalle', 'stable diffusion', 'perplexity', 'whisper', 'sora',
        'mistral', 'llama', 'llama2', 'llama3', 'ollama', 'openai', 'anthropic', 'langchain',
        'llamaindex', 'llama-index', 'huggingface', 'hugging face', 'tensorflow', 'pytorch',
        'keras', 'scikit-learn', 'sklearn', 'pandas', 'numpy', 'scipy', 'xgboost',
        'lightgbm', 'spacy', 'nltk', 'opencv', 'mlflow', 'kubeflow', 'transformers',
        'fine-tuning', 'reinforcement learning', 'rlhf', 'diffusion models', 'vector database',
        'pinecone', 'chromadb', 'weaviate', 'qdrant'
    ],

    # 3.2 EXCLUSIVO_IA: Lista PLANA de los nombres de [puesto general] canónicos que son exclusivos de IA.
    # ¡NO CONTIENE VARIANTES! Sirve exclusivamente para evaluar si exclusividad == 'si' o 'no'.
    "EXCLUSIVO_IA": [
        "Ingeniero de Prompts",
        "Ingeniero NLP y LLM",
        "Científico de Investigación en IA",
        "Ingeniero MLOps",
        "Arquitecto de IA"
    ]
}

# ==============================================================================
# FUNCIONES AUXILIARES Y SANEAMIENTO DE TEXTO
# ==============================================================================

def limpiar_texto_unicode(texto: str) -> str:
    """
    Sanea caracteres Unicode invisibles (Line Separator, Paragraph Separator, espacios de no separación).
    Usa secuencias de escape explícitas para evitar alertas de 'Unusual Line Terminators'.
    """
    if not texto:
        return ""
    if not isinstance(texto, str):
        texto = str(texto)
    texto = unicodedata.normalize("NFKC", texto)
    texto = re.sub(r"[\u2028\u2029\u00a0\u200b\u200c\u200d\ufeff]", " ", texto)
    texto = texto.replace("“", '"').replace("”", '"').replace("’", "'").replace("‘", "'")
    texto = texto.replace("–", "-").replace("—", "-")
    texto = re.sub(r"<[^>]+>", " ", texto)
    return re.sub(r"\s+", " ", texto).strip()


def es_puesto_ti(titulo: str) -> bool:
    """
    Valida si el título de una vacante corresponde al sector tecnológico.
    Capa 1: Si coincide con la Lista Negra (BLACKLIST_KEYWORDS) -> Retorna False.
    Capa 2: Si coincide con cualquiera de los términos de Whitelist -> Retorna True.
    """
    if not titulo:
        return False
        
    titulo_lc = limpiar_texto_unicode(str(titulo)).lower()
    
    # Capa 1: Filtro de Exclusión (Blacklist)
    for pat in BLACKLIST_KEYWORDS:
        patron = r"\b" + pat + r"\b"
        if re.search(patron, titulo_lc):
            return False
            
    # Capa 2: Filtro de Inclusión (Whitelist - VALIDO)
    for kw in WHITELIST_KEYWORDS["VALIDO"]:
        patron = r"\b" + re.escape(kw) + r"\b"
        if re.search(patron, titulo_lc):
            return True

    # Capa 2: Filtro de Inclusión (Whitelist - ROL)
    for rol_nombre, puestos_dict in WHITELIST_KEYWORDS["ROL"].items():
        for puesto_canon, variantes in puestos_dict.items():
            for kw in variantes:
                patron = r"\b" + re.escape(kw) + r"\b"
                if re.search(patron, titulo_lc):
                    return True
                
    return False


def detectar_rol_y_puesto(titulo: str, texto_completo: str = "") -> tuple[str, str]:
    """
    Analiza una vacante y determina su [rol] y [puesto general] estandarizado en español.
    Retorna la tupla: (rol, puesto_estandarizado) e.g. ("Software", "Desarrollador Backend")
    """
    texto_eval = limpiar_texto_unicode(str(titulo) + " " + str(texto_completo)).lower()
    
    # 1. Evaluar sublistas de ROL (Mapea a [puesto general] estandarizado)
    for rol_nombre, puestos_dict in WHITELIST_KEYWORDS["ROL"].items():
        for puesto_canon, variantes in puestos_dict.items():
            for kw in variantes:
                patron = r"\b" + re.escape(kw) + r"\b"
                if re.search(patron, texto_eval):
                    return (rol_nombre, puesto_canon)

    # 2. Si no empareja con un puesto específico pero pasó filtro de TI
    return ("sin coincidencias", "sin coincidencias")


def evaluar_exclusividad_ia(titulo: str, texto_completo: str = "", puesto_detectado: str = "") -> tuple[str, str, str]:
    """
    Analiza la vacante y retorna: (ia_status, exclusividad, ia_terms)
    - ia_status: 'sí' si encuentra términos de IA_KEYWORDS['GENERAL']
    - exclusividad: 'si' únicamente si puesto_detectado pertenece a IA_KEYWORDS['EXCLUSIVO_IA']
    - ia_terms: Términos de IA encontrados separados por comas
    """
    texto_eval = limpiar_texto_unicode(str(titulo) + " " + str(texto_completo)).lower()
    encontrados = []
    
    for kw in IA_KEYWORDS["GENERAL"]:
        patron = r"\b" + re.escape(kw) + r"\b"
        if re.search(patron, texto_eval):
            encontrados.append(kw)
            
    ia_status = "sí" if encontrados else "no"
    ia_terms = ", ".join(encontrados) if encontrados else ""
    
    # Exclusividad se determina ÚNICAMENTE comparando si el puesto_detectado está en EXCLUSIVO_IA
    exclusividad = "si" if puesto_detectado in IA_KEYWORDS["EXCLUSIVO_IA"] else "no"
    
    return (ia_status, exclusividad, ia_terms)


def obtener_terminos_extraccion(prioridad: str = "ALL", rol: str = "") -> list[str]:
    """
    Función helper para scripts de extracción en APIs.
    Garantiza la secuencia estricta jerárquica de búsqueda:
    1. VALIDO (Términos macro de alta densidad)
    2. ROL (Variantes específicas agrupadas por roles)
    3. GENERAL (Términos y herramientas de IA de IA_KEYWORDS['GENERAL'])
    
    Sin duplicados, manteniendo el orden de prioridad para consumir cuotas de API eficientemente.
    """
    prioridad_upper = prioridad.upper()
    if prioridad_upper == "VALIDO":
        return list(WHITELIST_KEYWORDS["VALIDO"])
    elif prioridad_upper == "ROL":
        if rol in WHITELIST_KEYWORDS["ROL"]:
            resultado = []
            for variantes in WHITELIST_KEYWORDS["ROL"][rol].values():
                resultado.extend(variantes)
            return resultado
        resultado = []
        for r_dict in WHITELIST_KEYWORDS["ROL"].values():
            for variantes in r_dict.values():
                resultado.extend(variantes)
        return resultado
    elif prioridad_upper == "GENERAL":
        return list(IA_KEYWORDS["GENERAL"])
    else:  # "ALL", "ORDERED_ALL" u omisión -> Secuencia estricta: VALIDO -> ROL -> GENERAL
        ordenados = []
        vistos = set()

        # 1. VALIDO (Términos amplios macro)
        for kw in WHITELIST_KEYWORDS["VALIDO"]:
            kw_l = kw.lower()
            if kw_l not in vistos:
                vistos.add(kw_l)
                ordenados.append(kw)

        # 2. ROL (Variantes específicas por rol)
        for r_dict in WHITELIST_KEYWORDS["ROL"].values():
            for variantes in r_dict.values():
                for kw in variantes:
                    kw_l = kw.lower()
                    if kw_l not in vistos:
                        vistos.add(kw_l)
                        ordenados.append(kw)

        # 3. GENERAL (Términos/herramientas de IA)
        for kw in IA_KEYWORDS["GENERAL"]:
            kw_l = kw.lower()
            if kw_l not in vistos:
                vistos.add(kw_l)
                ordenados.append(kw)

        return ordenados
