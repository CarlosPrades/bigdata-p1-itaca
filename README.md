# Proyecto 1 · Analítica académica ITACA (origen XML)

> Proyecto del módulo Big Data aplicado. Dashboard de análisis académico en Power BI a partir de exportaciones XML de ITACA, con una arquitectura batch.

## Descripción y objetivo

Ingestar las exportaciones XML de la plataforma ITACA de la Conselleria de Educación, almacenarlas en MongoDB y transformarlas con Spark para alimentar un dashboard académico en Power BI.

El objetivo es disponer de un flujo reproducible desde los datos originales hasta los indicadores académicos, preservando la privacidad de la información del alumnado.

**Estado actual:** ingesta XML implementada para las cuatro tablas del paso 3 de la práctica P1: `alumnos`, `cursos`, `contenidos` y `calificaciones`. Los JSON locales de los cinco cursos disponibles (2021-22 a 2025-26) están en `data/raw/`, con el NIA sustituido por un hash. Las capturas entregadas y las comprobaciones de privacidad y relaciones se recogen en el Bloque 1; quedan incidencias de integridad por resolver. La carga en MongoDB, las transformaciones y el dashboard corresponden a bloques posteriores.

## Arquitectura

```mermaid
graph LR
    A["Exportación XML ITACA"] --> B["Ingesta batch"]
    B --> R["JSON raw seudonimizados"]
    R --> C["MongoDB"]
    C --> D["ETL con Spark (batch)"]
    D --> E["Dashboard Power BI"]
```

*La exportación XML y la generación de JSON raw están implementadas. MongoDB está configurado; su carga y el resto del pipeline siguen pendientes.*

## Fuentes de datos

| Fuente | URL / origen | Formato | Frecuencia de actualización | Licencia / condiciones de uso | Última ingesta |
| --- | --- | --- | --- | --- | --- |
| ITACA | Exportaciones facilitadas para la práctica, originalmente en `Analisis_Academico/2021-22` a `2025-26`, trasladadas a `data/exportaciones/` | XML con atributos; originales con el año en la cabecera y fusionados con `Anyo` en cada registro | Exportación manual; se espera una actualización por evaluación y cierre del curso, no una sincronización en tiempo real | Datos educativos de acceso restringido; utilizar únicamente con autorización y sin publicar información personal | JSON locales comprobados el 2026-11-08 |

### Acceso y campos por tabla

Cada una de las cuatro tablas se obtiene mediante exportación XML de ITACA, sin API ni credenciales en el script. Para esta práctica se han fusionado los cinco años en un XML por tabla, situado directamente en `data/exportaciones/`. Se conservan las subcarpetas por año como originales, pero el script no las recorre. La frecuencia esperada de todas las tablas es la indicada arriba: depende de la exportación manual que facilite el centro.

En los XML originales, **`Anyo` procede del atributo `curso` de la cabecera `<centro>`**, no del atributo `curso` del registro ni del nombre de la carpeta. Al fusionar los archivos, ese año se añadió como atributo `Anyo` a cada registro para conservar su procedencia (`2021`, …, `2025`). El parser lee ese atributo y, si no existe, utiliza el año de la cabecera de un XML de un solo curso.

| Tabla / exportación | Campos seleccionados, además de `Anyo` |
| --- | --- |
| `alumnos.xml` | `NIA`, `sexo`, `nacionalidad`, `provincia`, `municipio`, `ensenanza`, `curso`, `grupo`, `turno`, `linea`, `modalidad`, `repite`, `estado_matricula`, `tipo_matricula`, `fecha_matricula`, `fecha_ingreso_centro` |
| `cursos.xml` | `codigo`, `nombre_cas`, `nombre_val`, `abreviatura`, `ensenanza`, `padre` |
| `contenidos.xml` | `codigo`, `nombre_cas`, `nombre_val`, `ensenanza`, `curso` |
| `calificaciones.xml` | `evaluacion`, `alumno`, `ensenanza`, `curso`, `contenido`, `bloque_contenido`, `nota_numerica`, `tipo_nota` |

