
"""Reglas operativas de RapiAndes AI, versión 0.4.1."""

import math
import unicodedata
from decimal import Decimal, ROUND_HALF_UP

VERSION = "0.4.1"

COBERTURA = {
    "mariscal sucre",
    "inaquito",
    "belisario quevedo",
    "rumipamba"
}

CAPACIDAD = {
    "moto": 3,
    "bicicleta": 2
}

LIMITES_ALIMENTOS = {
    "caliente": 30,
    "fria": 45,
    "helada": 20
}

TIEMPO_PARADA = 3.0

TOLERANCIA = 1e-9


def normalizar(texto):

    if not isinstance(texto, str):
        raise ValueError("Se esperaba texto.")

    texto = unicodedata.normalize(
        "NFKD", texto.lower()
    )

    return " ".join(
        "".join(
            c for c in texto
            if not unicodedata.combining(c)
        ).split()
    )


def numero_no_negativo(valor, nombre):

    if isinstance(valor, bool):
        raise ValueError(f"{nombre} inválido.")

    valor = float(valor)

    if not math.isfinite(valor) or valor < 0:
        raise ValueError(f"{nombre} inválido.")

    return valor


def hora_a_minutos(hora):

    if not isinstance(hora, str):
        raise ValueError("Hora inválida.")

    partes = hora.split(":")

    if (
        len(partes) != 2
        or not all(
            p.isdigit() and len(p) == 2
            for p in partes
        )
    ):
        raise ValueError("Usar formato HH:MM.")

    h, m = map(int, partes)

    if not (0 <= h < 24 and 0 <= m < 60):
        raise ValueError("Hora fuera de rango.")

    return h * 60 + m


def validar_vehiculo(vehiculo):

    v = normalizar(vehiculo)

    if v not in CAPACIDAD:
        raise ValueError("Vehículo no permitido.")

    return v


def capacidad_maxima(
    vehiculo,
    reduccion_lluvia_activa=False
):

    v = validar_vehiculo(vehiculo)

    capacidad = CAPACIDAD[v]

    if reduccion_lluvia_activa:
        capacidad = min(capacidad, 2)

    return capacidad


def tipo_alimento(tipo):

    t = normalizar(tipo)

    equivalencias = {
        "caliente": "caliente",
        "fria": "fria",
        "frio": "fria",
        "bebida": "fria",
        "bebidas": "fria",
        "helada": "helada",
        "helado": "helada",
        "postre helado": "helada"
    }

    if t not in equivalencias:
        raise ValueError(
            "Tipo de alimento no reconocido."
        )

    return equivalencias[t]


def tiempo_maximo(tipo):

    return LIMITES_ALIMENTOS[
        tipo_alimento(tipo)
    ]


def dentro_cobertura(parroquia):

    if not isinstance(parroquia, str):
        return False

    return normalizar(parroquia) in COBERTURA


def velocidad_kmh(vehiculo, minuto):

    v = validar_vehiculo(vehiculo)

    minuto = numero_no_negativo(
        minuto, "Minuto"
    ) % 1440

    if v == "bicicleta":
        return 14.0

    if 1020 <= minuto < 1170:
        return 15.0

    return 22.0


def tiempo_viaje_min(
    distancia_m,
    vehiculo,
    minuto_inicio
):
    """Calcula tiempos incluso al cruzar hora pico."""

    distancia = numero_no_negativo(
        distancia_m, "Distancia"
    )

    minuto = numero_no_negativo(
        minuto_inicio, "Hora de inicio"
    )

    v = validar_vehiculo(vehiculo)

    restante_km = distancia / 1000.0

    tiempo_total = 0.0

    while restante_km > TOLERANCIA:

        hora_dia = minuto % 1440

        velocidad = velocidad_kmh(v, minuto)

        if v == "bicicleta":

            limite = 1440.0

        elif hora_dia < 1020:

            limite = 1020 - hora_dia

        elif hora_dia < 1170:

            limite = 1170 - hora_dia

        else:

            limite = 1440 - hora_dia

        distancia_periodo = (
            velocidad * limite / 60
        )

        if restante_km <= distancia_periodo:

            duracion = (
                restante_km / velocidad * 60
            )

            tiempo_total += duracion

            restante_km = 0.0

        else:

            restante_km -= distancia_periodo

            tiempo_total += limite

            minuto += limite

    return tiempo_total


