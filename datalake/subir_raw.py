import json
import os
from collections import defaultdict
from pathlib import Path

import boto3
from botocore.client import Config
from dotenv import load_dotenv


# Localizamos el directorio raíz del proyecto.
BASE = Path(__file__).resolve().parent.parent

# Cargamos las variables de entorno.
load_dotenv(BASE / ".env")


# Configuración de la ingesta.
BUCKET = "datalake"
FECHA = "2026-11-08"

TABLAS = (
    "alumnos",
    "cursos",
    "contenidos",
    "calificaciones"
)


# Creamos el cliente para comunicarnos con S3.
s3 = boto3.client(
    "s3",
    endpoint_url="http://localhost:9000",
    aws_access_key_id=os.environ["MINIO_ROOT_USER"],
    aws_secret_access_key=os.environ["MINIO_ROOT_PASSWORD"],
    config=Config(signature_version="s3v4"),
    region_name="us-east-1",
)


def main():

    # Recorremos las cuatro tablas.
    for tabla in TABLAS:

        # Construimos la ruta del JSON correspondiente.
        archivo = BASE / "data" / "raw" / f"{tabla}_{FECHA}.json"

        # Leemos el JSON y lo convertimos en objetos Python.
        registros = json.loads(
            archivo.read_text(encoding="utf-8")
        )

        # Creamos un diccionario de listas.
        particiones = defaultdict(list)

        # Agrupamos los registros por año académico.
        for registro in registros:

           anyo = registro.get("Anyo")

           if anyo is None or not str(anyo).strip():
            raise ValueError(f"{tabla}: registro sin Anyo")

           anyo = str(anyo).strip()

           particiones[anyo].append(registro)


        # Comprobamos que el particionado conserva todos los registros.
        total_original = len(registros)

        total_particionado = sum(
            len(filas) for filas in particiones.values()
        )

        print(f"\nTabla: {tabla}")
        print(f"Registros originales: {total_original}")
        print(f"Registros particionados: {total_particionado}")
        print(f"Número de particiones: {len(particiones)}")

        if total_original != total_particionado:
            raise ValueError(
                f"{tabla}: el particionado ha alterado el número de registros"
            )

        
        # Recorremos cada partición generada.
        for anyo, filas in sorted(particiones.items()):

            # Construimos la clave del objeto en S3.
            clave = f"raw/itaca/{tabla}/anyo={anyo}/datos.json"

            # Convertimos las filas a JSON y después a bytes.
            contenido = json.dumps(
                filas,
                ensure_ascii=False,
                indent=2
            ).encode("utf-8")

            # Subimos el objeto al Data Lake.
            s3.put_object(
                Bucket=BUCKET,
                Key=clave,
                Body=contenido,
                ContentType="application/json",
            )

            # Mostramos el resultado de la operación.
            print(f"{clave}: {len(filas)} registros")


if __name__ == "__main__":
    main()