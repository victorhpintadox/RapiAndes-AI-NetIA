
import os
import sys
import json
import math

from pathlib import Path

import chromadb


def consultar(root, solicitud):

    tipo = solicitud["tipo"]

    colecciones = {

        "normativa": (
            "rapiandes_normativa_v1", 19
        ),

        "lugares": (
            "rapiandes_lugares_v1", 120
        )
    }

    if tipo not in colecciones:

        raise ValueError(
            "Colección no admitida."
        )

    nombre, cantidad = colecciones[tipo]

    vector = solicitud["vector"]

    if (

        not isinstance(vector, list)

        or len(vector) != 3072

        or not all(

            type(x) in {int, float}
            and math.isfinite(x)

            for x in vector
        )

        or not any(vector)
    ):

        raise ValueError(
            "Vector de consulta inválido."
        )

    ruta_db = (

        root / "04_bases_vectoriales"
        / tipo / "chromadb"
    )

    if not (
        ruta_db / "chroma.sqlite3"
    ).is_file():

        raise FileNotFoundError(
            "Base vectorial no disponible."
        )

    cliente = chromadb.PersistentClient(
        path=str(ruta_db)
    )

    coleccion = cliente.get_collection(

        name=nombre,

        embedding_function=None
    )

    if coleccion.count() != cantidad:

        raise ValueError(
            "Cantidad de registros no conforme."
        )

    metadata = coleccion.metadata or {}

    if (

        metadata.get("modelo")
        != "gemini-embedding-2-preview"

        or metadata.get("dimension") != 3072

        or metadata.get("metrica") != "cosine"
    ):

        raise ValueError(
            "Configuración vectorial no conforme."
        )

    datos = coleccion.query(

        query_embeddings=[vector],

        n_results=3,

        include=[
            "documents",
            "metadatas",
            "distances"
        ]
    )

    fragmentos = []

    for identificador, documento, meta, distancia in zip(

        datos["ids"][0],

        datos["documents"][0],

        datos["metadatas"][0],

        datos["distances"][0]
    ):

        distancia = float(distancia)

        if not math.isfinite(distancia):

            raise ValueError(
                "Distancia vectorial inválida."
            )

        similitud = max(
            -1.0,
            min(1.0, 1.0 - distancia)
        )

        fragmentos.append({

            "id": identificador,

            "contenido": documento,

            "metadata": meta,

            "similitud_coseno": similitud
        })

    return {

        "estado": "CONSULTA_OK",

        "coleccion": nombre,

        "top_k": 3,

        "fragmentos": fragmentos
    }


if __name__ == "__main__":

    solicitud = json.load(sys.stdin)

    resultado = consultar(
        Path(sys.argv[1]),
        solicitud
    )

    print(
        json.dumps(
            resultado,
            ensure_ascii=False,
            allow_nan=False
        )
    )