def espera_preparacion(
    llegada_min,
    disponible_min
):

    llegada = numero_no_negativo(
        llegada_min, "Llegada"
    )

    disponible = numero_no_negativo(
        disponible_min, "Disponibilidad"
    )

    return max(0.0, disponible - llegada)


def evaluar_entrega(
    tipo,
    minuto_recogida,
    minuto_entrega
):

    recogida = numero_no_negativo(
        minuto_recogida, "Recogida"
    )

    entrega = numero_no_negativo(
        minuto_entrega, "Entrega"
    )

    if entrega < recogida:

        raise ValueError(
            "Entrega anterior a la recogida."
        )

    transcurrido = entrega - recogida

    limite = tiempo_maximo(tipo)

    cumple = transcurrido <= limite + TOLERANCIA

    bono = (
        cumple
        and transcurrido < limite / 2
    )

    return {

        "tiempo_transporte_min": transcurrido,

        "limite_min": limite,

        "cumple": cumple,

        "bono": bono
    }


def calcular_pago(
    entregados,
    kilometros_con_carga,
    bonos
):

    if (
        type(entregados) is not int
        or type(bonos) is not int
        or entregados < 0
        or not 0 <= bonos <= entregados
    ):

        raise ValueError(
            "Cantidades de entregas o bonos inválidas."
        )

    km = numero_no_negativo(
        kilometros_con_carga,
        "Kilómetros con carga"
    )

    total = (

        Decimal(entregados) * Decimal("1.50")

        + Decimal(str(km)) * Decimal("0.35")

        + Decimal(bonos) * Decimal("1.00")
    )

    return float(
        total.quantize(
            Decimal("0.01"),
            rounding=ROUND_HALF_UP
        )
    )


def puede_aceptar_pedido(hora):

    minuto = hora_a_minutos(hora)

    turnos = [
        (690, 930),
        (1080, 1350)
    ]

    return any(
        inicio <= minuto < fin - 20
        for inicio, fin in turnos
    )


def validar_secuencia(
    paradas,
    codigos_pedidos,
    vehiculo,
    reduccion_lluvia_activa=False
):
    """Valida precedencia, capacidad y completitud.

    Cada parada debe contener:
    {"codigo": "RA-2041", "accion": "R"}
    o
    {"codigo": "RA-2041", "accion": "E"}
    """

    codigos = list(codigos_pedidos)

    if (
        not codigos
        or len(codigos) != len(set(codigos))
    ):

        raise ValueError(
            "Códigos de pedidos inválidos."
        )

    permitidos = set(codigos)

    recogidos = set()
    entregados = set()
    mochila = set()

    maximo = capacidad_maxima(
        vehiculo,
        reduccion_lluvia_activa
    )

    carga_maxima = 0

    errores = []

    for posicion, parada in enumerate(
        paradas, start=1
    ):

        codigo = parada.get("codigo")
        accion = parada.get("accion")

        if codigo not in permitidos:

            errores.append({
                "posicion": posicion,
                "error": "PEDIDO_DESCONOCIDO"
            })

            break

        if accion == "R":

            if codigo in recogidos:

                errores.append({
                    "posicion": posicion,
                    "error": "RECOGIDA_DUPLICADA"
                })

                break

            recogidos.add(codigo)
            mochila.add(codigo)

            carga_maxima = max(
                carga_maxima,
                len(mochila)
            )

            if len(mochila) > maximo:

                errores.append({
                    "posicion": posicion,
                    "error": "CAPACIDAD_EXCEDIDA"
                })

                break

        elif accion == "E":

            if codigo not in mochila:

                errores.append({
                    "posicion": posicion,
                    "error": "ENTREGA_SIN_RECOGIDA"
                })

                break

            mochila.remove(codigo)
            entregados.add(codigo)

        else:

            errores.append({
                "posicion": posicion,
                "error": "ACCION_INVALIDA"
            })

            break

    if not errores and (
        entregados != permitidos
        or mochila
        or len(paradas) != 2 * len(codigos)
    ):

        errores.append({
            "error": "SECUENCIA_INCOMPLETA"
        })

    return {

        "valida": not errores,

        "capacidad_maxima": maximo,

        "carga_maxima_observada": carga_maxima,

        "entregados": sorted(entregados),

        "errores": errores
    }
