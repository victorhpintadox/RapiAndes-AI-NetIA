
import math
import time
from collections import Counter
from copy import deepcopy


def optimizar_exacto(
    matriz,
    orden,
    config,
    reglas,
    evaluar,
    secuencia_base=None
):

    inicio = time.perf_counter()

    pedidos = config["pedidos"]

    indice = {
        p: i for i, p in enumerate(orden)
    }

    capacidad = reglas.capacidad_maxima(
        config["vehiculo"],
        config["reduccion_lluvia_activa"]
    )

    mejor = None
    mejor_distancia = math.inf

    if secuencia_base is not None:

        control = evaluar(
            secuencia_base,
            matriz,
            orden,
            config,
            reglas
        )

        if control["factible"]:

            mejor = control

            mejor_distancia = control[
                "distancia_total_m"
            ]

    metricas = {

        "estados_visitados": 0,

        "secuencias_completas_evaluadas": 0,

        "secuencias_factibles_evaluadas": 0,

        "secuencias_no_factibles_evaluadas": 0,

        "ramas_podadas_distancia": 0,

        "opciones_bloqueadas_capacidad": 0,

        "actualizaciones_mejor_solucion": 0
    }

    rechazos = Counter()

    # El costo acumulado es una cota inferior
    # válida porque las distancias no son negativas.

    def buscar(
        actual,
        secuencia,
        recogidos,
        entregados,
        carga,
        distancia_acumulada
    ):

        nonlocal mejor, mejor_distancia

        metricas["estados_visitados"] += 1

        if distancia_acumulada > mejor_distancia + 1e-6:

            metricas[
                "ramas_podadas_distancia"
            ] += 1

            return

        if len(entregados) == len(pedidos):

            metricas[
                "secuencias_completas_evaluadas"
            ] += 1

            resultado = evaluar(
                secuencia,
                matriz,
                orden,
                config,
                reglas
            )

            if not resultado["factible"]:

                metricas[
                    "secuencias_no_factibles_evaluadas"
                ] += 1

                rechazos[
                    resultado["motivo"]
                ] += 1

                return

            metricas[
                "secuencias_factibles_evaluadas"
            ] += 1

            distancia = resultado[
                "distancia_total_m"
            ]

            if not math.isclose(
                distancia,
                distancia_acumulada,
                rel_tol=1e-9,
                abs_tol=1e-6
            ):

                raise ValueError(
                    "Distancia acumulada inconsistente."
                )

            # Objetivo principal: distancia mínima.
            # Desempate: menor tiempo total y
            # secuencia lexicográfica reproducible.

            clave_nueva = (
                distancia,
                resultado["tiempo_total_min"],
                tuple(resultado["secuencia"])
            )

            clave_actual = (
                (
                    mejor["distancia_total_m"],
                    mejor["tiempo_total_min"],
                    tuple(mejor["secuencia"])
                )
                if mejor is not None
                else (math.inf, math.inf, ())
            )

            if clave_nueva < clave_actual:

                mejor = resultado
                mejor_distancia = distancia

                metricas[
                    "actualizaciones_mejor_solucion"
                ] += 1

            return

        opciones = []

        for pedido in pedidos:

            codigo = pedido["codigo"]

            if codigo not in recogidos:

                if len(carga) >= capacidad:

                    metricas[
                        "opciones_bloqueadas_capacidad"
                    ] += 1

                    continue

                opciones.append((
                    pedido["recogida"],
                    "R",
                    codigo
                ))

            elif codigo in carga:

                opciones.append((
                    pedido["entrega"],
                    "E",
                    codigo
                ))

        # Explorar primero los puntos próximos.
        # Esto no elimina soluciones.

        opciones.sort(
            key=lambda x: (
                float(
                    matriz[
                        indice[actual],
                        indice[x[0]]
                    ]
                ),
                x[0]
            )
        )

        for parada, tipo, codigo in opciones:

            distancia = float(
                matriz[
                    indice[actual],
                    indice[parada]
                ]
            )

            if tipo == "R":

                buscar(
                    parada,
                    secuencia + [parada],
                    recogidos | {codigo},
                    entregados,
                    carga | {codigo},
                    distancia_acumulada + distancia
                )

            else:

                buscar(
                    parada,
                    secuencia + [parada],
                    recogidos,
                    entregados | {codigo},
                    carga - {codigo},
                    distancia_acumulada + distancia
                )

    buscar(
        config["origen"],
        [],
        set(),
        set(),
        set(),
        0.0
    )

    metricas["motivos_rechazo"] = dict(
        rechazos
    )

    metricas["tiempo_segundos"] = (
        time.perf_counter() - inicio
    )

    metricas["busqueda_completa"] = True

    return {
        "algoritmo": "EXACTO_BRANCH_AND_BOUND",
        "encontrado": mejor is not None,
        "resultado": mejor,
        "metricas": metricas
    }


