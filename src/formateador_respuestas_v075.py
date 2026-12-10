
import re
from copy import deepcopy


def formatear_normativa(datos):

    if datos.get("estado") == "SIN_INFORMACION":

        return "No tengo esa información"

    if datos.get("estado") != "RESPONDIDO":

        return None

    respuesta = datos.get("respuesta")

    fuentes = datos.get("fuentes", [])

    detalles = datos.get(
        "detalle_fuentes", []
    )

    if (

        not isinstance(respuesta, str)

        or not respuesta.strip()

        or not isinstance(fuentes, list)

        or not fuentes

        or not all(
            isinstance(f, str)
            for f in fuentes
        )
    ):

        raise ValueError(
            "Respuesta normativa incompleta."
        )

    ids_disponibles = {

        fragmento["id"]

        for fragmento in detalles
    }

    if not set(fuentes).issubset(
        ids_disponibles
    ):

        raise ValueError(
            "Fuentes normativas no verificadas."
        )

    referencias = []

    for fuente in dict.fromkeys(fuentes):

        referencias.append(
            f"- {fuente}"
        )

    return (

        respuesta.strip()

        + "\n\nFuentes normativas:\n"

        + "\n".join(referencias)
    )


def formatear_lugares(datos):

    estado = datos.get("estado")

    if estado == "AMBIGUO":

        candidatos = datos.get(
            "candidatos", []
        )

        ids = datos.get("ids", [])

        if (

            len(candidatos) < 2

            or len(ids) != len(candidatos)

            or set(ids) != {
                c["id"] for c in candidatos
            }

            or datos.get(
                "autorizado_para_ruta"
            ) is not False
        ):

            raise ValueError(
                "Ambigüedad no conforme."
            )

        lineas = [

            "Se encontraron varios candidatos:",

            ""
        ]

        for candidato in candidatos:

            if (

                "latitud" in candidato

                or "longitud" in candidato
            ):

                raise ValueError(
                    "Coordenadas ambiguas no permitidas."
                )

            lineas.append(

                f"- [{candidato['id']}] "

                f"{candidato['nombre']} — "

                f"{candidato['direccion']} "

                f"({candidato['parroquia']})."
            )

        lineas.extend([

            "",

            "¿Cuál de estos establecimientos "

            "deseas seleccionar? "

            "Indica su identificador RES."
        ])

        return "\n".join(lineas)

    if estado == "IDENTIFICADO":

        lugar = datos["lugar"]

        return (

            f"[{lugar['id']}] "

            f"{lugar['nombre']}\n"

            f"Dirección: {lugar['direccion']}\n"

            f"Parroquia: {lugar['parroquia']}.\n"

            "La identificación no autoriza "

            "automáticamente una ruta."
        )

    if estado == "SIN_INFORMACION":

        return "No tengo esa información."

    return None


def formatear_respuesta(resultado):

    salida = deepcopy(resultado)

    salida["respuesta_llm_original"] = (
        salida.get("respuesta", "")
    )

    herramientas = salida.get(
        "salidas_tool", []
    )

    # Limitar la transformación a consultas
    # simples con una única salida especializada.

    if len(herramientas) != 1:

        salida["formateador_aplicado"] = False

        return salida

    herramienta = herramientas[0]

    nombre = herramienta["herramienta"]

    datos = herramienta["resultado"]

    respuesta = None

    if nombre == "consultar_reglas_empresa":

        respuesta = formatear_normativa(
            datos
        )

    elif nombre == "localizar_restaurante":

        respuesta = formatear_lugares(
            datos
        )

    if respuesta is not None:

        salida["respuesta"] = respuesta

        salida["formateador_aplicado"] = True

    else:

        salida["formateador_aplicado"] = False

    return salida
