
import math


def evaluar_secuencia(
    secuencia,
    matriz,
    orden_puntos,
    config,
    reglas
):

    def rechazo(motivo, **detalle):

        return {
            "factible": False,
            "motivo": motivo,
            "asignacion_real_autorizada": False,
            **detalle
        }

    pedidos = config["pedidos"]

    recogidas = {
        p["recogida"]: p for p in pedidos
    }

    entregas = {
        p["entrega"]: p for p in pedidos
    }

    esperados = set(recogidas) | set(entregas)

    if (
        not isinstance(secuencia, (list, tuple))
        or not all(
            isinstance(p, str) for p in secuencia
        )
        or len(secuencia) != len(esperados)
        or set(secuencia) != esperados
    ):
        return rechazo(
            "SECUENCIA_INCOMPLETA_O_DUPLICADA"
        )

    vehiculo = reglas.validar_vehiculo(
        config["vehiculo"]
    )

    # Usar valor original si el validador
    # existente no devuelve el vehículo.

    if not isinstance(vehiculo, str):
        vehiculo = config["vehiculo"]

    capacidad = reglas.capacidad_maxima(
        vehiculo,
        config["reduccion_lluvia_activa"]
    )

    hora_inicio = config["hora_inicio"]

    if not reglas.puede_aceptar_pedido(
        hora_inicio
    ):
        return rechazo(
            "FUERA_HORARIO_ACEPTACION"
        )

    minuto_inicio = reglas.hora_a_minutos(
        hora_inicio
    )

    # Validar toda la secuencia antes de
    # iniciar la simulación temporal.

    carga = set()
    recogidos = set()
    entregados = set()

    for parada in secuencia:

        if parada in recogidas:

            codigo = recogidas[parada]["codigo"]

            if codigo in recogidos:
                return rechazo(
                    "RECOGIDA_DUPLICADA"
                )

            carga.add(codigo)
            recogidos.add(codigo)

            if len(carga) > capacidad:

                return rechazo(
                    "CAPACIDAD_EXCEDIDA",
                    parada=parada
                )

        else:

            codigo = entregas[parada]["codigo"]

            if codigo not in carga:

                return rechazo(
                    "ENTREGA_SIN_RECOGIDA",
                    parada=parada
                )

            carga.remove(codigo)
            entregados.add(codigo)

    if carga or len(entregados) != len(pedidos):
        return rechazo("SECUENCIA_INCOMPLETA")

    # Simulación cronológica.

    indice = {
        punto: i
        for i, punto in enumerate(orden_puntos)
    }

    minuto = float(minuto_inicio)

    punto_actual = config["origen"]

    carga = set()

    tiempos_recogida = {}
    resultados_entrega = []

    eventos = []

    distancia_total_m = 0.0
    distancia_con_carga_m = 0.0
    distancia_vacia_m = 0.0

    tiempo_viaje_total = 0.0
    tiempo_espera_total = 0.0
    tiempo_servicio_total = 0.0

    carga_maxima = 0
    bonos = 0

    for parada in secuencia:

        distancia = float(
            matriz[
                indice[punto_actual],
                indice[parada]
            ]
        )

        if (
            not math.isfinite(distancia)
            or distancia < 0
        ):
            return rechazo(
                "DISTANCIA_INVALIDA"
            )

        carga_antes = len(carga)

        distancia_total_m += distancia

        if carga:
            distancia_con_carga_m += distancia
        else:
            distancia_vacia_m += distancia

        viaje = reglas.tiempo_viaje_min(
            distancia,
            vehiculo,
            minuto
        )

        tiempo_viaje_total += viaje

        minuto += viaje

        llegada = minuto

        espera = 0.0
        transporte = None
        bono = False

        if parada in recogidas:

            pedido = recogidas[parada]
            codigo = pedido["codigo"]

            disponible = (
                minuto_inicio
                + float(pedido["preparacion_min"])
            )

            espera = reglas.espera_preparacion(
                minuto,
                disponible
            )

            minuto += espera

            tiempo_espera_total += espera

            inicio_servicio = minuto

            minuto += config[
                "tiempo_servicio_min"
            ]

            carga.add(codigo)

            tiempos_recogida[codigo] = minuto

            tipo_evento = "RECOGIDA"

        else:

            pedido = entregas[parada]
            codigo = pedido["codigo"]

            inicio_servicio = minuto

            minuto += config[
                "tiempo_servicio_min"
            ]

            evaluacion = reglas.evaluar_entrega(
                pedido["tipo"],
                tiempos_recogida[codigo],
                minuto
            )

            transporte = (
                minuto
                - tiempos_recogida[codigo]
            )

            if not evaluacion["cumple"]:

                return rechazo(
                    "LIMITE_TRANSPORTE_EXCEDIDO",
                    pedido=codigo,
                    parada=parada,
                    transporte_min=transporte,
                    limite_min=pedido[
                        "limite_transporte_min"
                    ]
                )

            bono = bool(evaluacion["bono"])

            bonos += int(bono)

            carga.remove(codigo)

            resultados_entrega.append({
                "codigo": codigo,
                "tipo": pedido["tipo"],
                "transporte_min": transporte,
                "limite_min": pedido[
                    "limite_transporte_min"
                ],
                "entrega_minuto": minuto,
                "bono": bono
            })

            tipo_evento = "ENTREGA"

        tiempo_servicio_total += config[
            "tiempo_servicio_min"
        ]

        carga_maxima = max(
            carga_maxima,
            len(carga)
        )

        eventos.append({
            "orden": len(eventos) + 1,
            "desde": punto_actual,
            "parada": parada,
            "codigo": codigo,
            "evento": tipo_evento,
            "distancia_m": distancia,
            "viaje_min": viaje,
            "llegada_minuto": llegada,
            "espera_min": espera,
            "inicio_servicio_minuto":
                inicio_servicio,
            "fin_servicio_minuto": minuto,
            "carga_antes": carga_antes,
            "carga_despues": len(carga),
            "transporte_min": transporte,
            "bono": bono
        })

        punto_actual = parada

    pago = reglas.calcular_pago(
        len(resultados_entrega),
        distancia_con_carga_m / 1000.0,
        bonos
    )

    return {
        "factible": True,
        "motivo": "REGLAS_BASE_CUMPLIDAS",
        "secuencia": ["O"] + list(secuencia),
        "vehiculo": vehiculo,
        "capacidad": capacidad,
        "carga_maxima": carga_maxima,
        "pedidos_entregados": len(
            resultados_entrega
        ),
        "distancia_total_m": distancia_total_m,
        "distancia_con_carga_m":
            distancia_con_carga_m,
        "distancia_vacia_m": distancia_vacia_m,
        "tiempo_viaje_min": tiempo_viaje_total,
        "tiempo_espera_min": tiempo_espera_total,
        "tiempo_servicio_min":
            tiempo_servicio_total,
        "tiempo_total_min":
            minuto - minuto_inicio,
        "minuto_final": minuto,
        "bonos": bonos,
        "pago_usd": float(pago),
        "entregas": resultados_entrega,
        "eventos": eventos,
        "asignacion_real_autorizada": False
    }
