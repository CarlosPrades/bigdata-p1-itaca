"""Lee las exportaciones XML de ITACA y guarda las tablas en JSON en data/raw.

Las rutas se resuelven desde la ubicación del script, no desde la terminal.
Los XML originales no se modifican; los identificadores se hashean en memoria
antes de escribir los JSON.
"""

import os  # Permite crear la carpeta de salida.
import json  # Convierte las listas y los diccionarios de Python a JSON.
import logging  # Muestra mensajes sobre el resultado de la ingesta.
import xml.etree.ElementTree as ET  # Lee el XML como un árbol de elementos.
from datetime import date  # Obtiene la fecha para nombrar los archivos de salida.
from functools import lru_cache  # Reutiliza el resultado de llamadas anteriores.
import hashlib  # Calcula el hash SHA-256 de cada identificador de alumno.
from pathlib import Path  # Construye rutas de forma independiente del sistema.
from tempfile import NamedTemporaryFile  # Permite escribir sin dañar el JSON anterior.

# Identifica los mensajes emitidos por este script.
# La configuración se hace en main para no alterar el logging al importar.
logger = logging.getLogger("ingesta_itaca_xml")

# Estas rutas funcionan aunque se lance el script desde otro directorio.
BASE_PROYECTO = Path(__file__).resolve().parent.parent
ENTRADA = BASE_PROYECTO / "data" / "exportaciones"
SALIDA = BASE_PROYECTO / "data" / "raw"

# Cada nombre corresponde a un archivo data/exportaciones/<tabla>.xml.
TABLAS = ["alumnos", "cursos", "calificaciones", "contenidos"]
NODOS = {
    "alumnos": "alumno",
    "cursos": "curso",
    "calificaciones": "calificacion",
    "contenidos": "contenido",
}
# Selecciona los campos que se conservarán en cada tabla de salida.
# Los campos no incluidos aquí (por ejemplo, nombre o teléfono) no se exportan.
# Anyo identifica el año académico; curso es el código del curso del registro.
CAMPOS = {
    "alumnos": [
        "Anyo", "NIA", "sexo", "nacionalidad", "provincia", "municipio",
        "ensenanza", "curso", "grupo", "turno", "linea", "modalidad",
        "repite", "estado_matricula", "tipo_matricula", "fecha_matricula",
        "fecha_ingreso_centro",
    ],
    "cursos": [
        "Anyo", "codigo", "nombre_cas", "nombre_val", "abreviatura",
        "ensenanza", "padre",
    ],
    "calificaciones": [
        "Anyo", "evaluacion", "alumno", "ensenanza", "curso", "contenido",
        "bloque_contenido", "nota_numerica", "tipo_nota",
    ],
    "contenidos": [
        "Anyo", "codigo", "nombre_cas", "nombre_val", "ensenanza", "curso",
    ],
}

# Guarda en memoria cada pareja NIA-hash durante la ejecución, sin límite de
# entradas. Si el mismo NIA vuelve a aparecer, no se calcula su hash otra vez.
@lru_cache(maxsize=None)
def anonimizar_nia(nia: str) -> str:
    """Devuelve un identificador estable de 10 caracteres para un NIA.

    Es una seudonimización: un hash sin sal no garantiza anonimato irreversible.
    """
    # str convierte el NIA a texto; encode lo convierte a bytes para SHA-256.
    # hexdigest devuelve el hash en hexadecimal y [:10] conserva su inicio,
    # siguiendo el ejemplo del ejercicio. Al truncarlo, pueden existir colisiones.
    return hashlib.sha256(str(nia).encode()).hexdigest()[:10]