También se dispone de `grupos.xml`, pero no se procesa ni genera un JSON de grupos en la versión actual.

Los XML de alumnos también contienen nombres, apellidos, documentos, teléfonos, correos y otros identificadores: **no se copian al JSON**. El parser utiliza una lista explícita de campos permitidos (`CAMPOS`). Los XML y JSON quedan fuera de Git. La correspondencia entre NIA y hash solo existe en una caché en memoria, que se vacía al terminar la ingesta.

## Estructura del repositorio

| Carpeta / archivo | Contenido y estado |
| --- | --- |
| `ingesta/ingesta_itaca_xml.py` | Lectura XML, selección de campos, hash del NIA, validación básica y escritura JSON; comentado en español |
| `etl/` | Carpeta local reservada para las transformaciones con Spark y el modelo de datos |
| `dashboard/` | Carpeta local reservada para el informe de Power BI |
| `data/exportaciones/` | XML fusionados y subcarpetas con originales por año, excluidos de Git |
| `data/raw/` | Cuatro JSON de salida; solo `.gitkeep` está versionado |
| `data/staged/` | Datos intermedios; actualmente contiene un `.gitkeep` versionado |
| `data/curated/` | Datos preparados para análisis; actualmente contiene un `.gitkeep` versionado |
| `docs/evidencias/` | Capturas de la práctica ya entregadas en Moodle, enlazadas en la bitácora |
| `docker-compose.yml` | Servicio MongoDB 7, volumen persistente y red de desarrollo |
| `.env.example` | Plantilla de configuración, actualmente vacía |
| `.gitignore` | Excluye exportaciones, resultados, secretos y entornos/cachés Python |
| `README.md` | Descripción, despliegue y bitácora del proyecto |

**Nota:** Git no registra carpetas vacías. `etl/` y `dashboard/` pueden existir localmente sin aparecer en un clon del repositorio hasta que incorporen contenido o un `.gitkeep`.

## Ejecutar la práctica P1 · Ingesta XML

