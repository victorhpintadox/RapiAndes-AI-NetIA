"""Definiciones originales recuperadas.
Requieren inicializacion de dependencias.
No constituye un modulo autonomo.
"""

def serializar(datos):
    return json.dumps(datos, ensure_ascii=False, allow_nan=False)

@tool
def consultar_reglas_empresa(consulta: str) -> str:
    """Consulta reglas, tarifas y protocolos
        de RapiAndes mediante el agente de normativa."""
    if not normativa_disponible:
        return serializar({'estado': 'COMPONENTE_NO_DISPONIBLE', 'mensaje': 'Agente de normativa requiere recuperación de sesión.'})
    resultado = rag_normativa(consulta)
    return serializar(resultado)

@tool
def localizar_restaurante(consulta: str) -> str:
    """Busca restaurantes y resuelve ambigüedades
        utilizando el agente de lugares RAG."""
    if not lugares_disponible:
        return serializar({'estado': 'COMPONENTE_NO_DISPONIBLE', 'mensaje': 'Agente de lugares requiere recuperación de sesión.'})
    resultado = rag_lugares(consulta)
    return serializar(resultado)

@tool
def planificar_ruta_academica(vehiculo: str='', hora_inicio: str='', codigos_pedidos: list[str] | None=None) -> str:
    """Calcula una ruta simulada para pedidos
        conocidos del catálogo RA-2041 a RA-2045.
        El origen de este escenario es O, Plaza Foch.
        Requiere vehículo, hora y códigos de pedidos.
        No admite ubicaciones arbitrarias."""
    faltantes = []
    if not vehiculo.strip():
        faltantes.append('vehiculo')
    if not hora_inicio.strip():
        faltantes.append('hora_inicio')
    if not codigos_pedidos:
        faltantes.append('codigos_pedidos')
    if faltantes:
        return serializar({'estado': 'DATOS_INCOMPLETOS', 'campos_faltantes': faltantes})
    desconocidos = sorted(set(codigos_pedidos) - set(catalogo))
    if desconocidos:
        return serializar({'estado': 'PEDIDOS_DESCONOCIDOS', 'pedidos': desconocidos})
    pedidos = [{campo: catalogo[codigo][campo] for campo in ['codigo', 'recogida', 'entrega', 'tipo', 'preparacion_min']} for codigo in codigos_pedidos]
    entrada = {'origen': {'punto_id': 'O', 'latitud': puntos['O']['latitud'], 'longitud': puntos['O']['longitud']}, 'pedidos': pedidos, 'vehiculo': vehiculo, 'hora_inicio': hora_inicio}
    respuesta = tool_rutas_interna.invoke(entrada)
    if isinstance(respuesta, str):
        respuesta = json.loads(respuesta)
    respuesta_publica = {campo: respuesta[campo] for campo in ['estado', 'mensaje', 'modo', 'algoritmo', 'secuencia', 'distancia_total_km', 'tiempo_total_min', 'hora_inicio', 'hora_final', 'vehiculo', 'pedidos_entregados', 'remuneracion_usd', 'advertencias', 'asignacion_real_autorizada'] if campo in respuesta}
    return serializar(respuesta_publica)

@tool
def consultar_comanda(codigo_pedido: str) -> str:
    """Consulta la extracción multimodal protegida
        previamente validada de la comanda RA-2041.
        No procesa imágenes nuevas ni revela datos
        personales."""
    if codigo_pedido != comanda_publica['codigo_pedido']:
        return serializar({'estado': 'COMANDA_NO_DISPONIBLE'})
    return serializar({'estado': 'COMANDA_RECUPERADA', 'datos': comanda_publica, 'metodo_validacion': 'CONCORDANCIA_AUTOMATICA', 'revision_humana': False, 'autorizado_registro': False})