def parsear_xml(tabla: str) -> list[dict]:
    """Lee una tabla XML y devuelve una lista de diccionarios con sus registros.

    tabla: nombre de la tabla. list[dict]: una lista con un diccionario por fila.
    """
    # Rechaza nombres ajenos a las tablas previstas antes de construir la ruta.
    if tabla not in CAMPOS:
        raise ValueError("La tabla solicitada no está configurada")
    ruta = ENTRADA / f"{tabla}.xml"
    logger.info("Leyendo tabla %s", tabla)
    # Carga el archivo XML. Si no existe o está mal formado, se produce un error.
    arbol = ET.parse(ruta)
    # Obtiene el elemento principal: <centro>.
    raiz = arbol.getroot()
    if raiz.tag != "centro":
        raise ValueError(f"La raíz de {tabla}.xml debe ser <centro>")
    # Busca el contenedor de la tabla, por ejemplo <alumnos>, dentro de <centro>.
    registros = raiz.find(tabla)
    if registros is None:
        # No continúa si el archivo no contiene la tabla esperada.
        raise ValueError(f"No se encuentra la tabla '{tabla}' en {ruta}")

    if len(registros) == 0:
        raise ValueError(f"La tabla {tabla} no contiene registros")

    campo_nia = {"alumnos": "NIA", "calificaciones": "alumno"}.get(tabla)
    # Detecta estructuras o atributos incompletos antes de generar resultados.
    # Los mensajes indican la posición y el campo, nunca el NIA ni la fila completa.
    for posicion, nodo in enumerate(registros, start=1):
        if nodo.tag != NODOS[tabla]:
            raise ValueError(f"Elemento inesperado en {tabla}, registro {posicion}")
        for campo in CAMPOS[tabla]:
            valor = nodo.get("Anyo", raiz.get("curso")) if campo == "Anyo" else nodo.get(campo)
            if valor is None:
                raise ValueError(f"Falta {campo} en {tabla}, registro {posicion}")
            # Otros campos pueden estar vacíos en origen: su limpieza va en la ETL.
            if campo in ("Anyo", campo_nia) and not valor.strip():
                raise ValueError(f"Campo esencial vacío: {campo} en {tabla}, registro {posicion}")

    # Esta comprensión de listas crea un diccionario por cada nodo del contenedor.
    # La comprensión de diccionario interior recorre los campos de CAMPOS[tabla].
    # nodo.get(campo) lee un atributo XML, no una etiqueta hija; si falta, da None.
    # Anyo se lee del registro fusionado. Si ese atributo no existe, se usa el
    # atributo curso de <centro>, como en los XML originales de un solo año.
    datos = [
        {
            campo: nodo.get("Anyo", raiz.get("curso"))
            if campo == "Anyo" else nodo.get(campo)
            for campo in CAMPOS[tabla]
        }
        for nodo in registros
    ]

    # El identificador del alumno tiene nombres distintos en estas dos tablas.
    # Para cursos y contenidos, get(tabla) devuelve None: no hay NIA que hashear.
    if campo_nia is not None:
        for registro in datos:
            # Solo transforma identificadores presentes y no vacíos.
            if registro.get(campo_nia):
                # Sustituye el valor original antes de guardar. El mismo NIA
                # produce el mismo hash en ambas tablas y permite relacionarlas.
                registro[campo_nia] = anonimizar_nia(registro[campo_nia])

    # Devuelve los registros ya preparados para su escritura en JSON.
    logger.info("Tabla %s preparada: %d registros", tabla, len(datos))
    return datos

def guardar(datos: list[dict], nombre: str) -> None:
    """Guarda los registros en un JSON fechado; no devuelve ningún valor."""
    if nombre not in CAMPOS:
        raise ValueError("La tabla de salida no está configurada")
    # isoformat genera una fecha con formato AAAA-MM-DD.
    fecha = date.today().isoformat()
    ruta = SALIDA / f"{nombre}_{fecha}.json"
    # Crea la carpeta si falta; exist_ok=True permite que ya exista.
    SALIDA.mkdir(parents=True, exist_ok=True)
    temporal = None
    try:
        # El temporal se crea en la misma carpeta para que os.replace sea atómico.
        # Si la escritura falla, el JSON anterior permanece intacto.
        with NamedTemporaryFile(
            mode="w", encoding="utf-8", dir=SALIDA,
            prefix=f".{nombre}_", suffix=".tmp", delete=False,
        ) as f:
            temporal = Path(f.name)
            # ensure_ascii=False mantiene las tildes; indent=2 añade sangría.
            json.dump(datos, f, ensure_ascii=False, indent=2)
        # Sustituye el JSON de esa tabla y fecha solo cuando está completo.
        os.replace(temporal, ruta)
    finally:
        # También elimina el temporal si json.dump o la sustitución fallan.
        if temporal is not None:
            temporal.unlink(missing_ok=True)
    # Informa del número de registros guardados y de la ruta de salida.
    logger.info("Guardados %d registros en %s", len(datos), ruta)

def main() -> int:
    """Coordina la ingesta: devuelve 0 si termina bien y 1 si hay un error."""
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    logger.info("Inicio de la ingesta ITACA")
    try:
        # Lee y valida todas las tablas antes de escribir el primer resultado.
        # Así, un XML ausente o incorrecto no deja una ingesta escrita a medias.
        tablas = {tabla: parsear_xml(tabla) for tabla in TABLAS}
        for tabla, datos in tablas.items():
            guardar(datos, tabla)
    except ET.ParseError:
        logger.error("XML mal formado. Revisa la última tabla indicada en el log.")
        return 1
    except OSError:
        logger.error("Error de acceso a los archivos. Revisa rutas, permisos y espacio disponible.")
        return 1
    except ValueError as error:
        # Los errores de validación propios no contienen identificadores personales.
        logger.error("Error de validación: %s", error)
        return 1
    finally:
        # Evita conservar los NIA originales en la caché al terminar una ejecución.
        anonimizar_nia.cache_clear()

    # La sustitución es atómica por archivo, no para el conjunto de las tablas.
    logger.info("Ingesta completada: %d tablas guardadas", len(TABLAS))
    return 0


# Este bloque solo se ejecuta al lanzar el archivo directamente, no al importarlo.
if __name__ == "__main__":
    raise SystemExit(main())

