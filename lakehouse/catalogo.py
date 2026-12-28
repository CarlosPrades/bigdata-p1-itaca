import os
from pathlib import Path

from dotenv import load_dotenv
from pyiceberg.catalog.sql import SqlCatalog


# Directorio raíz del proyecto.
BASE = Path(__file__).resolve().parent.parent

# Cargamos las credenciales desde el entorno.
load_dotenv(BASE / ".env")


# Configuración del catálogo Iceberg.
RUTA_CATALOGO = BASE / "lakehouse" / "catalogo.db"

WAREHOUSE = "s3://datalake/lakehouse/"

NAMESPACE = "itaca"


def obtener_catalogo() -> SqlCatalog:
    """Inicializa el catálogo SQL de Iceberg con almacenamiento S3."""

    return SqlCatalog(
        "itaca_catalog",
        **{
            "uri": f"sqlite:///{RUTA_CATALOGO}",
            "warehouse": WAREHOUSE,
            "s3.endpoint": "http://localhost:9000",
            "s3.access-key-id": os.environ["MINIO_ROOT_USER"],
            "s3.secret-access-key": os.environ["MINIO_ROOT_PASSWORD"],
            "s3.region": "us-east-1",
        }
    )


def main():

    # Inicializamos el catálogo.
    catalogo = obtener_catalogo()

    try:

        # Creamos el espacio de nombres si todavía no existe.
        catalogo.create_namespace_if_not_exists(NAMESPACE)

        # Comprobamos la configuración del catálogo.
        print("Catálogo inicializado correctamente.")

        print("Namespaces disponibles:")
        print(catalogo.list_namespaces())

        print("Tablas disponibles:")
        print(catalogo.list_tables(NAMESPACE))

    finally:

        # Liberamos los recursos del catálogo.
        catalogo.close()


if __name__ == "__main__":
    main()