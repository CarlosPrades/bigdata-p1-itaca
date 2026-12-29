from collections import Counter

import pyarrow as pa

from catalogo import obtener_catalogo, NAMESPACE


# Tabla Iceberg sobre la que realizamos la práctica.
NOMBRE_TABLA = f"{NAMESPACE}.calificaciones"


# Clave compuesta para identificar una calificación.
CLAVE = [
    "Anyo",
    "alumno",
    "curso",
    "contenido",
    "evaluacion"
]


# Corrección simulada.
NOTA_ORIGINAL = "4"
NOTA_NUEVA = "7"


# Snapshot inicial de la tabla experimental.
SNAPSHOT_INICIAL = 5074589103808291386


def obtener_clave(registro: dict) -> tuple:
    """Construye la clave compuesta de una calificación."""

    return tuple(
        registro[campo] for campo in CLAVE
    )


def main():

    catalogo = obtener_catalogo()

    try:

        # Recuperamos la tabla Iceberg.
        tabla = catalogo.load_table(NOMBRE_TABLA)

        snapshot_anterior = tabla.current_snapshot().snapshot_id

        print(f"Snapshot anterior: {snapshot_anterior}")

        # Evitamos ejecutar dos veces la corrección.
        if snapshot_anterior != SNAPSHOT_INICIAL:
            print("La tabla ya ha sido modificada.")
            return

        # Consultamos los registros de la tabla.
        datos = tabla.scan().to_arrow()

        print(f"Registros originales: {datos.num_rows}")

        registros = datos.to_pylist()

        # Contamos las apariciones de cada clave compuesta.
        frecuencias = Counter(
            obtener_clave(registro)
            for registro in registros
        )

        seleccionado = None

        # Seleccionamos una calificación con clave única.
        for registro in registros:

            clave = obtener_clave(registro)

            if (
                registro["nota_numerica"] == NOTA_ORIGINAL
                and registro["evaluacion"] == "01"
                and all(clave)
                and frecuencias[clave] == 1
            ):

                seleccionado = registro
                break

        if seleccionado is None:
            raise ValueError(
                "No se encontró una calificación válida"
            )

        clave_seleccionada = obtener_clave(seleccionado)

        # Conservamos el registro original y modificamos una copia.
        corregido = seleccionado.copy()

        corregido["nota_numerica"] = NOTA_NUEVA

        print(f"Nota original: {NOTA_ORIGINAL}")
        print(f"Nota corregida: {NOTA_NUEVA}")

        # Creamos una tabla Arrow de una sola fila.
        actualizacion = pa.Table.from_pylist(
            [corregido],
            schema=datos.schema
        )

        # Actualizamos exclusivamente registros existentes.
        resultado = tabla.upsert(
            actualizacion,
            join_cols=CLAVE,
            when_matched_update_all=True,
            when_not_matched_insert_all=False
        )

        print(f"Filas actualizadas: {resultado.rows_updated}")
        print(f"Filas insertadas: {resultado.rows_inserted}")

        # Recuperamos el nuevo estado de la tabla.
        tabla = catalogo.load_table(NOMBRE_TABLA)

        snapshot_nuevo = tabla.current_snapshot().snapshot_id

        datos_nuevos = tabla.scan().to_arrow()

        print(f"Snapshot nuevo: {snapshot_nuevo}")
        print(f"Registros finales: {datos_nuevos.num_rows}")

        # Comprobamos el resultado de la operación.
        if resultado.rows_updated != 1:
            raise ValueError("Número de actualizaciones incorrecto")

        if resultado.rows_inserted != 0:
            raise ValueError("Se han insertado registros inesperados")

        if datos_nuevos.num_rows != datos.num_rows:
            raise ValueError("Ha cambiado el número de registros")

        if snapshot_anterior == snapshot_nuevo:
            raise ValueError("No se ha generado un nuevo snapshot")

        # Verificamos el registro corregido.
        coincidencias = [
            registro
            for registro in datos_nuevos.to_pylist()
            if obtener_clave(registro) == clave_seleccionada
        ]

        if len(coincidencias) != 1:
            raise ValueError("La clave ya no es única")

        if coincidencias[0] != corregido:
            raise ValueError("La corrección no coincide con lo esperado")

        print("\nCorrección verificada correctamente.")

    finally:

        catalogo.close()


if __name__ == "__main__":
    main()