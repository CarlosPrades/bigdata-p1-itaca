import os
from io import BytesIO

import boto3
import pyarrow as pa
import pyarrow.parquet as pq

from botocore.client import Config
from catalogo import obtener_catalogo, NAMESPACE


# Configuración de los datos de origen y destino.
BUCKET = "datalake"

PREFIJO = "staged/itaca/calificaciones/"

NOMBRE_TABLA = f"{NAMESPACE}.calificaciones"


# Cliente S3 para leer los Parquet de staged.
s3 = boto3.client(
    "s3",
    endpoint_url="http://localhost:9000",
    aws_access_key_id=os.environ["MINIO_ROOT_USER"],
    aws_secret_access_key=os.environ["MINIO_ROOT_PASSWORD"],
    config=Config(signature_version="s3v4"),
    region_name="us-east-1",
)


def leer_calificaciones() -> pa.Table:
    """Lee y concatena las particiones Parquet de calificaciones."""

    tablas = []

    # Localizamos los archivos Parquet de staged.
    paginador = s3.get_paginator("list_objects_v2")

    paginas = paginador.paginate(
        Bucket=BUCKET,
        Prefix=PREFIJO
    )

    for pagina in paginas:

        for objeto in pagina.get("Contents", []):

            clave = objeto["Key"]

            # Procesamos únicamente archivos Parquet.
            if not clave.endswith(".parquet"):
                continue

            # Recuperamos el archivo desde S3.
            respuesta = s3.get_object(
                Bucket=BUCKET,
                Key=clave
            )

            contenido = respuesta["Body"].read()

            # Convertimos el Parquet en una tabla Arrow.
            buffer = BytesIO(contenido)

            tabla = pq.read_table(buffer)

            # Guardamos cada tabla para su posterior unión.
            tablas.append(tabla)

            print(f"{clave}: {tabla.num_rows} registros")

    if not tablas:
        raise ValueError(
            "No se encontraron archivos Parquet de calificaciones"
        )

    # Unificamos las particiones de los diferentes años.
    return pa.concat_tables(tablas)


def main():

    catalogo = obtener_catalogo()

    try:

        # Evitamos duplicar una carga inicial ya realizada.
        if catalogo.table_exists(NOMBRE_TABLA):

            print(f"La tabla {NOMBRE_TABLA} ya existe.")
            return

        # Leemos los datos de la zona staged.
        datos = leer_calificaciones()

        print(f"\nTotal de registros: {datos.num_rows}")

        print("\nEsquema de la tabla:")
        print(datos.schema)

        # Validamos el volumen de la carga inicial de esta práctica.
        if datos.num_rows != 106814:
            raise ValueError(
                "El número de registros no coincide con la ingesta"
            )

        # Creamos la tabla y cargamos los datos en una transacción.
        with catalogo.create_table_transaction(
            NOMBRE_TABLA,
            schema=datos.schema
        ) as transaccion:

            transaccion.append(datos)

        # Recuperamos la tabla registrada en Iceberg.
        tabla = catalogo.load_table(NOMBRE_TABLA)

        # Comprobamos los resultados.
        total_iceberg = tabla.scan().count()

        if total_iceberg != datos.num_rows:
            raise ValueError(
                "El número de registros de Iceberg es incorrecto"
            )

        print("\nTabla Iceberg creada correctamente.")
        print(f"Nombre: {NOMBRE_TABLA}")
        print(f"Ubicación: {tabla.location()}")
        print(f"Registros: {total_iceberg}")
        print(f"Snapshot inicial: {tabla.current_snapshot().snapshot_id}")

    finally:

        catalogo.close()


if __name__ == "__main__":
    main()