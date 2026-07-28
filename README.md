# Kiriox · Auditoría Continua

Primera versión funcional de extremo a extremo para:

- crear proyectos de auditoría
- registrar fuentes de datos
- cargar CSV, XLSX y Parquet
- conservar originales y normalizar a Parquet
- perfilar estructura y calidad
- mapear columnas a campos canónicos
- registrar el catálogo de 26 pruebas
- ejecutar C-16, C-30, C-31 y C-32 con DuckDB
- persistir estado, ejecuciones y hallazgos en SQLite
- visualizar el flujo desde Next.js

## Arquitectura implementada

- `frontend/`: Next.js App Router con una mesa de trabajo modular para proyectos, cargas, mapeos, ejecuciones y hallazgos.
- `backend/`: FastAPI con estructura modular `api`, `core`, `database`, `models`, `schemas`, `repositories`, `services`, `ingestion`, `audit_engine`, `tests_catalog`.
- `SQLite`: estado transaccional de proyectos, fuentes, archivos, mapeos, ejecuciones, hallazgos y logs.
- `DuckDB`: motor analítico por proyecto en `/storage/duckdb/{project_id}.duckdb`.
- `/data/uploads`: conservación de archivos originales.
- `/data/normalized`: datasets normalizados en Parquet.

## Variables de entorno

- `DATA_DIR=/data`
- `STORAGE_DIR=/storage`
- `DATABASE_URL=sqlite+aiosqlite:////storage/auditoria.db`
- `MAX_UPLOAD_SIZE_MB=500`
- `CORS_ALLOW_ORIGINS=http://localhost:3000,http://127.0.0.1:3000`
- `NEXT_PUBLIC_API_URL=http://localhost:8000`

Usa `.env.example` como referencia.

## Cómo levantar el sistema

### Docker

```powershell
cd E:\CODE\AUDITORIA_CONTINUA
docker compose up --build -d backend frontend
start http://localhost:3000
start http://localhost:8000/docs
```

### Desarrollo local sin Docker

Backend:

```powershell
cd E:\CODE\AUDITORIA_CONTINUA\backend
uv run uvicorn main:app --host 0.0.0.0 --port 8000 --reload
```

Frontend:

```powershell
cd E:\CODE\AUDITORIA_CONTINUA\frontend
pnpm dev
```

## Migraciones

Alembic quedó configurado con una migración inicial.

```powershell
cd E:\CODE\AUDITORIA_CONTINUA\backend
uv run alembic upgrade head
```

La aplicación también intenta ejecutar migraciones al iniciar el backend mediante el `lifespan`.

## Pruebas y validación

Backend:

```powershell
cd E:\CODE\AUDITORIA_CONTINUA\backend
uv run pytest
uv run ruff check .
```

Frontend:

```powershell
cd E:\CODE\AUDITORIA_CONTINUA\frontend
pnpm lint
pnpm build
```

Docker:

```powershell
cd E:\CODE\AUDITORIA_CONTINUA
docker compose config
docker compose up --build -d
docker compose ps
docker compose logs --tail=100 backend
docker compose logs --tail=100 frontend
```

## Endpoints principales

- `GET /health`
- `POST /api/projects`
- `GET /api/projects`
- `GET /api/projects/{project_id}`
- `PUT /api/projects/{project_id}`
- `POST /api/projects/{project_id}/sources`
- `GET /api/projects/{project_id}/sources`
- `POST /api/projects/{project_id}/files`
- `GET /api/projects/{project_id}/files`
- `GET /api/files/{file_id}`
- `GET /api/files/{file_id}/profile`
- `GET /api/tests`
- `GET /api/tests/{test_code}`
- `GET /api/projects/{project_id}/mappings`
- `PUT /api/projects/{project_id}/mappings`
- `POST /api/projects/{project_id}/executions`
- `GET /api/projects/{project_id}/executions`
- `GET /api/executions/{execution_id}`
- `GET /api/executions/{execution_id}/findings`

Calidad de datos y definición de la prueba:

- `GET /api/projects/{project_id}/data-quality`
- `GET /api/files/{file_id}/quality`
- `GET /api/projects/{project_id}/test-configurations`
- `PUT /api/projects/{project_id}/test-configurations`
- `GET /api/projects/{project_id}/test-configurations/{test_code}`
- `GET /api/projects/{project_id}/test-configurations/{test_code}/readiness`

Resultados, evidencias e informes:

