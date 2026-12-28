import os
import boto3
from botocore.client import Config
from dotenv import load_dotenv

load_dotenv()

s3 = boto3.client(
    "s3",
    endpoint_url="http://localhost:9000",
    aws_access_key_id=os.getenv("MINIO_ROOT_USER"),
    aws_secret_access_key=os.getenv("MINIO_ROOT_PASSWORD"),
    config=Config(signature_version="s3v4"),
    region_name="us-east-1",
)

buckets = s3.list_buckets()["Buckets"]
print("Buckets disponibles:", [b["Name"] for b in buckets])
#Comprueba si el bucket 'datalake' existe
if not any(b["Name"] == "datalake" for b in buckets):
    raise RuntimeError("Crea primero el bucket 'datalake' en MinIO.")

# Prueba de escritura y lectura
s3.put_object(Bucket="datalake", Key="raw/test/hola.txt", Body=b"Data Lake funcionando correctamente")
objeto = s3.get_object(Bucket="datalake", Key="raw/test/hola.txt")
print(objeto["Body"].read().decode())
