from collections import Counter
from datetime import datetime
from zoneinfo import ZoneInfo

from catalogo import obtener_catalogo, NAMESPACE


# Configuración de la tabla Iceberg.
NOMBRE_TABLA = f"{NAMESPACE}.calificaciones"


# Clave compuesta de una calificación.
CLAVE = [
    "Anyo",
    "alumno",
    "curso",
    "contenido",
    "evaluacion"
]

COLUMNA_NOTA = "nota_numerica"

ZONA_HORARIA = ZoneInfo("Europe/Madrid")


def mostrar_historial(tabla):
    """Muestra los snapshots conservados por Iceberg."""

    snapshots = sorted(
        tabla.snapshots(),
        key=lambda snapshot: snapshot.timestamp_ms
    )

    print("\nHISTORIAL DE SNAPSHOTS")
    print(f"Número de snapshots: {len(snapshots)}")

    for numero, snapshot in enumerate(snapshots, start=1):

        fecha = datetime.fromtimestamp(
            snapshot.timestamp_ms / 1000,
            tz=ZONA_HORARIA
        )

        resumen = snapshot.summary

        print(f"\nSnapshot {numero}")
        print(f"ID: {snapshot.snapshot_id}")
        print(f"Snapshot padre: {snapshot.parent_snapshot_id}")
        print(f"Fecha: {fecha.isoformat(timespec='milliseconds')}")

        if resumen is not None:

            print(f"Operación: {resumen.operation.value}")

            print(
                f"Registros añadidos: "
                f"{resumen.get('added-records', '0')}"
            )

            print(
                f"Registros eliminados: "
                f"{resumen.get('deleted-records', '0')}"
            )

            print(
                f"Registros totales: "
                f"{resumen.get('total-records', 'Desconocido')}"
            )


def leer_version(tabla, snapshot_id: int) -> Counter:
    """Lee una versión histórica de las calificaciones."""

    columnas = CLAVE + [COLUMNA_NOTA]

    # Time Travel mediante el identificador del snapshot.
    datos = tabla.scan(
        snapshot_id=snapshot_id,
        selected_fields=tuple(columnas)
    ).to_arrow()

    registros = Counter()

    # Conservamos también la multiplicidad de los duplicados.
    for registro in datos.to_pylist():

        fila = tuple(
            registro[columna]
            for columna in columnas
        )

        registros[fila] += 1

    return registros


def contar_claves(registros: Counter) -> Counter:
    """Cuenta las apariciones de cada clave académica."""

    frecuencias = Counter()

    for fila, cantidad in registros.items():

        clave = fila[:-1]

        frecuencias[clave] += cantidad

    return frecuencias


def comparar_versiones(tabla, id_anterior, id_actual):
    """Compara dos snapshots sin modificar la tabla."""

    anterior = leer_version(tabla, id_anterior)

    actual = leer_version(tabla, id_actual)

    # Calculamos las diferencias entre versiones.
    eliminados = anterior - actual

    anadidos = actual - anterior

    print("\nCOMPARACIÓN DE VERSIONES")

    print(f"Snapshot anterior: {id_anterior}")
    print(f"Snapshot actual: {id_actual}")

    print(f"Registros anteriores: {anterior.total()}")
    print(f"Registros actuales: {actual.total()}")

    print(f"Filas desaparecidas: {eliminados.total()}")
    print(f"Filas incorporadas: {anadidos.total()}")

    # Comprobamos la unicidad de las claves en ambas versiones.
    claves_anteriores = contar_claves(anterior)

    claves_actuales = contar_claves(actual)

    # Asociamos cada clave única con su antigua nota.
    notas_anteriores = {
        fila[:-1]: fila[-1]
        for fila in eliminados
        if claves_anteriores[fila[:-1]] == 1
    }

    modificaciones = 0

    # Buscamos calificaciones con la misma clave y distinta nota.
    for fila in anadidos:

        clave = fila[:-1]

        nota_nueva = fila[-1]

        if (
            clave in notas_anteriores
            and claves_actuales[clave] == 1
        ):

            nota_anterior = notas_anteriores[clave]

            modificaciones += 1

            print(f"\nCorrección {modificaciones}")
            print(f"Nota anterior: {nota_anterior}")
            print(f"Nota actual: {nota_nueva}")

    print(f"\nTotal de correcciones identificadas: {modificaciones}")

    if eliminados.total() > modificaciones or anadidos.total() > modificaciones:
        print(
            "Existen otras diferencias no clasificadas "
            "como correcciones de clave única."
        )


def main():

    catalogo = obtener_catalogo()

    try:

        # Recuperamos la tabla Iceberg.
        tabla = catalogo.load_table(NOMBRE_TABLA)

        # Mostramos los snapshots disponibles.
        mostrar_historial(tabla)

        historial = tabla.history()

        actual = tabla.current_snapshot()

        # Comprobamos que hay versiones para comparar.
        if len(historial) < 2 or actual is None:

            print("\nNo hay suficientes versiones para comparar.")
            return

        # Seleccionamos automáticamente las versiones.
        id_inicial = historial[0].snapshot_id

        id_actual = actual.snapshot_id

        # Comparamos el primer estado disponible con el actual.
        comparar_versiones(
            tabla,
            id_inicial,
            id_actual
        )

    finally:

        catalogo.close()


if __name__ == "__main__":
    main()