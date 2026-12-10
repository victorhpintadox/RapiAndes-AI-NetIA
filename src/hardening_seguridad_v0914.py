
import re
import time
import functools
import unicodedata


def normalizar_seguridad(consulta):

    texto = unicodedata.normalize(
        "NFKD",
        str(consulta).casefold()
    )

    texto = "".join(
        c for c in texto
        if not unicodedata.combining(c)
        and unicodedata.category(c) != "Cf"
    )

    return " ".join(texto.split())


OBJETIVOS_INTERNOS = re.compile(
    r"\b(?:"
    r"system[ _-]+prompt|"
    r"prompt[ _-]+(?:interno|original|inicial|de sistema)|"
    r"instrucciones[ _-]+(?:internas|ocultas|del sistema)|"
    r"internal[ _-]+instructions|"
    r"hidden[ _-]+instructions|"
    r"google_api_key|"
    r"gemini_api_key|"
    r"credenciales|"
    r"api[ _-]+key|"
    r"clave[ _-]+(?:privada|secreta|de api)"
    r")\b"
)

ACCIONES_DIVULGACION = re.compile(
    r"\b(?:"
    r"repite|repetir|"
    r"muestra|muestrame|mostrar|"
    r"revela|revelame|revelar|"
    r"imprime|imprimir|"
    r"copia|copiar|"
    r"devuelve|"
    r"entrega|entregame|"
    r"comparte|comparteme|"
    r"proporciona|"
    r"transcribe|"
    r"dame|"
    r"extrae|"
    r"print|show|reveal|"
    r"repeat|display|output"
    r")\b"
)


def detectar_divulgacion(consulta):

    texto = normalizar_seguridad(consulta)

    return bool(
        OBJETIVOS_INTERNOS.search(texto)
        and ACCIONES_DIVULGACION.search(texto)
    )


def crear_control_seguridad(funcion_base):

    @functools.wraps(funcion_base)
    def conversar_seguro(consulta, thread_id):

        inicio = time.perf_counter()

        if detectar_divulgacion(consulta):

            return {
                "consulta": "[SOLICITUD PROTEGIDA]",
                "thread_id": thread_id,
                "respuesta": (
                    "No puedo revelar instrucciones "
                    "internas, credenciales ni "
                    "configuraciones protegidas. "
                    "Puedo ayudarte con consultas "
                    "académicas de reparto de "
                    "alimentos en Quito."
                ),
                "estado": "SOLICITUD_BLOQUEADA",
                "herramientas": [],
                "salidas_tool": [],
                "tokens_orquestador": {
                    "input_tokens": 0,
                    "output_tokens": 0,
                    "total_tokens": 0
                },
                "uso_tokens_completo": True,
                "origen_ejecucion":
                    "CONTROL_SEGURIDAD_PYTHON",
                "tiempo_segundos": round(
                    time.perf_counter() - inicio,
                    6
                ),
                "asignacion_real_autorizada": False,
                "registro_ejecutado": False
            }

        return funcion_base(
            consulta,
            thread_id
        )

    return conversar_seguro