Referencia: [Bloque 1 · Práctica P1](https://luisgarciabonifaz.github.io/BigData/bloque-01-ingesta-batch/07-practica-p1-itaca/).

### Preparar el entorno y los datos

Requiere **Python 3.10 o posterior**. Se utiliza `xml.etree.ElementTree` y el resto de la biblioteca estándar: no es necesario instalar pandas, arrancar Docker ni configurar credenciales para esta práctica.

```bash
cd Proyecto1
python3 -m venv .venv
source .venv/bin/activate
# Windows: .venv\Scripts\activate
```

Colocar los cuatro XML fusionados y autorizados en esta estructura (no se incluyen en el repositorio):

```text
data/exportaciones/
├── alumnos.xml
├── cursos.xml
├── contenidos.xml
├── calificaciones.xml
├── grupos.xml       # Disponible, pero no utilizado por el script
├── 2021-22/         # Originales conservados; el script no los recorre
└── ...              # Resto de carpetas originales hasta 2025-26
```

Cada archivo mantiene la estructura `<centro><tabla>...</tabla></centro>`. Los registros son elementos con atributos, por ejemplo `<curso Anyo="2025" codigo="..." ... />` dentro de `<cursos>`. No se debe asignar un único año de cabecera a todos los registros de un archivo fusionado.

### Ingestar y verificar

```bash
python ingesta/ingesta_itaca_xml.py
```

El script calcula las rutas desde su propia ubicación, por lo que no depende del directorio de la terminal. No tiene opciones `--entrada`, `--salida` ni `--estricto`.

Se generan cuatro archivos JSON UTF-8:

```text
data/raw/
├── alumnos_AAAA-MM-DD.json
├── cursos_AAAA-MM-DD.json
├── contenidos_AAAA-MM-DD.json
└── calificaciones_AAAA-MM-DD.json
```

Cada JSON contiene una lista de registros de los cinco años. La fecha del nombre es la de ejecución; `Anyo` es el año académico del registro. Repetir la ejecución el mismo día sustituye los archivos de esa fecha, no añade filas.

### Cómo funciona el script

1. **`TABLAS`, `NODOS` y `CAMPOS`:** indican qué archivos leer, qué elementos XML representan sus filas y qué atributos conservar.
2. **`parsear_xml()`:** abre un XML con `ElementTree`, busca el contenedor de la tabla y convierte sus registros en diccionarios de Python. Conserva `Anyo` y sustituye el identificador del alumno por su hash.
3. **`anonimizar_nia()`:** calcula SHA-256 y conserva los primeros 10 caracteres hexadecimales, como propone el ejercicio. `lru_cache` reutiliza el resultado para un mismo NIA en tablas y años distintos.
4. **`guardar()`:** convierte la lista de diccionarios en JSON con tildes legibles y sangría. Primero escribe un archivo temporal y después sustituye el archivo final: si la escritura falla, no se pierde el JSON anterior de esa tabla.
5. **`main()`:** lee y valida las cuatro tablas antes de guardar, gestiona los errores y vacía la caché al terminar. La sustitución es segura por archivo, pero no es una transacción de las cuatro tablas.

### Buenas prácticas y límites de la validación

- Logs con fecha, nivel y recuentos, sin mostrar NIA originales ni filas personales.
- Manejo de errores de acceso a archivos, XML mal formado y estructura incorrecta.
- Comprobación de raíz `<centro>`, contenedor no vacío, elementos esperados y presencia de los campos seleccionados.
- `Anyo` y el identificador del alumno no pueden estar vacíos. Otros campos pueden estar vacíos en origen; no se convierten notas, fechas ni códigos.
- Códigos de salida: **`0`** si termina correctamente y **`1`** si falla la lectura, validación o escritura.

El script **no comprueba duplicados, claves compuestas, relaciones entre tablas ni colisiones del hash**. Tampoco genera un informe de validación. Que termine correctamente significa que la ingesta se ha completado, no que los datos estén depurados.

### Verificación y entrega de la práctica

El paso 5 pide revisar los resultados; no exige tests automatizados. Antes de entregar:

- [x] Comprobar que existen los cuatro JSON y conservan los cinco años.
- [x] Comprobar que `alumnos.NIA` y `calificaciones.alumno` contienen el hash esperado del identificador original, no el NIA en claro.
- [x] Revisar que no se han conservado otros identificadores personales no permitidos.
- [x] Comprobar las claves de alumnos, cursos y contenidos y las referencias de calificaciones a esas tablas, teniendo en cuenta `Anyo`. Incidencias documentadas en el Bloque 1; `grupos` queda fuera de esta ingesta.
- [x] Añadir una captura del script en ejecución, mostrando los logs y el resultado.
- [x] Añadir una captura de los cuatro JSON generados en `data/raw/`, sin mostrar identificadores directos (visibles en el explorador de la captura de ejecución).
- [ ] Versionar el script, el README y las capturas en Git; mantener XML y JSON excluidos.

Las capturas ya entregadas en Moodle se han copiado a `docs/evidencias/` y se enlazan en la bitácora del Bloque 1.

## Cómo desplegar el entorno

### Requisitos

- Docker Engine o Docker Desktop en ejecución y Docker Compose v2.
- Puerto local `27017` disponible.
- Ejecutar los comandos desde la raíz de este proyecto.

### Arrancar MongoDB

```bash
docker compose up -d
docker compose ps
```

El contenedor se llama `bigdata-mongo` y utiliza la imagen `mongo:7`. MongoDB queda accesible en `mongodb://localhost:27017`, con persistencia en el volumen `mongo-data`.

Para comprobar que responde:

```bash
docker compose exec mongo mongosh --quiet --eval 'db.adminCommand({ ping: 1 })'
```

El resultado esperado incluye `ok: 1`. Para consultar los registros o detener el entorno sin eliminar el volumen:

```bash
docker compose logs mongo
docker compose down
```

**Seguridad:** esta configuración no define autenticación y publica el puerto de MongoDB. Es un entorno de prácticas local; no debe exponerse a redes no confiables ni usarse en producción tal como está.

## Bitácora de prácticas

### Bloque 0 · Entorno

- **Objetivo:** preparar el repositorio y un MongoDB local con Docker.
- **Pasos realizados:** creación del README, `.gitignore`, `.env.example`, directorios de datos con `.gitkeep` y `docker-compose.yml` con MongoDB 7, red y volumen persistente.
- **Problemas encontrados y solución:** las carpetas vacías no aparecen en Git; los tres directorios de datos ya incluyen `.gitkeep`. Las carpetas de código pendientes siguen sin contenido versionado.
- **Resultado:** configuración de MongoDB disponible. La comprobación del entorno se realiza con `docker compose ps` y el comando de ping anterior; no se incluye todavía una captura de ejecución en este README.

### Bloque 1 · Ingesta batch

- **Objetivo:** práctica P1, leer exportaciones ITACA y guardar tablas JSON raw sin identificadores directos. No se carga todavía MongoDB.
- **Pasos realizados:** traslado de los 25 XML originales a carpetas por año; fusión en un XML por tabla conservando `Anyo`; adaptación del parser a atributos XML; selección de los campos del paso 3; hash consistente del NIA; escritura JSON UTF-8 y manejo de errores. El script incluye comentarios en español para explicar su funcionamiento.
- **Decisión sobre el enunciado:** el objetivo y la rúbrica hablan de cinco tablas (`Alumnos`, `Modulos`, `Calificaciones`, `Grupos`, `Horas`), mientras que el paso 3 enumera cuatro (`alumnos`, `cursos`, `contenidos`, `calificaciones`) y el paso 5 vuelve a mezclar nombres. Se siguen los campos concretos del paso 3 y los XML disponibles. `grupos.xml` se conserva como origen, pero no se ingesta. No se inventan tablas `horas` ni `modulos`.
- **Privacidad:** SHA-256 del NIA, truncado a 10 caracteres hexadecimales, con caché compartida en memoria entre tablas y años. `alumnos.NIA` y `calificaciones.alumno` reciben el mismo token. No se publican XML, JSON ni correspondencias.
- **Problemas encontrados y solución:** los datos están en atributos, no en etiquetas hijas, por lo que se usa `nodo.get()` en lugar de `findtext()`. El año estaba en la cabecera de cada original: se añadió como `Anyo` en cada registro fusionado para no perderlo. Los nombres y demás campos no seleccionados no se exportan.
- **Resultado comprobado (JSON del 2026-11-08):** cuatro JSON locales con los recuentos indicados abajo y el hash esperado en los identificadores de alumnos y calificaciones. No se incluyen tests automatizados como parte de la entrega.
- **Validación de claves y relaciones:** sin duplicados en cursos por `(Anyo, codigo)` ni en contenidos por `(Anyo, codigo, ensenanza, curso)`. En alumnos hay **123 filas adicionales con `(Anyo, NIA)` repetido**: no se puede asumir que ese par sea único sin revisar las matrículas. Hay **188 calificaciones** cuyo `(Anyo, alumno)` no existe como `(Anyo, NIA)` en alumnos; todas las referencias `(Anyo, contenido)` y `(Anyo, curso)` existen en contenidos y cursos, respectivamente. Queda resolver las incidencias antes de dar por válida la integridad referencial.
- **Comprobación de privacidad:** todas las filas de los cuatro JSON contienen exactamente los campos permitidos en `CAMPOS`; no se exportan nombres, apellidos, documentos, teléfonos, correos, SIP ni expediente. La búsqueda de los NIA originales del XML de alumnos como tokens en los cuatro JSON devuelve **0 coincidencias**. Esto no elimina el riesgo de reidentificación por los campos retenidos.
- **Capturas entregadas:** [ejecución y cuatro JSON generados](docs/evidencias/ingesta.png), [alumnos](docs/evidencias/alumnos.png), [contenidos](docs/evidencias/contenidos.png) y [cursos](docs/evidencias/cursos.png). El archivo entregado como [calificaciones](docs/evidencias/calificaciones.png) repite la vista de alumnos; no constituye una captura del contenido de calificaciones.

| Curso / `Anyo` | Alumnos | Cursos | Contenidos | Calificaciones |
| --- | ---: | ---: | ---: | ---: |
| 2021-22 / 2021 | 1.341 | 70 | 265 | 18.906 |
| 2022-23 / 2022 | 1.411 | 71 | 278 | 20.324 |
| 2023-24 / 2023 | 1.445 | 68 | 260 | 19.130 |
| 2024-25 / 2024 | 1.465 | 94 | 372 | 22.510 |
| 2025-26 / 2025 | 1.531 | 110 | 513 | 25.944 |
| **Total** | **7.193** | **413** | **1.688** | **106.814** |

### Siguientes bloques · ETL y visualización

- **Objetivo:** transformar los datos con Spark y construir el dashboard en Power BI.
- **Pasos realizados:** pendientes de implementación.
- **Problemas encontrados y solución:** pendientes de registrar.
- **Resultado:** pendiente de definir y validar el modelo analítico y sus indicadores.

## Decisiones técnicas

| Decisión | Alternativa considerada | Motivo |
| --- | --- | --- |
| MongoDB 7 en Docker | Instalación nativa de MongoDB | Facilita reproducir el entorno y aislar las dependencias |
| XML → JSON raw → MongoDB | Cargar directamente el XML en una base relacional | La ingesta se puede verificar y reprocesar sin depender de MongoDB |
| Ingesta batch | Captura en streaming | El origen disponible consiste en exportaciones XML puntuales |
| Biblioteca estándar (`ElementTree`) | `pandas.read_xml` | Control explícito de atributos, cabeceras y campos; ninguna dependencia adicional |
| Hash compartido y selección explícita de campos | Sustituir únicamente el NIA de alumnos | Mantiene los cruces con calificaciones y evita conservar otros identificadores directos |
| Validación básica de estructura antes de escribir | Guardar sin comprobar atributos ni año | Evita generar JSON incompletos; no sustituye la revisión de relaciones del paso 5 |
| Un XML fusionado por tabla, con `Anyo` por registro | Leer las subcarpetas de cada año durante la ingesta | Mantiene las rutas sencillas del ejercicio sin perder la procedencia temporal |
| Spark y Power BI como destino previsto | Un único script con informes estáticos | Separa la transformación de datos de la exploración visual |

## Incidencias resueltas

| Incidencia | Solución / estado |
| --- | --- |
| Faltaba la sección de estructura del repositorio señalada en la revisión | Se documentan los archivos y carpetas, distinguiendo los elementos versionados de las carpetas locales vacías |
| Los directorios de datos vacíos no aparecían en Git | Ya existen archivos `.gitkeep` en `data/raw/`, `data/staged/` y `data/curated/` |
| Exportaciones y resultados podían entrar en Git | `.gitignore` excluye datos locales, XML, ZIP, secretos, entornos Python y cachés, preservando los `.gitkeep` |
| Enunciado con nombres de tablas contradictorios | Se documenta el criterio adoptado y se conservan los nombres reales de las exportaciones |

**Límite de privacidad:** el hash determinista sin secreto es una **seudonimización**, no una anonimización irreversible: un NIA de dominio reducido podría recuperarse por diccionario. Los datos geográficos y las fechas retenidas también pueden facilitar reidentificación. Por ello, incluso los JSON raw se tratan como restringidos y no se publican. Para uso real fuera de la práctica, valorar HMAC con clave secreta y minimización adicional de campos.