def optimizar_heuristico(
    matriz,
    orden,
    config,
    reglas,
    evaluar
):

    inicio = time.perf_counter()

    pedidos = config["pedidos"]

    pendientes = deepcopy(pedidos)

    seleccionados = []

    secuencia = []

    pasos = []

    metricas = {
        "candidatos_evaluados": 0,
        "candidatos_factibles": 0,
        "candidatos_rechazados": 0,
        "pedidos_insertados": 0
    }

    rechazos = Counter()

    resultado_actual = None

    while pendientes:

        mejor = None

        mejor_pedido = None

        mejor_secuencia = None

        mejor_clave = None

        for pedido in pendientes:

            config_parcial = deepcopy(
                config
            )

            config_parcial["pedidos"] = (
                seleccionados + [pedido]
            )

            # Insertar recogida y entrega en
            # todas las posiciones compatibles.

            for i in range(len(secuencia) + 1):

                con_recogida = secuencia.copy()

                con_recogida.insert(
                    i,
                    pedido["recogida"]
                )

                for j in range(
                    i + 1,
                    len(con_recogida) + 1
                ):

                    candidata = con_recogida.copy()

                    candidata.insert(
                        j,
                        pedido["entrega"]
                    )

                    resultado = evaluar(
                        candidata,
                        matriz,
                        orden,
                        config_parcial,
                        reglas
                    )

                    metricas[
                        "candidatos_evaluados"
                    ] += 1

                    if not resultado["factible"]:

                        metricas[
                            "candidatos_rechazados"
                        ] += 1

                        rechazos[
                            resultado["motivo"]
                        ] += 1

                        continue

                    metricas[
                        "candidatos_factibles"
                    ] += 1

                    clave = (
                        resultado["distancia_total_m"],
                        resultado["tiempo_total_min"],
                        tuple(candidata),
                        pedido["codigo"]
                    )

                    if (
                        mejor_clave is None
                        or clave < mejor_clave
                    ):

                        mejor_clave = clave

                        mejor = resultado

                        mejor_pedido = pedido

                        mejor_secuencia = candidata

        if mejor is None:

            metricas["tiempo_segundos"] = (
                time.perf_counter() - inicio
            )

            metricas["motivos_rechazo"] = dict(
                rechazos
            )

            return {
                "algoritmo": "HEURISTICO_CHEAPEST_INSERTION",
                "encontrado": False,
                "resultado": None,
                "secuencia_parcial": secuencia,
                "pasos": pasos,
                "metricas": metricas
            }

        distancia_anterior = (
            resultado_actual["distancia_total_m"]
            if resultado_actual is not None
            else 0.0
        )

        secuencia = mejor_secuencia

        seleccionados.append(
            mejor_pedido
        )

        pendientes = [

            p for p in pendientes

            if p["codigo"]
            != mejor_pedido["codigo"]
        ]

        resultado_actual = mejor

        metricas["pedidos_insertados"] += 1

        pasos.append({

            "paso": len(seleccionados),

            "pedido": mejor_pedido["codigo"],

            "secuencia": secuencia.copy(),

            "distancia_m":
                mejor["distancia_total_m"],

            "incremento_distancia_m": (
                mejor["distancia_total_m"]
                - distancia_anterior
            )
        })

    # Evaluar nuevamente con el escenario completo.

    resultado_final = evaluar(
        secuencia,
        matriz,
        orden,
        config,
        reglas
    )

    metricas["tiempo_segundos"] = (
        time.perf_counter() - inicio
    )

    metricas["motivos_rechazo"] = dict(
        rechazos
    )

    return {
        "algoritmo": "HEURISTICO_CHEAPEST_INSERTION",
        "encontrado": resultado_final["factible"],
        "resultado": (
            resultado_final
            if resultado_final["factible"]
            else None
        ),
        "pasos": pasos,
        "metricas": metricas
    }
