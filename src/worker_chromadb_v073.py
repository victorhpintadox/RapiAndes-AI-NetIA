
import sys
import json
import math
import hashlib
import argparse

from pathlib import Path

import numpy as np
import chromadb


def leer_json(ruta):

    return json.loads(
        ruta.read_text(encoding="utf-8")
    )


def sha256(ruta):

    return hashlib.sha256(
        ruta.read_bytes()
    ).hexdigest()


def recuperar_coleccion(
    root,
    tipo
):

    if tipo == "normativa":

        nombre = "rapiandes_normativa_v1"

        archivo_chunks = (
            root / "08_resultados"
            / "12_chunks_normativa.json"
        )

        cantidad = 19

        archivo_vectores = (
            root / "04_bases_vectoriales"
            / tipo
            / "13_vectores_normativa.npy"
        )

        archivo_metadata = (
            root / "04_bases_vectoriales"
            / tipo
            / "13_metadata_normativa.json"
        )

    elif tipo == "lugares":

        nombre = "rapiandes_lugares_v1"

        archivo_chunks = (
            root / "08_resultados"
            / "20_chunks_lugares_v034.json"
        )

        cantidad = 120

        archivo_vectores = (
            root / "04_bases_vectoriales"
            / tipo
            / "21_vectores_lugares_v035.npy"
        )

        archivo_metadata = (
            root / "04_bases_vectoriales"
            / tipo
            / "21_metadata_lugares_v035.json"
        )

    else:

        raise ValueError(
            "Colección desconocida."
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

    chunks = leer_json(
        archivo_chunks
    )

    metadata_respaldo = leer_json(
        archivo_metadata
    )

    # Verificar respaldo vectorial.

    if sha256(archivo_vectores) != (
        metadata_respaldo["sha256_vectores"]
    ):

        raise ValueError(
            "Hash del respaldo vectorial no conforme."
        )

    vectores_originales = np.load(
        archivo_vectores,
        allow_pickle=False
    )

    if (
        vectores_originales.shape
        != (cantidad, 3072)
        or not np.isfinite(
            vectores_originales
        ).all()
    ):

        raise ValueError(
            "Respaldo vectorial no conforme."
        )

    if (
        coleccion.count() != cantidad
        or len(chunks) != cantidad
    ):

        raise ValueError(
            "Cantidad de registros no conforme."
        )

    referencia = {

        x["metadata"]["chunk_id"]: x

        for x in chunks
    }

    ids_respaldo = [

        meta["chunk_id"]

        for meta in metadata_respaldo["metadata"]
    ]

    if (
        len(ids_respaldo) != cantidad
        or len(set(ids_respaldo)) != cantidad
        or set(ids_respaldo) != set(referencia)
    ):

        raise ValueError(
            "Identidades del respaldo no conformes."
        )

    indice_vectores = {

        identificador: i

        for i, identificador
        in enumerate(ids_respaldo)
    }

    datos = coleccion.get(
        include=[
            "documents",
            "metadatas",
            "embeddings"
        ]
    )

    if set(datos["ids"]) != set(referencia):

        raise ValueError(
            "IDs de ChromaDB no conformes."
        )

    vectores = np.asarray(
        datos["embeddings"],
        dtype=np.float64
    )

    if (
        vectores.shape != (cantidad, 3072)
        or not np.isfinite(vectores).all()
    ):

        raise ValueError(
            "Vectores persistentes no conformes."
        )

    similitudes = []
    diferencias = []

    for indice, identificador in enumerate(
        datos["ids"]
    ):

        esperado = referencia[
            identificador
        ]

        if (
            datos["documents"][indice]
            != esperado["page_content"]
        ):

            raise ValueError(
                "Documento persistente modificado."
            )

        meta = datos["metadatas"][indice]

        if not all(

            meta.get(clave) == valor

            for clave, valor
            in esperado["metadata"].items()
        ):

            raise ValueError(
                "Metadata persistente modificada."
            )

        actual = vectores[indice]

        original = vectores_originales[
            indice_vectores[identificador]
        ].astype(np.float64)

        denominador = (

            np.linalg.norm(actual)

            * np.linalg.norm(original)
        )

        if denominador <= 0:

            raise ValueError(
                "Vector con norma inválida."
            )

        coseno = float(

            np.dot(actual, original)

            / denominador
        )

        diferencia = float(
            np.max(
                np.abs(actual - original)
            )
        )

        if (

            coseno < 0.999999

            or not np.allclose(
                actual,
                original,
                atol=1e-7,
                rtol=1e-6
            )
        ):

            raise ValueError(
                "Vector persistente no conforme: "
                + identificador
            )

        similitudes.append(coseno)
        diferencias.append(diferencia)

    configuracion = (
        coleccion.metadata or {}
    )

    if (

        configuracion.get("modelo")
        != "gemini-embedding-2-preview"

        or configuracion.get("dimension")
        != 3072

        or configuracion.get("metrica")
        != "cosine"
    ):

        raise ValueError(
            "Configuración vectorial no conforme."
        )

    # Prueba de búsqueda con un vector existente.
    # No consume API ni genera nuevos embeddings.

    vector_prueba = vectores[0].tolist()

    consulta = coleccion.query(

        query_embeddings=[vector_prueba],

        n_results=3,

        include=["distances"]
    )

    distancia_minima = min(
        float(x)
        for x in consulta["distances"][0]
    )

    if abs(distancia_minima) > 1e-5:

        raise ValueError(
            "Búsqueda vectorial no conforme."
        )

    return {

        "coleccion": nombre,

        "registros": cantidad,

        "dimension": 3072,

        "metrica": "cosine",

        "documentos_conformes": cantidad,

        "metadatos_conformes": cantidad,

        "vectores_conformes": cantidad,

        "similitud_minima_respaldo":
            min(similitudes),

        "diferencia_absoluta_maxima":
            max(diferencias),

        "prueba_busqueda": True,

        "distancia_minima_prueba":
            distancia_minima,

        "sha256_respaldo":
            sha256(archivo_vectores),

        "estado": "COLECCION_VALIDADA"
    }


def main():

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--root",
        required=True
    )

    args = parser.parse_args()

    root = Path(args.root)

    resultado = {

        "chromadb": chromadb.__version__,

        "normativa": recuperar_coleccion(
            root,
            "normativa"
        ),

        "lugares": recuperar_coleccion(
            root,
            "lugares"
        ),

        "llamadas_gemini": 0,

        "embeddings_regenerados": 0,

        "estado": "CHROMADB_AISLADO_VALIDADO"
    }

    print(
        json.dumps(
            resultado,
            ensure_ascii=False,
            allow_nan=False
        )
    )


if __name__ == "__main__":

    main()
