
import os
import re
import json
import math
import hashlib
import unicodedata

from pathlib import Path
from datetime import datetime
from zoneinfo import ZoneInfo
from langchain_core.tools import tool


def normalizar(texto):

    texto = unicodedata.normalize(
        "NFKC", texto
    )

    return " ".join(
        texto.casefold().split()
    )


def numero_valido(valor):

    return (
        type(valor) in {int, float}
        and math.isfinite(valor)
        and valor >= 0
    )


def crear_tool_accion(
    directorio,
    ruta_validada,
    ruta_id,
    escenario
):

    directorio = Path(directorio)

    directorio.mkdir(
        parents=True,
        exist_ok=True
    )

    # Recuperar los pedidos desde el
    # escenario matemático, no desde el LLM.

    catalogo = {
        pedido["codigo"]: pedido
        for pedido in escenario["pedidos"]
    }

    paradas = ruta_validada["paradas"]

    pedidos_ruta = {

        parada["codigo"]

        for parada in paradas

        if parada["evento"] == "ENTREGA"
    }

    if not pedidos_ruta:

        raise ValueError(
            "La ruta no contiene entregas."
        )

    if not pedidos_ruta.issubset(catalogo):

        raise ValueError(
            "Pedidos fuera del catálogo."
        )

    if (
        ruta_validada.get("estado")
        != "RUTA_SIMULADA"
        or ruta_validada.get(
            "asignacion_real_autorizada"
        ) is not False
    ):

        raise ValueError(
            "Ruta no autorizada para simulación."
        )

    for campo in [
        "distancia_total_km",
        "tiempo_total_min",
        "remuneracion_usd"
    ]:

        if not numero_valido(
            ruta_validada.get(campo)
        ):

            raise ValueError(
                f"Métrica inválida: {campo}"
            )

    def respuesta(estado, mensaje, **datos):

        return json.dumps({

            "estado": estado,

            "mensaje": mensaje,

            "modo": "SIMULACION_ACADEMICA",

            "asignacion_real_autorizada": False,

            **datos

        }, ensure_ascii=False, allow_nan=False)

    @tool
    def registrar_jornada(
        repartidor: str = "",
        vehiculo: str = "",
        ruta_referencia: str = "",
        codigos_pedidos: list[str] | None = None,
        confirmar_registro: bool = False
    ) -> str:
        """Registra una jornada académica de reparto.

        Requiere repartidor, vehículo, referencia de
        ruta y códigos de pedidos de la ruta validada.

        El registro se guarda en TXT y JSON.
        Las métricas proceden del motor matemático.
        confirmar_registro debe ser True para guardar.
        No permite operaciones reales.
        """

        codigos_pedidos = (
            []
            if codigos_pedidos is None
            else codigos_pedidos
        )

        faltantes = []

        for nombre, valor in [
            ("repartidor", repartidor),
            ("vehiculo", vehiculo),
            ("ruta_referencia", ruta_referencia)
        ]:

            if not isinstance(valor, str):
                faltantes.append(nombre)

            elif not valor.strip():
                faltantes.append(nombre)

        if not codigos_pedidos:
            faltantes.append(
                "codigos_pedidos"
            )

        if faltantes:

            return respuesta(

                "DATOS_INCOMPLETOS",

                "Faltan datos obligatorios.",

                campos_faltantes=faltantes
            )

        repartidor = repartidor.strip()

        if (
            len(repartidor) > 100
            or any(
                ord(c) < 32
                for c in repartidor
            )
        ):

            return respuesta(
                "REPARTIDOR_INVALIDO",
                "Nombre de repartidor no conforme."
            )

        vehiculo = normalizar(vehiculo)

        if vehiculo not in {
            "moto",
            "bicicleta"
        }:

            return respuesta(
                "VEHICULO_INVALIDO",
                "Vehículo no admitido."
            )

        if vehiculo != normalizar(
            ruta_validada["vehiculo"]
        ):

            return respuesta(

                "VEHICULO_NO_COINCIDE",

                "Debe recalcularse la ruta "
                "para el vehículo solicitado."
            )

        if ruta_referencia != ruta_id:

            return respuesta(

                "RUTA_DESCONOCIDA",

                "Referencia de ruta no disponible."
            )

        if not isinstance(
            codigos_pedidos, list
        ) or not all(
            isinstance(c, str)
            for c in codigos_pedidos
        ):

            return respuesta(

                "PEDIDOS_INVALIDOS",

                "Lista de pedidos incompatible."
            )

        if len(codigos_pedidos) != len(
            set(codigos_pedidos)
        ):

            return respuesta(

                "PEDIDOS_DUPLICADOS",

                "La solicitud contiene duplicados."
            )

        if set(codigos_pedidos) != pedidos_ruta:

            return respuesta(

                "PEDIDOS_NO_COINCIDEN",

                "Los pedidos no corresponden "
                "a la ruta validada.",

                pedidos_faltantes=sorted(
                    pedidos_ruta
                    - set(codigos_pedidos)
                ),

                pedidos_no_asociados=sorted(
                    set(codigos_pedidos)
                    - pedidos_ruta
                )
            )

        if confirmar_registro is not True:

            return respuesta(

                "CONFIRMACION_REQUERIDA",

                "Se requiere autorización "
                "para guardar la jornada simulada."
            )

        # Identificador determinista:
        # evita duplicar el mismo registro.

        identidad = {

            "repartidor":
                normalizar(repartidor),

            "vehiculo": vehiculo,

            "ruta": ruta_id,

            "pedidos":
                sorted(codigos_pedidos)
        }

        registro_id = (

            "JRN-"

            + hashlib.sha256(
                json.dumps(
                    identidad,
                    sort_keys=True,
                    ensure_ascii=False
                ).encode("utf-8")
            ).hexdigest()[:20].upper()
        )

        archivo_txt = directorio / (
            registro_id + ".txt"
        )

        archivo_json = directorio / (
            registro_id + ".json"
        )

        if (
            archivo_txt.exists()
            or archivo_json.exists()
        ):

            if (
                archivo_txt.is_file()
                and archivo_json.is_file()
            ):

                existente = json.loads(
                    archivo_json.read_text(
                        encoding="utf-8"
                    )
                )

                hash_txt = hashlib.sha256(
                    archivo_txt.read_bytes()
                ).hexdigest()

                if (
                    existente.get("registro_id")
                    == registro_id
                    and existente.get("identidad")
                    == identidad
                    and existente.get("sha256_txt")
                    == hash_txt
                ):

                    return respuesta(

                        "REGISTRO_DUPLICADO",

                        "La jornada ya fue registrada.",

                        registro_id=registro_id
                    )

            return respuesta(

                "REGISTRO_INCONSISTENTE",

                "Existe un registro incompleto "
                "o con integridad no conforme."
            )

        # Recuperar restaurantes y direcciones
        # desde fuentes persistentes.

        detalle_pedidos = []

        for codigo in sorted(pedidos_ruta):

            entrega = next(

                parada

                for parada in paradas

                if parada["codigo"] == codigo
                and parada["evento"] == "ENTREGA"
            )

            detalle_pedidos.append({

                "codigo": codigo,

                "restaurante":
                    catalogo[codigo]["restaurante"],

                "direccion_entrega":
                    entrega["direccion"]
            })

        registro = {

            "registro_id": registro_id,

            "fecha_registro": datetime.now(
                ZoneInfo("America/Guayaquil")
            ).isoformat(),

            "modo": "SIMULACION_ACADEMICA",

            "estado": "REGISTRADO_SIMULACION",

            "identidad": identidad,

            "repartidor": repartidor,

            "vehiculo": vehiculo,

            "ruta_referencia": ruta_id,

            "pedidos": detalle_pedidos,

            "secuencia":
                ruta_validada["secuencia"],

            "distancia_km":
                ruta_validada["distancia_total_km"],

            "tiempo_min":
                ruta_validada["tiempo_total_min"],

            "remuneracion_usd":
                ruta_validada["remuneracion_usd"],

            "pedidos_entregados_simulados":
                len(pedidos_ruta),

            "requiere_separacion_termica":
                ruta_validada.get(
                    "requiere_separacion_termica"
                ),

            "advertencias":
                ruta_validada.get(
                    "advertencias", []
                ),

            "cobertura_validada": False,

            "asignacion_real_autorizada": False
        }

        lineas = [

            "RAPIANDES AI - REGISTRO DE JORNADA",

            "SIMULACION ACADEMICA",

            "=" * 60,

            f"Registro: {registro_id}",

            f"Fecha: {registro['fecha_registro']}",

            f"Repartidor: {repartidor}",

            f"Vehículo: {vehiculo}",

            f"Ruta: {ruta_id}",

            "",

            "PEDIDOS"
        ]

        for pedido in detalle_pedidos:

            lineas.append(

                f"{pedido['codigo']} | "
                f"{pedido['restaurante']} | "
                f"{pedido['direccion_entrega']}"
            )

        lineas.extend([

            "",

            "SECUENCIA DE PARADAS",

            " -> ".join(
                registro["secuencia"]
            ),

            "",

            f"Distancia km: "
            f"{registro['distancia_km']:.6f}",

            f"Tiempo min: "
            f"{registro['tiempo_min']:.6f}",

            f"Remuneración USD: "
            f"{registro['remuneracion_usd']:.2f}",

            "",

            "ADVERTENCIAS",

            *registro["advertencias"],

            "",

            "NO AUTORIZADO PARA REPARTO REAL"
        ])

        contenido_txt = (
            "\n".join(lineas) + "\n"
        )

        registro["sha256_txt"] = hashlib.sha256(
            contenido_txt.encode("utf-8")
        ).hexdigest()

        contenido_json = json.dumps(
            registro,
            indent=4,
            ensure_ascii=False,
            allow_nan=False
        )

        # Crear sin sobrescribir archivos existentes.

        txt_creado = False
        json_creado = False

        try:

            with archivo_txt.open(
                "x", encoding="utf-8"
            ) as archivo:

                txt_creado = True
                archivo.write(contenido_txt)

            with archivo_json.open(
                "x", encoding="utf-8"
            ) as archivo:

                json_creado = True
                archivo.write(contenido_json)

        except Exception:

            # Revertir únicamente archivos
            # creados por esta operación.

            if txt_creado:
                archivo_txt.unlink(
                    missing_ok=True
                )

            if json_creado:
                archivo_json.unlink(
                    missing_ok=True
                )

            raise

        if hashlib.sha256(
            archivo_txt.read_bytes()
        ).hexdigest() != registro["sha256_txt"]:

            return respuesta(

                "ERROR_INTEGRIDAD",

                "El archivo requiere revisión."
            )

        return respuesta(

            "REGISTRO_SIMULADO",

            "Jornada académica registrada.",

            registro_id=registro_id,

            archivo_txt=str(archivo_txt),

            archivo_json=str(archivo_json),

            sha256_txt=registro["sha256_txt"],

            distancia_km=registro["distancia_km"],

            tiempo_min=registro["tiempo_min"],

            remuneracion_usd=
                registro["remuneracion_usd"]
        )

    return registrar_jornada
