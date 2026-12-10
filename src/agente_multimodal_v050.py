
import re
import json
import time
import base64
import hashlib

from pathlib import Path

from PIL import Image

from langchain_core.messages import (
    SystemMessage,
    HumanMessage
)


CAMPOS = {
    "codigo_pedido",
    "restaurante",
    "productos",
    "tipo_alimento",
    "preparacion_min",
    "direccion_entrega",
    "referencia",
    "telefono",
    "observaciones"
}


def extraer_texto_respuesta(mensaje):

    contenido = mensaje.content

    if isinstance(contenido, str):

        return contenido.strip()

    if isinstance(contenido, list):

        textos = [

            bloque["text"]

            for bloque in contenido

            if isinstance(bloque, dict)
            and bloque.get("type") == "text"
            and isinstance(
                bloque.get("text"), str
            )
        ]

        return "\n".join(textos).strip()

    raise ValueError(
        "Respuesta del modelo incompatible."
    )


def leer_json_estricto(texto):

    texto = texto.strip()

    # Admitir únicamente un bloque JSON
    # completo o JSON sin formato Markdown.

    bloque = re.fullmatch(
        r"```(?:json)?\s*(.*?)\s*```",
        texto,
        flags=re.DOTALL | re.IGNORECASE
    )

    if bloque:

        texto = bloque.group(1)

    def sin_duplicados(pares):

        resultado = {}

        for clave, valor in pares:

            if clave in resultado:

                raise ValueError(
                    "Clave JSON duplicada."
                )

            resultado[clave] = valor

        return resultado

    def constante_invalida(valor):

        raise ValueError(
            "Constante JSON no permitida."
        )

    datos = json.loads(
        texto,
        object_pairs_hook=sin_duplicados,
        parse_constant=constante_invalida
    )

    if not isinstance(datos, dict):

        raise ValueError(
            "Se esperaba un objeto JSON."
        )

    if set(datos) != CAMPOS:

        raise ValueError(
            "Campos JSON incompatibles."
        )

    return datos


def validar_comanda(datos):

    errores = []

    campos_texto = [
        "codigo_pedido",
        "restaurante",
        "tipo_alimento",
        "direccion_entrega",
        "referencia",
        "telefono"
    ]

    for campo in campos_texto:

        valor = datos[campo]

        if valor is not None and (
            not isinstance(valor, str)
            or not valor.strip()
        ):

            errores.append(
                f"Tipo inválido: {campo}"
            )

    preparacion = datos["preparacion_min"]

    if preparacion is not None and (
        type(preparacion) is not int
        or preparacion < 0
    ):

        errores.append(
            "Preparación inválida."
        )

    productos = datos["productos"]

    if not isinstance(productos, list):

        errores.append(
            "Productos debe ser una lista."
        )

    else:

        for i, producto in enumerate(productos):

            if (
                not isinstance(producto, dict)
                or set(producto) != {
                    "nombre", "cantidad"
                }
            ):

                errores.append(
                    f"Producto {i} inválido."
                )

                continue

            nombre = producto["nombre"]

            cantidad = producto["cantidad"]

            if nombre is not None and (
                not isinstance(nombre, str)
                or not nombre.strip()
            ):

                errores.append(
                    f"Nombre inválido: producto {i}"
                )

            if cantidad is not None and (
                type(cantidad) is not int
                or cantidad <= 0
            ):

                errores.append(
                    f"Cantidad inválida: producto {i}"
                )

    observaciones = datos["observaciones"]

    if (
        not isinstance(observaciones, list)
        or not all(
            isinstance(x, str)
            for x in observaciones
        )
    ):

        errores.append(
            "Observaciones incompatibles."
        )

    obligatorios = [
        "codigo_pedido",
        "restaurante",
        "tipo_alimento",
        "preparacion_min",
        "direccion_entrega",
        "telefono"
    ]

    faltantes = [

        campo

        for campo in obligatorios

        if datos[campo] is None
    ]

    if isinstance(productos, list):

        if not productos:

            faltantes.append("productos")

        else:

            for i, producto in enumerate(productos):

                if isinstance(producto, dict):

                    for campo in ["nombre", "cantidad"]:

                        if producto.get(campo) is None:

                            faltantes.append(
                                f"productos[{i}].{campo}"
                            )

    return {
        "estructura_valida": not errores,
        "errores": errores,
        "campos_faltantes": faltantes,
        "datos_completos":
            not errores and not faltantes,
        "confirmacion_humana_requerida": True,
        "autorizado_registro": False,
        "autorizado_asignacion_real": False
    }


def leer_comanda_imagen(
    ruta_imagen,
    llm,
    system_prompt
):

    inicio = time.perf_counter()

    ruta_imagen = Path(ruta_imagen)

    if not ruta_imagen.is_file():

        raise FileNotFoundError(
            "Imagen no disponible."
        )

    if not 0 < ruta_imagen.stat().st_size <= (
        10 * 1024 * 1024
    ):

        raise ValueError(
            "Tamaño de imagen no permitido."
        )

    with Image.open(ruta_imagen) as imagen:

        if (
            imagen.format != "PNG"
            or imagen.width * imagen.height
            > 20_000_000
        ):

            raise ValueError(
                "Imagen no admitida."
            )

        imagen.verify()

    contenido = ruta_imagen.read_bytes()

    imagen_base64 = base64.b64encode(
        contenido
    ).decode("ascii")

    mensaje = HumanMessage(
        content=[
            {
                "type": "text",
                "text": (
                    "Lee la comanda de esta imagen "
                    "y devuelve únicamente el JSON "
                    "según el esquema establecido."
                )
            },
            {
                "type": "image_url",
                "image_url": {
                    "url": (
                        "data:image/png;base64,"
                        + imagen_base64
                    )
                }
            }
        ]
    )

    respuesta = llm.invoke([
        SystemMessage(content=system_prompt),
        mensaje
    ])

    texto = extraer_texto_respuesta(
        respuesta
    )

    datos = leer_json_estricto(texto)

    validacion = validar_comanda(datos)

    tokens = respuesta.usage_metadata or {}

    return {
        "estado": (
            "EXTRACCION_PENDIENTE_REVISION"
            if validacion["estructura_valida"]
            else "ESTRUCTURA_NO_CONFORME"
        ),
        "archivo": ruta_imagen.name,
        "sha256_imagen": hashlib.sha256(
            contenido
        ).hexdigest(),
        "datos": datos,
        "validacion": validacion,
        "tokens_llm": {
            "input_tokens": tokens.get(
                "input_tokens"
            ),
            "output_tokens": tokens.get(
                "output_tokens"
            ),
            "total_tokens": tokens.get(
                "total_tokens"
            )
        },
        "tiempo_segundos": round(
            time.perf_counter() - inicio,
            6
        ),
        "autorizado_registro": False,
        "autorizado_asignacion_real": False
    }