- `GET /api/projects/{project_id}/findings`
- `PATCH /api/findings/{finding_id}`
- `GET /api/findings/{finding_id}/evidences`
- `POST /api/findings/{finding_id}/evidences`
- `GET /api/evidences/{evidence_id}/download`
- `DELETE /api/evidences/{evidence_id}`
- `POST /api/executions/{execution_id}/report`
- `GET /api/projects/{project_id}/reports`
- `GET /api/reports/{report_id}/download`

## Formatos soportados

- CSV
- XLSX
- Parquet

## Flujo funcional

El producto se opera como un asistente de cinco pasos, seguido de una pantalla
independiente de resultados.

| Paso | Ruta | Qué resuelve |
| --- | --- | --- |
| 1. Proyecto | `/` y `/wizard/proyecto` | Crear o seleccionar el proyecto. |
| 2. Prueba | `/wizard/prueba` | Elegir la prueba del catálogo y declarar objetivo, alcance y criterio de excepción. |
| 3. Datos | `/wizard/datos` | Cargar archivos, validar su calidad y mapear columnas al modelo canónico. |
| 4. Configuración | `/wizard/configuracion` | Definir parámetros y periodicidad, y confirmar que la prueba está lista. |
| 5. Ejecución | `/wizard/ejecucion` | Revisar el resumen del encargo y ejecutar la prueba. |
| 6. Resultados | `/resultados` | Revisar excepciones, clasificar hallazgos, adjuntar evidencias y generar el informe. |

La raíz `/` entra directo al paso 1: el asistente es el flujo principal del
producto, no una pantalla secundaria. El proyecto y la prueba viajan en la URL
(`?project=&test=`), de modo que cada paso se puede recargar y compartir.

Cada paso es **una sola pantalla** con **una sola barra de navegación**
(`← Volver` / `Continuar →`) al pie. Los pasos con varias tareas internas las
resuelven con pestañas dentro de la misma pantalla, no apilando bloques:

- Paso 3: `Cargar archivos` · `Validar calidad` · `Mapear columnas`
- Paso 4: `Parámetros` · `Periodicidad` · `Prueba lista`

Las pestañas muestran su propio estado (`✓` cumplido, `•` pendiente,
`!` bloqueado) para que se vea qué falta sin tener que entrar a cada una.

### Reglas del asistente

- Un paso sólo queda marcado como cumplido cuando su resultado existe en el
  backend, no cuando el usuario lo visitó.
- El alistamiento lo calcula el backend en el endpoint `readiness`. La casilla
  "la prueba está lista" sólo puede confirmarse si todas las verificaciones
  bloqueantes pasan, y la ejecución se rechaza si la prueba fue definida con el
  asistente y no está lista.
- La calidad de datos se deriva del perfilado real de columnas. Un veredicto
  `blocked` impide ejecutar.
- La clasificación de una excepción es siempre humana. El motor no cierra
  hallazgos ni declara fraude por sí solo.
- El informe excluye por defecto falsos positivos y no aplica, y deja constancia
  cuando quedan excepciones sin clasificar.

## Decisiones técnicas

- SQLite se usa para el estado transaccional por simplicidad operativa en esta fase.
- DuckDB se usa por proyecto para cruces y conciliaciones analíticas reproducibles.
- Los mapeos son determinísticos por nombres normalizados y confirmación humana.
- El catálogo de 26 pruebas se carga de forma idempotente desde `PROYECTO.md`.
- Las reglas C-16, C-30, C-31 y C-32 viven en `backend/audit_rules` como
  dominio backend-neutral; `app/audit_engine/library_adapter.py` traduce los
  Parquet mapeados y sus resultados al servicio, persistencia y API existentes.
- `rule_configuration` y `source_metadata` son parámetros JSON explícitos.
  El motor no inventa fechas de corte, tolerancias, signos ni vigencia de fuentes.

## Limitaciones actuales

- C-16, C-30, C-31 y C-32 están implementadas con ejecución determinística. Las
  demás pruebas del catálogo permanecen no disponibles.
- No hay autenticación todavía.
- No hay IA ni matching probabilístico avanzado.
- La detección de codificación CSV es razonable, no exhaustiva.
- No se implementaron C-29, C-33, C-34 ni las demás pruebas pendientes.

## Próximo trabajo pendiente

- endurecer validaciones y pruebas de API completas
- agregar más pruebas del catálogo
- mejorar UX de edición de mapeos y detalle de ejecuciones
- incorporar trazabilidad más rica de transformaciones por columna
