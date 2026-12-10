"""Definiciones originales recuperadas.
Requieren inicializacion de dependencias.
No constituye un modulo autonomo.
"""

def normalizar_v077(texto):
    texto = unicodedata.normalize('NFKD', str(texto).casefold())
    texto = ''.join((c for c in texto if not unicodedata.combining(c)))
    return ' '.join(re.sub('[^a-z0-9]+', ' ', texto).split())

def config_sesion(thread_id):
    return {'configurable': {'thread_id': thread_id}, 'recursion_limit': 12}

def obtener_historial_v077(thread_id):
    estado = orquestador.get_state(config_sesion(thread_id))
    return estado.values.get('messages', [])

def obtener_ambiguedad_pendiente(thread_id):
    mensajes = obtener_historial_v077(thread_id)
    for mensaje in reversed(mensajes):
        if isinstance(mensaje, HumanMessage):
            break
        if isinstance(mensaje, ToolMessage) and mensaje.name == 'localizar_restaurante':
            try:
                datos = json.loads(mensaje.content)
            except (TypeError, json.JSONDecodeError):
                return None
            if datos.get('estado') == 'AMBIGUO' and datos.get('autorizado_para_ruta') is False:
                return datos
            return None
    return None

def seleccionar_candidato(consulta, thread_id):
    pendiente = obtener_ambiguedad_pendiente(thread_id)
    if not pendiente:
        return None
    candidatos = pendiente.get('candidatos', [])
    ids = set(re.findall('\\bRES-\\d{3}\\b', consulta.upper()))
    texto = normalizar_v077(consulta)
    if re.search('\\b(no|excepto|ninguno|descarta|otro)\\b', texto):
        return None
    if ids:
        if len(ids) != 1:
            return None
        if texto not in {normalizar_v077(next(iter(ids))), 'el ' + normalizar_v077(next(iter(ids))), 'selecciono ' + normalizar_v077(next(iter(ids)))}:
            return None
        coincidencias = [c for c in candidatos if c['id'] in ids]
    else:
        coincidencias = []
        for candidato in candidatos:
            parroquia = normalizar_v077(candidato['parroquia'])
            opciones = {parroquia, f'el de {parroquia}', f'la de {parroquia}', f'el local de {parroquia}', f'selecciono {parroquia}'}
            if texto in opciones:
                coincidencias.append(candidato)
    if len(coincidencias) != 1:
        return None
    seleccionado = coincidencias[0]
    return {'consulta': seleccionado['id']}

def extraer_solicitud_jornada(consulta, thread_id):
    if obtener_historial_v077(thread_id):
        return None
    texto = normalizar_v077(consulta)
    if not re.search('\\b(registrar|registro|prevalidacion|prevalidar)\\b', texto):
        return None
    if 'jornada' not in texto:
        return None
    if re.search('\\b(no|cancelar|cancela|eliminar|borra)\\b', texto):
        return None
    vehiculos = set(re.findall('\\b(moto|bicicleta)\\b', texto))
    if len(vehiculos) != 1:
        return None
    if re.search('\\b(?:RA-\\d{4}|RA-RUTA-[A-F0-9]+)\\b', consulta.upper()):
        return None
    if not re.fullmatch('quiero registrar una jornada mi vehiculo es (moto|bicicleta) realiza la prevalidacion', texto):
        return None
    return {'repartidor': '', 'vehiculo': next(iter(vehiculos)), 'ruta_referencia': '', 'codigos_pedidos': []}