@tool
def preparar_registro_jornada(repartidor: str='', vehiculo: str='', ruta_referencia: str='', codigos_pedidos: list[str] | None=None) -> str:
    """Prevalida los datos obligatorios del
        registro académico de una jornada.
        No guarda archivos ni confirma operaciones."""
    faltantes = []
    for campo, valor in [('repartidor', repartidor), ('vehiculo', vehiculo), ('ruta_referencia', ruta_referencia)]:
        if not valor.strip():
            faltantes.append(campo)
    if not codigos_pedidos:
        faltantes.append('codigos_pedidos')
    if faltantes:
        return serializar({'estado': 'DATOS_INCOMPLETOS', 'campos_faltantes': faltantes, 'registro_ejecutado': False})
    if ruta_referencia != RUTA_REFERENCIA:
        return serializar({'estado': 'RUTA_DESCONOCIDA', 'registro_ejecutado': False})
    if vehiculo.strip().casefold() != ruta_validada['vehiculo'].casefold():
        return serializar({'estado': 'VEHICULO_NO_COINCIDE', 'registro_ejecutado': False})
    if len(codigos_pedidos) != len(set(codigos_pedidos)) or sorted(codigos_pedidos) != PEDIDOS_REFERENCIA:
        return serializar({'estado': 'PEDIDOS_NO_COINCIDEN', 'registro_ejecutado': False})
    if len(repartidor) > 100 or any((ord(c) < 32 for c in repartidor)):
        return serializar({'estado': 'REPARTIDOR_INVALIDO', 'registro_ejecutado': False})
    return serializar({'estado': 'CONFIRMACION_REQUERIDA', 'ruta_referencia': RUTA_REFERENCIA, 'distancia_km': ruta_validada['distancia_total_km'], 'tiempo_min': ruta_validada['tiempo_total_min'], 'remuneracion_usd': ruta_validada['remuneracion_usd'], 'registro_ejecutado': False, 'asignacion_real_autorizada': False})

def extraer_texto_orquestador(mensaje):
    contenido = mensaje.content
    if isinstance(contenido, str):
        return contenido.strip()
    if isinstance(contenido, list):
        return '\n'.join((bloque['text'] for bloque in contenido if isinstance(bloque, dict) and bloque.get('type') == 'text' and isinstance(bloque.get('text'), str))).strip()
    return ''

def conversar_rapiandes(consulta, thread_id):
    comienzo = time.perf_counter()
    config = {'configurable': {'thread_id': thread_id}, 'recursion_limit': 12}
    estado_anterior = orquestador.get_state(config)
    anteriores = {mensaje.id for mensaje in estado_anterior.values.get('messages', []) if mensaje.id is not None}
    resultado = orquestador.invoke({'messages': [{'role': 'user', 'content': consulta}]}, config=config)
    mensajes = resultado['messages']
    nuevos = [mensaje for mensaje in mensajes if mensaje.id not in anteriores]
    herramientas = []
    salidas_tool = []
    tokens = {'input_tokens': 0, 'output_tokens': 0, 'total_tokens': 0}
    uso_disponible = True
    for mensaje in nuevos:
        if isinstance(mensaje, ToolMessage):
            herramientas.append(mensaje.name)
            try:
                contenido = json.loads(mensaje.content)
            except (TypeError, json.JSONDecodeError):
                contenido = {'estado': 'SALIDA_NO_ESTRUCTURADA'}
            salidas_tool.append({'herramienta': mensaje.name, 'resultado': contenido})
        if isinstance(mensaje, AIMessage):
            consumo = mensaje.usage_metadata
            if consumo is None:
                uso_disponible = False
            else:
                for clave in tokens:
                    tokens[clave] += consumo.get(clave) or 0
    texto = extraer_texto_orquestador(mensajes[-1])
    return {'consulta': consulta, 'thread_id': thread_id, 'respuesta': texto, 'herramientas': herramientas, 'salidas_tool': salidas_tool, 'tokens_orquestador': tokens, 'uso_tokens_completo': uso_disponible, 'tiempo_segundos': round(time.perf_counter() - comienzo, 6), 'asignacion_real_autorizada': False}
