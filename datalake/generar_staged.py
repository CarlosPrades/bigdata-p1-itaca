import json
import os
from io import BytesIO
from pathlib import Path

import boto3
import pyarrow as pa
import pyarrow.parquet as pq

from botocore.client import Config
from dotenv import load_dotenv


# Directorio raíz del proyecto y variables de entorno.
BASE = Path(__file__).resolve().parent.parent
load_dotenv(BASE / ".env")


BUCKET = "datalake"

TABLAS = (
    "alumnos",
    "cursos",
    "contenidos",
    "calificaciones"
)


# Cliente S3.
s3 = boto3.client(
    "s3",
    endpoint_url="http://localhost:9000",
    aws_access_key_id=os.environ["MINIO_ROOT_USER"],
    aws_secret_access_key=os.environ["MINIO_ROOT_PASSWORD"],
    config=Config(signature_version="s3v4"),
    region_name="us-east-1",
)


def main():

    # Procesamos cada tabla de manera independiente.
    for tabla in TABLAS:

        prefijo = f"raw/itaca/{tabla}/"

        print(f"\nProcesando tabla: {tabla}")

        # Acumuladores por tabla.
        total_json = 0
        total_parquet = 0
        total_registros = 0
        total_particiones = 0

        # Localizamos los objetos de la zona raw.
        paginador = s3.get_paginator("list_objects_v2")

        paginas = paginador.paginate(
            Bucket=BUCKET,
            Prefix=prefijo
        )

        for pagina in paginas:

            for objeto in pagina.get("Contents", []):

                clave_raw = objeto["Key"]

                # Procesamos únicamente archivos JSON.
                if not clave_raw.endswith(".json"):
                    continue

                # Recuperamos el JSON desde S3.
                respuesta = s3.get_object(
                    Bucket=BUCKET,
                    Key=clave_raw
                )

                contenido_json = respuesta["Body"].read()

                registros = json.loads(contenido_json)

                # Validamos que existe una lista de registros.
                if not isinstance(registros, list) or not registros:
                    raise ValueError(
                        f"Partición vacía o inválida: {clave_raw}"
                    )

                # Convertimos los registros a una tabla Arrow.
                tabla_arrow = pa.Table.from_pylist(registros)

                # Comprobamos la conservación de las filas.
                if tabla_arrow.num_rows != len(registros):
                    raise ValueError(
                        f"Error de conversión: {clave_raw}"
                    )

                # Generamos el Parquet en memoria.
                buffer = BytesIO()

                pq.write_table(
                    tabla_arrow,
                    buffer,
                    compression="snappy"
                )

                contenido_parquet = buffer.getvalue()

                # Conservamos el particionado original por año.
                clave_staged = clave_raw.replace(
                    "raw/", "staged/", 1
                ).removesuffix(".json") + ".parquet"

                # Guardamos el Parquet en la zona staged.
                s3.put_object(
                    Bucket=BUCKET,
                    Key=clave_staged,
                    Body=contenido_parquet,
                    ContentType="application/vnd.apache.parquet"
                )

                # Acumulamos las métricas de la tabla.
                total_json += len(contenido_json)
                total_parquet += len(contenido_parquet)
                total_registros += tabla_arrow.num_rows
                total_particiones += 1

                print(
                    f"{clave_staged}: "
                    f"{tabla_arrow.num_rows} registros"
                )

        # Evitamos aceptar silenciosamente una tabla sin datos.
        if total_particiones == 0:
            raise ValueError(
                f"No se encontraron archivos JSON para {tabla}"
            )

        # Calculamos la reducción global de la tabla.
        reduccion = (1 - total_parquet / total_json) * 100

        print(f"\nResumen de {tabla}")
        print(f"Particiones: {total_particiones}")
        print(f"Registros: {total_registros}")
        print(f"JSON: {total_json / 1024:.2f} KiB")
        print(f"Parquet: {total_parquet / 1024:.2f} KiB")
        print(f"Reducción: {reduccion:.2f} %")


if __name__ == "__main__":
    main()