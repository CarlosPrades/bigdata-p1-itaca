import sys
from pathlib import Path

from pyiceberg.types import BooleanType

# Permite ejecutar la migración directamente desde cualquier directorio.
if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from catalogo import obtener_catalogo, NAMESPACE
else:
    from ..catalogo import obtener_catalogo, NAMESPACE


# Configuración de la tabla Iceberg.
NOMBRE_TABLA = f"{NAMESPACE}.calificaciones"


# Definición de la nueva columna.
NUEVA_COLUMNA = "revisada"

TIPO_COLUMNA = BooleanType()


def obtener_archivos(tabla) -> set:
    """Obtiene las rutas de los archivos de datos activos."""

    return {
        tarea.file.file_path
        for tarea in tabla.scan().plan_files()
    }


def main():

    catalogo = obtener_catalogo()

    try:

        # Recuperamos la tabla de calificaciones.
        tabla = catalogo.load_table(NOMBRE_TABLA)

        # Consultamos el esquema actual.
        esquema_anterior = tabla.schema()

        # Evitamos añadir una columna que ya existe.
        if NUEVA_COLUMNA in esquema_anterior.column_names:

            campo = esquema_anterior.find_field(NUEVA_COLUMNA)

            if campo.field_type != TIPO_COLUMNA or campo.required:
                raise ValueError(
                    "La columna existe con una definición diferente"
                )

            print(f"La columna {NUEVA_COLUMNA} ya existe.")
            return

        # Guardamos el estado inicial de la tabla.
        snapshot_anterior = tabla.current_snapshot().snapshot_id

        registros_antes = tabla.scan().count()

        archivos_antes = obtener_archivos(tabla)

        snapshots_antes = len(tabla.snapshots())

        print("\nESTADO ANTERIOR")

        print(f"Schema ID: {esquema_anterior.schema_id}")

        print(
            f"Columnas: {len(esquema_anterior.column_names)}"
        )

        print(f"Snapshot actual: {snapshot_anterior}")
        print(f"Registros: {registros_antes}")
        print(f"Archivos activos: {len(archivos_antes)}")
        print(f"Snapshots: {snapshots_antes}")

        print("\nEsquema anterior:")
        print(esquema_anterior)

        # Añadimos la nueva columna opcional al esquema.
        with tabla.update_schema() as actualizacion:

            actualizacion.add_column(
                NUEVA_COLUMNA,
                field_type=TIPO_COLUMNA,
                required=False
            )

        print(f"\nColumna {NUEVA_COLUMNA} añadida.")

        # Recuperamos la tabla actualizada desde el catálogo.
        tabla = catalogo.load_table(NOMBRE_TABLA)

        # Consultamos el estado posterior.
        esquema_nuevo = tabla.schema()

        snapshot_nuevo = tabla.current_snapshot().snapshot_id

        registros_despues = tabla.scan().count()

        archivos_despues = obtener_archivos(tabla)

        snapshots_despues = len(tabla.snapshots())

        print("\nESTADO POSTERIOR")

        print(f"Schema ID: {esquema_nuevo.schema_id}")

        print(f"Columnas: {len(esquema_nuevo.column_names)}")

        print(f"Snapshot actual: {snapshot_nuevo}")
        print(f"Registros: {registros_despues}")
        print(f"Archivos activos: {len(archivos_despues)}")
        print(f"Snapshots: {snapshots_despues}")

        print("\nEsquema actualizado:")
        print(esquema_nuevo)

        # Verificamos que el esquema ha evolucionado.
        if esquema_anterior.schema_id == esquema_nuevo.schema_id:
            raise ValueError("El esquema no ha cambiado")

        if NUEVA_COLUMNA not in esquema_nuevo.column_names:
            raise ValueError("La nueva columna no existe")

        # Verificamos la definición de la nueva columna.
        campo = esquema_nuevo.find_field(NUEVA_COLUMNA)

        if campo.field_type != TIPO_COLUMNA or campo.required:
            raise ValueError("La nueva columna es incorrecta")

        # Comprobamos la conservación de los registros.
        if registros_antes != registros_despues:
            raise ValueError(
                "Ha cambiado el número de registros"
            )

        # Comprobamos que se mantiene el snapshot de datos.
        if snapshot_anterior != snapshot_nuevo:
            raise ValueError("Ha cambiado el snapshot actual")

        if snapshots_antes != snapshots_despues:
            raise ValueError(
                "Ha cambiado el número de snapshots"
            )

        # Comprobamos que seguimos utilizando los mismos Parquet.
        if archivos_antes != archivos_despues:
            raise ValueError(
                "Han cambiado los archivos Parquet activos"
            )

        # Consultamos únicamente la nueva columna.
        datos = tabla.scan(
            selected_fields=(NUEVA_COLUMNA,)
        ).to_arrow()

        columna = datos.column(NUEVA_COLUMNA)

        nulos = columna.null_count

        print("\nVALIDACIÓN DE LA NUEVA COLUMNA")

        print(f"Nombre: {NUEVA_COLUMNA}")
        print(f"Tipo: {columna.type}")
        print(f"Valores nulos: {nulos}")

        # Los datos históricos deben tener valores nulos.
        if nulos != registros_despues:
            raise ValueError(
                "La columna contiene valores inesperados"
            )

        print("\nEvolución del esquema verificada correctamente.")
        print("Se conservan los registros originales.")
        print("Se mantienen los mismos archivos Parquet.")
        print("No se han generado nuevos snapshots de datos.")

    finally:

        catalogo.close()


if __name__ == "__main__":
    main()
