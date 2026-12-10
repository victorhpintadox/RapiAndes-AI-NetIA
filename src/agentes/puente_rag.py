"""Definiciones originales recuperadas.
Requieren inicializacion de dependencias.
No constituye un modulo autonomo.
"""

def consultar_puente(tipo, consulta):
    if tipo not in {'normativa', 'lugares'}:
        raise ValueError('Tipo de colección inválido.')
    if not isinstance(consulta, str) or not consulta.strip() or len(consulta) > 2000:
        raise ValueError('Consulta no válida.')
    metricas_puente['solicitudes_embedding'] += 1
    vector = embeddings_puente.embed_query(consulta)
    vector = [float(valor) for valor in vector]
    if len(vector) != 3072 or not all((math.isfinite(x) for x in vector)) or (not any(vector)):
        raise ValueError('Embedding de consulta inválido.')
    solicitud = {'tipo': tipo, 'vector': vector}
    entorno = os.environ.copy()
    for clave in ['GOOGLE_API_KEY', 'GEMINI_API_KEY', 'LANGSMITH_API_KEY', 'LANGCHAIN_API_KEY', 'OPENAI_API_KEY', 'ANTHROPIC_API_KEY']:
        entorno.pop(clave, None)
    entorno['OTEL_SDK_DISABLED'] = 'true'
    entorno['ANONYMIZED_TELEMETRY'] = 'False'
    proceso = subprocess.run([sys.executable, str(ARCHIVO_WORKER_RAG), str(ROOT)], input=json.dumps(solicitud, allow_nan=False), capture_output=True, text=True, timeout=120, env=entorno)
    if proceso.returncode != 0:
        raise RuntimeError('Worker RAG no completó la consulta.')
    resultado = json.loads(proceso.stdout.strip().splitlines()[-1])
    if resultado['estado'] != 'CONSULTA_OK':
        raise ValueError('Consulta vectorial no conforme.')
    metricas_puente['consultas_vectoriales'] += 1
    return resultado['fragmentos']

def extraer_texto(mensaje):
    if isinstance(mensaje.content, str):
        return mensaje.content.strip()
    return '\n'.join((x['text'] for x in mensaje.content if isinstance(x, dict) and x.get('type') == 'text' and isinstance(x.get('text'), str))).strip()

def ejecutar_normativa_v074(consulta):
    comienzo = time.perf_counter()
    fragmentos = consultar_puente('normativa', consulta)
    contexto = [{'id': x['id'], 'contenido': x['contenido'], 'seccion': x['metadata'].get('seccion'), 'fuente': x['metadata'].get('source')} for x in fragmentos]
    metricas_puente['llamadas_normativa_llm'] += 1
    respuesta = llm_orquestador.invoke([{'role': 'system', 'content': PROMPT_NORMATIVA_V074}, {'role': 'user', 'content': json.dumps({'consulta': consulta, 'fragmentos': contexto}, ensure_ascii=False)}])
    texto = extraer_texto(respuesta)
    bloque = re.fullmatch('```(?:json)?\\s*(.*?)\\s*```', texto, flags=re.DOTALL | re.IGNORECASE)
    if bloque:
        texto = bloque.group(1)
    datos = json.loads(texto)
    if not isinstance(datos, dict) or set(datos) != {'estado', 'respuesta', 'fuentes'} or (not isinstance(datos['respuesta'], str)) or (not isinstance(datos['fuentes'], list)) or (not all((isinstance(fuente, str) for fuente in datos['fuentes']))):
        raise ValueError('Formato normativo no conforme.')
    ids_validos = {x['id'] for x in contexto}
    if datos['estado'] == 'RESPONDIDO':
        if not datos['fuentes'] or not set(datos['fuentes']).issubset(ids_validos):
            raise ValueError('Citas normativas inválidas.')
    elif datos['estado'] == 'SIN_INFORMACION':
        if datos['fuentes'] or datos['respuesta'] != 'No tengo esa información':
            raise ValueError('Abstención normativa inválida.')
    else:
        raise ValueError('Estado normativo desconocido.')
    datos['detalle_fuentes'] = [x for x in contexto if x['id'] in datos['fuentes']]
    datos['tokens_llm'] = respuesta.usage_metadata or {}
    datos['top_k'] = 3
    datos['tiempo_segundos'] = round(time.perf_counter() - comienzo, 6)
    return datos

def detalle_lugar_v074(identificador):
    meta = catalogo_rag[identificador]
    return {'id': identificador, 'nombre': meta['nombre'], 'parroquia': meta['parroquia'], 'direccion': meta['direccion']}

def normalizar_lugar_v074(texto):
    texto = unicodedata.normalize('NFKD', str(texto).casefold())
    texto = ''.join((c for c in texto if not unicodedata.combining(c)))
    return ' '.join(re.sub('[^a-z0-9]+', ' ', texto).split())

def ejecutar_lugares_v074(consulta):
    recuperados = consultar_puente('lugares', consulta)
    texto = normalizar_lugar_v074(consulta)
    compacto = texto.replace(' ', '')
    candidatos = set()
    ids_explicitos = set(re.findall('\\bRES-\\d{3}\\b', consulta.upper()))
    for alias, ids in GRUPOS_RAG.items():
        if alias in compacto:
            candidatos.update((x for x in ids if x in catalogo_rag))
    for identificador, meta in catalogo_rag.items():
        nombre = normalizar_lugar_v074(meta['nombre'])
        if nombre and f' {nombre} ' in f' {texto} ':
            candidatos.add(identificador)
    if ids_explicitos:
        if not ids_explicitos.issubset(catalogo_rag):
            return {'estado': 'SIN_INFORMACION', 'respuesta': 'Identificador no disponible.', 'ids': [], 'autorizado_para_ruta': False}
        if candidatos:
            candidatos.intersection_update(ids_explicitos)
        else:
            candidatos.update(ids_explicitos)
    else:
        for grupo in GRUPOS_RAG.values():
            if candidatos.intersection(grupo):
                candidatos.update((x for x in grupo if x in catalogo_rag))
    parroquias = {normalizar_lugar_v074(meta['parroquia']) for meta in catalogo_rag.values()}
    mencionadas = {p for p in parroquias if p and f' {p} ' in f' {texto} '}
    if mencionadas and candidatos:
        candidatos = {x for x in candidatos if normalizar_lugar_v074(catalogo_rag[x]['parroquia']) in mencionadas}
    ids = sorted(candidatos)
    if not ids:
        return {'estado': 'SIN_INFORMACION', 'respuesta': 'No tengo esa información con identidad confirmada.', 'ids': [], 'sugerencias_no_confirmadas': [detalle_lugar_v074(x['id']) for x in recuperados if x['id'] in catalogo_rag], 'autorizado_para_ruta': False}
    if len(ids) > 1:
        return {'estado': 'AMBIGUO', 'respuesta': 'Existen varios candidatos. ¿Cuál desea utilizar?', 'ids': ids, 'candidatos': [detalle_lugar_v074(x) for x in ids], 'autorizado_para_ruta': False}
    return {'estado': 'IDENTIFICADO', 'respuesta': 'Lugar identificado en el catálogo.', 'ids': ids, 'lugar': detalle_lugar_v074(ids[0]), 'autorizado_para_ruta': False}