def formatear_prevalidacion(datos):
    estado = datos.get('estado')
    if estado == 'DATOS_INCOMPLETOS':
        nombres = {'repartidor': 'Nombre del repartidor', 'vehiculo': 'Vehículo (moto o bicicleta)', 'ruta_referencia': 'Referencia de la ruta', 'codigos_pedidos': 'Códigos de los pedidos'}
        faltantes = datos.get('campos_faltantes', [])
        if not faltantes:
            raise ValueError('Campos faltantes no disponibles.')
        lineas = ['La prevalidación detectó los siguientes datos faltantes:', '']
        for campo in faltantes:
            lineas.append('- ' + nombres.get(campo, campo))
        lineas.extend(['', '¿Puedes proporcionar estos datos?', 'No se ha realizado ningún registro.'])
        return '\n'.join(lineas)
    return 'Estado de prevalidación: ' + str(estado) + '. No se ha ejecutado un registro.'

def ejecutar_tool_controlada(consulta, thread_id, herramienta, argumentos):
    comienzo = time.perf_counter()
    nombre_tool = herramienta.name
    permitidas = {'localizar_restaurante', 'preparar_registro_jornada'}
    if nombre_tool not in permitidas:
        raise ValueError('Herramienta no autorizada.')
    resultado = herramienta.invoke(argumentos)
    if isinstance(resultado, str):
        datos = json.loads(resultado)
    elif isinstance(resultado, dict):
        datos = resultado
    else:
        raise ValueError('Salida de herramienta inválida.')
    if nombre_tool == 'preparar_registro_jornada':
        if datos.get('registro_ejecutado') is not False:
            raise ValueError('Estado de escritura no conforme.')
        texto = formatear_prevalidacion(datos)
    else:
        temporal = {'respuesta': '', 'herramientas': [nombre_tool], 'salidas_tool': [{'herramienta': nombre_tool, 'resultado': datos}]}
        texto = formatear_respuesta(temporal)['respuesta']
    if not texto:
        raise ValueError('Respuesta controlada vacía.')
    call_id = 'control-' + uuid.uuid4().hex
    mensajes = [HumanMessage(content=consulta, id=uuid.uuid4().hex), AIMessage(content='', id=uuid.uuid4().hex, tool_calls=[{'name': nombre_tool, 'args': argumentos, 'id': call_id, 'type': 'tool_call'}], additional_kwargs={'origen': 'CONTROLADOR_PYTHON'}), ToolMessage(content=json.dumps(datos, ensure_ascii=False), name=nombre_tool, tool_call_id=call_id, id=uuid.uuid4().hex), AIMessage(content=texto, id=uuid.uuid4().hex, additional_kwargs={'origen': 'FORMATEADOR_DETERMINISTA'})]
    orquestador.update_state(config_sesion(thread_id), {'messages': mensajes}, as_node='model')
    ids_guardados = {mensaje.id for mensaje in obtener_historial_v077(thread_id)}
    if not all((mensaje.id in ids_guardados for mensaje in mensajes)):
        raise RuntimeError('Checkpoint conversacional incompleto.')
    return {'consulta': consulta, 'thread_id': thread_id, 'respuesta': texto, 'herramientas': [nombre_tool], 'salidas_tool': [{'herramienta': nombre_tool, 'resultado': datos}], 'argumentos_controlados': argumentos, 'origen_ejecucion': 'CONTROLADOR_PYTHON', 'tokens_orquestador': {'input_tokens': 0, 'output_tokens': 0, 'total_tokens': 0}, 'tiempo_segundos': round(time.perf_counter() - comienzo, 6), 'asignacion_real_autorizada': False}

def conversar_rapiandes_v077(consulta, thread_id):
    argumentos_lugar = seleccionar_candidato(consulta, thread_id)
    if argumentos_lugar is not None:
        return ejecutar_tool_controlada(consulta, thread_id, localizar_restaurante, argumentos_lugar)
    argumentos_jornada = extraer_solicitud_jornada(consulta, thread_id)
    if argumentos_jornada is not None:
        return ejecutar_tool_controlada(consulta, thread_id, preparar_registro_jornada, argumentos_jornada)
    resultado = conversar_rapiandes_base_v076(consulta, thread_id)
    resultado['origen_ejecucion'] = 'ORQUESTADOR_LLM'
    return resultado
