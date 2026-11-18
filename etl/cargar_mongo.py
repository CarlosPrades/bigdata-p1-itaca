import json
import os
from pathlib import Path

from dotenv import load_dotenv
from pymongo import MongoClient

BASE_PROYECTO = Path(__file__).resolve().parent.parent
FECHA = "2026-11-08"  # Fecha de los cuatro JSON de la ingesta.


def leer_tabla(nombre: str) -> list[dict]:
    ruta = BASE_PROYECTO / "data" / "raw" / f"{nombre}_{FECHA}.json"
    with ruta.open(encoding="utf-8") as f:
        return json.load(f)


def cargar_cursos(db) -> None:
    # Conserva los cursos originales para practicar el aplanado en MongoDB.
    db["cursos"].insert_many(leer_tabla("cursos"))


def cargar_contenidos(db) -> None:
    cursos = {(c["Anyo"], c["codigo"]): c for c in leer_tabla("cursos")}
    documentos = []
    for m in leer_tabla("contenidos"):
        documento = {
            "anyo": m["Anyo"],
            "curso": m["curso"],
            "modulo": m["codigo"],
            "nombre_modulo": m["nombre_cas"],
        }
        # Aplana la jerarquía del curso y la embebe en cada módulo.
        codigo = m["curso"]
        for campo in ("primseg", "ciclo", "grado", "familia"):
            curso = cursos[(m["Anyo"], codigo)]
            documento[campo] = curso["nombre_cas"]
            codigo = curso["padre"].strip()
        documentos.append(documento)
    db["modulos"].insert_many(documentos)


def cargar_alumnos(db) -> None:
    documentos = [
        {
            "nia": a["NIA"],
            "anyo": a["Anyo"],
            "curso": a["curso"],
            "turno": a["turno"],
            "grupo": a["grupo"],
        }
        for a in leer_tabla("alumnos")
    ]
    db["alumnos"].insert_many(documentos)


def cargar_calificaciones(db) -> None:
    documentos = [
        {
            "nia": c["alumno"],
            "anyo": c["Anyo"],
            "curso": c["curso"],
            "modulo": c["contenido"],
            # Las notas vacías se guardan como null, no como un cero.
            "nota": float(c["nota_numerica"]) if c["nota_numerica"].strip() else None,
            "evaluacion": c["evaluacion"],
        }
        for c in leer_tabla("calificaciones")
    ]
    db["calificaciones"].insert_many(documentos)


if __name__ == "__main__":
    # .env es privado y está excluido de Git. No se imprimen credenciales.
    load_dotenv(BASE_PROYECTO / ".env")
    usuario = os.environ.get("MONGO_ROOT_USERNAME")
    password = os.environ.get("MONGO_PASSWORD")
    if not usuario or not password:
        raise SystemExit("Configura MONGO_ROOT_USERNAME y MONGO_PASSWORD en tu .env privado.")

    with MongoClient(
        "mongodb://localhost:27017/",
        username=usuario,
        password=password,
        authSource="admin",
    ) as cliente:
        db = cliente["itaca"]
        db["calificaciones"].create_index([("curso", 1), ("anyo", 1), ("evaluacion", 1)])
        db["calificaciones"].create_index("nia")
        # No es único: el origen contiene varias matrículas por alumno y año.
        db["alumnos"].create_index([("nia", 1), ("anyo", 1), ("curso", 1)])
        db["modulos"].create_index([("modulo", 1), ("anyo", 1), ("curso", 1)], unique=True)
        # Carga inicial: insert_many no debe repetirse sobre colecciones ya cargadas.
        cargar_cursos(db)
        cargar_contenidos(db)
        cargar_alumnos(db)
        cargar_calificaciones(db)
    print("Carga completada.")
