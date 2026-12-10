
import json
import math
import time
import unicodedata

from copy import deepcopy
from langchain_core.tools import tool


def crear_tool_rutas(
    matriz,
    orden,
    config_base,
    puntos,
    catalogo,
    reglas,
    motor,
    optimizador
):

    def normalizar(texto):

        texto = unicodedata.normalize(
            "NFKD", str(texto).lower()
        )

        return " ".join(
            "".join(
                c for c in texto
                if not unicodedata.combining(c)
            ).split()
        )

    def respuesta(estado, mensaje, **datos):

        return json.dumps(
            {
                "estado": estado,
                "mensaje": mensaje,
                "modo": "SIMULACION_ACADEMICA",
                "asignacion_real_autorizada": False,
                "cobertura_validada": False,
                **datos
            },
            ensure_ascii=False,
            allow_nan=False
        )

    @tool
    def calcular_ruta_reparto(
        origen: dict,
        pedidos: list[dict],
        vehiculo: str,
        hora_inicio: str
    ) -> str:
        """Calcula rutas académicas sobre los puntos
        persistentes O, R1-R5 y E1-E5 de RapiAndes.

        origen debe contener punto_id, latitud y longitud.
        Cada pedido debe contener codigo, recogida,
        entrega, tipo y preparacion_min.

        vehiculo admite moto o bicicleta.
        hora_inicio debe utilizar formato HH:MM.

        Esta herramienta solo admite pedidos y puntos
        registrados en el escenario técnico disponible.
        No inventa coordenadas ni autoriza reparto real.
        """

        inicio = time.perf_counter()

        # Validar origen y coordenadas.

        if not isinstance(origen, dict):

            return respuesta(
                "ENTRADA_INVALIDA",
                "Origen inválido."
            )

        if origen.get("punto_id") != "O":

            return respuesta(
                "ORIGEN_NO_DISPONIBLE",
                "Se requiere resolver un nuevo origen."
            )

        for campo in ["latitud", "longitud"]:

            valor = origen.get(campo)

            if (
                isinstance(valor, bool)
                or not isinstance(valor, (int, float))
                or not math.isfinite(valor)
                or not math.isclose(
                    valor,
                    puntos["O"][campo],
                    rel_tol=0,
                    abs_tol=1e-6
                )
            ):

                return respuesta(
                    "ORIGEN_NO_DISPONIBLE",
                    "Coordenadas de origen no coincidentes."
                )

        # Validar vehículo.

        vehiculo = normalizar(vehiculo)

        if vehiculo not in {"moto", "bicicleta"}:

            return respuesta(
                "VEHICULO_INVALIDO",
                "Utilice moto o bicicleta."
            )

        # Validar hora de inicio.

        try:

            reglas.hora_a_minutos(hora_inicio)

        except (ValueError, TypeError):

            return respuesta(
                "HORA_INVALIDA",
                "Utilice formato HH:MM."
            )

        if not reglas.puede_aceptar_pedido(
            hora_inicio
        ):

            return respuesta(
                "FUERA_HORARIO_ACEPTACION",
                "Horario no permitido para nuevos pedidos."
            )

        # Validar pedidos.

        if (
            not isinstance(pedidos, list)
            or not 1 <= len(pedidos) <= 5
        ):

            return respuesta(
                "PEDIDOS_INVALIDOS",
                "Se requieren entre uno y cinco pedidos."
            )

        seleccion = []
        codigos = set()

        campos = {
            "codigo",
            "recogida",
            "entrega",
            "tipo",
            "preparacion_min"
        }

        for pedido in pedidos:

            if not isinstance(pedido, dict):

                return respuesta(
                    "PEDIDO_INVALIDO",
                    "El pedido debe ser un objeto."
                )

            faltantes = campos - set(pedido)

            if faltantes:

                return respuesta(
                    "DATOS_INCOMPLETOS",
                    "Faltan datos obligatorios.",
                    campos_faltantes=sorted(faltantes)
                )

            codigo = pedido["codigo"]

            if not isinstance(codigo, str):

                return respuesta(
                    "PEDIDO_INVALIDO",
                    "Código de pedido inválido."
                )

            if codigo not in catalogo:

                return respuesta(
                    "PEDIDO_DESCONOCIDO",
                    "Pedido no asociado a la matriz.",
                    codigo=codigo
                )

            if codigo in codigos:

                return respuesta(
                    "PEDIDO_DUPLICADO",
                    "No se admiten pedidos repetidos.",
                    codigo=codigo
                )

            conocido = catalogo[codigo]

            if (
                pedido["recogida"] != conocido["recogida"]
                or pedido["entrega"] != conocido["entrega"]
            ):

                return respuesta(
                    "PUNTO_NO_DISPONIBLE",
                    "El pedido requiere resolución geográfica.",
                    codigo=codigo
                )

            # No permitir cambios silenciosos en el
            # escenario de simulación persistente.

            if normalizar(pedido["tipo"]) != normalizar(
                conocido["tipo"]
            ):

                return respuesta(
                    "DATOS_INCONSISTENTES",
                    "Tipo de alimento diferente al escenario.",
                    codigo=codigo
                )

            preparacion = pedido["preparacion_min"]

            if (
                isinstance(preparacion, bool)
                or not isinstance(
                    preparacion, (int, float)
                )
                or not math.isfinite(preparacion)
                or preparacion < 0
            ):

                return respuesta(
                    "PREPARACION_INVALIDA",
                    "Tiempo de preparación inválido.",
                    codigo=codigo
                )

            if not math.isclose(
                preparacion,
                conocido["preparacion_min"],
                rel_tol=0,
                abs_tol=1e-9
            ):

                return respuesta(
                    "DATOS_INCONSISTENTES",
                    "Preparación diferente al escenario.",
                    codigo=codigo
                )

            codigos.add(codigo)
            seleccion.append(deepcopy(conocido))

        configuracion = deepcopy(config_base)

        configuracion.update({
            "vehiculo": vehiculo,
            "hora_inicio": hora_inicio,
            "pedidos": seleccion
        })

        # Ejecutar el optimizador exacto.
        # El escenario admite como máximo 5 pedidos.

        secuencia_base = [

            punto

            for pedido in seleccion

            for punto in [
                pedido["recogida"],
                pedido["entrega"]
            ]
        ]

        calculo = optimizador.optimizar_exacto(
            matriz,
            orden,
            configuracion,
            reglas,
            motor.evaluar_secuencia,
            secuencia_base
        )

        if not calculo["encontrado"]:

            return respuesta(
                "SIN_RUTA_FACTIBLE",
                "No existe una ruta para las reglas modeladas.",
                metricas=calculo["metricas"]
            )

        resultado = calculo["resultado"]

        # Verificar nuevamente el resultado.

        control = motor.evaluar_secuencia(
            resultado["secuencia"][1:],
            matriz,
            orden,
            configuracion,
            reglas
        )

        if (
            control != resultado
            or not control["factible"]
            or control["pedidos_entregados"]
            != len(seleccion)
        ):

            return respuesta(
                "ERROR_VALIDACION",
                "No se pudo verificar el resultado."
            )

        def hora(minuto):

            total = int(round(minuto * 60))

            dia, total = divmod(total, 86400)
            horas, total = divmod(total, 3600)
            minutos, segundos = divmod(total, 60)

            prefijo = f"D+{dia} " if dia else ""

            return (
                prefijo
                + f"{horas:02d}:"
                + f"{minutos:02d}:"
                + f"{segundos:02d}"
            )

        paradas = []

        for evento in resultado["eventos"]:

            punto = puntos[evento["parada"]]

            paradas.append({
                "orden": evento["orden"],
                "punto": evento["parada"],
                "codigo": evento["codigo"],
                "evento": evento["evento"],
                "direccion": punto.get("direccion"),
                "nodo": punto["nodo"],
                "latitud": punto["latitud"],
                "longitud": punto["longitud"],
                "llegada": hora(
                    evento["llegada_minuto"]
                ),
                "salida": hora(
                    evento["fin_servicio_minuto"]
                ),
                "carga_despues":
                    evento["carga_despues"]
            })

        advertencias = [

            "Cobertura parroquial no certificada.",

            "No se verifica acceso físico "
            "ni circulación particular del vehículo.",

            "Los campos sintéticos no representan "
            "datos operativos confirmados.",

            "Preparación referenciada al inicio "
            "de la simulación.",

            "La ruta no está autorizada "
            "para asignación real."
        ]

        if "E5" in resultado["secuencia"]:

            advertencias.append(
                "E5 utiliza un nodo de acceso provisional."
            )

        # Detectar coexistencia de caliente y helada.

        pedidos_por_codigo = {
            p["codigo"]: p for p in seleccion
        }

        carga = set()

        mezcla_termica = False

        for evento in resultado["eventos"]:

            codigo = evento["codigo"]

            if evento["evento"] == "RECOGIDA":

                carga.add(codigo)

            else:

                carga.remove(codigo)

            tipos = {
                normalizar(
                    pedidos_por_codigo[c]["tipo"]
                )
                for c in carga
            }

            if (
                "caliente" in tipos
                and bool(tipos & {"helada", "helado"})
            ):

                mezcla_termica = True

        if mezcla_termica:

            advertencias.append(
                "Se requiere confirmar la disponibilidad "
                "de compartimentos térmicos separados."
            )

        margenes = []

        for entrega in resultado["entregas"]:

            margen = (
                entrega["limite_min"]
                - entrega["transporte_min"]
            )

            margenes.append({
                "codigo": entrega["codigo"],
                "margen_min": margen
            })

            # Umbral diagnóstico, no regla oficial.

            if margen < 2:

                advertencias.append(
                    f"Margen temporal reducido: "
                    f"{entrega['codigo']}."
                )

        return respuesta(

            "RUTA_SIMULADA",

            "Ruta calculada para el escenario académico.",

            algoritmo="EXACTO_BRANCH_AND_BOUND",

            funcion_objetivo="DISTANCIA_MINIMA",

            secuencia=resultado["secuencia"],

            distancia_total_m=
                resultado["distancia_total_m"],

            distancia_total_km=
                resultado["distancia_total_m"] / 1000,

            distancia_con_carga_km=
                resultado["distancia_con_carga_m"] / 1000,

            distancia_vacia_km=
                resultado["distancia_vacia_m"] / 1000,

            tiempo_total_min=
                resultado["tiempo_total_min"],

            hora_inicio=hora_inicio,

            hora_final=hora(
                resultado["minuto_final"]
            ),

            vehiculo=vehiculo,

            pedidos_entregados=
                resultado["pedidos_entregados"],

            carga_maxima=resultado["carga_maxima"],

            bonos=resultado["bonos"],

            remuneracion_usd=resultado["pago_usd"],

            entregas=resultado["entregas"],

            paradas=paradas,

            margenes=margenes,

            requiere_separacion_termica=mezcla_termica,

            advertencias=advertencias,

            tiempo_calculo_segundos=(
                time.perf_counter() - inicio
            )
        )

    return calcular_ruta_reparto
