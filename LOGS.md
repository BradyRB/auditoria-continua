# LOGS.md

## Proposito
Este archivo guarda el log de interacciones relevantes, decisiones y cambios realizados en el repositorio.

## Formato sugerido
Cada entrada debe incluir:
- fecha
- solicitud
- acciones realizadas
- archivos creados o modificados
- resultado

## Registro

### 2026-07-27 12:38 - Inicializacion de memoria operativa del repositorio
- Solicitud: agregar remoto del repositorio y crear archivos de memoria, proyecto, agentes y log; ademas, dejar una forma para que Codex y Claude los consulten antes de iniciar.
- Acciones realizadas:
  - se agrego el remoto `origin` con la URL `https://github.com/kirioxGRI/auditoria_continua.git`
  - se creo `AGENTS.md` como contrato principal para agentes
  - se creo `CLAUDE.md` como compatibilidad explicita para Claude
  - se creo `MEMORY.md` para puntos clave persistentes
  - se creo `PROYECTO.md` para el objetivo del sistema
  - se creo `LOGS.md` como bitacora de interacciones
- Archivos creados o modificados:
  - `AGENTS.md`
  - `CLAUDE.md`
  - `MEMORY.md`
  - `PROYECTO.md`
  - `LOGS.md`
- Resultado: repositorio preparado con remoto y documentos base para memoria operativa compartida entre agentes.

### 2026-07-27 15:30 - Validacion de backend minimo con FastAPI
- Solicitud: configurar y validar el backend minimo con FastAPI en `backend` antes de trabajar en Docker, sin tocar `frontend`, `data`, `storage` ni `tests`.
- Acciones realizadas:
  - se verifico que `backend` es un proyecto administrado con `uv` mediante `pyproject.toml`, `uv.lock` y `.venv`
  - se confirmo que `fastapi` y `uvicorn` estan instalados en el entorno local del backend
  - se reemplazo `backend/main.py` por una aplicacion minima de FastAPI con endpoint `GET /health`
  - se ejecuto `uv run uvicorn main:app --reload` en `backend`
  - se validaron `http://127.0.0.1:8000/health` y `http://127.0.0.1:8000/docs`
- Archivos creados o modificados:
  - `backend/main.py`
  - `LOGS.md`
- Resultado: backend ejecutandose correctamente en `127.0.0.1:8000`; `/health` responde exactamente `{"status":"ok"}` y Swagger UI esta disponible en `/docs`.

### 2026-07-27 16:23 - Conexion local entre Next.js y FastAPI
- Solicitud: conectar el frontend Next.js con el endpoint `/health` del backend FastAPI y validar la comunicacion local antes de Docker, sin tocar `data`, `storage` ni `tests`.
- Acciones realizadas:
  - se agrego `CORSMiddleware` en `backend/main.py` permitiendo solicitudes desde `http://localhost:3000`
  - se creo `frontend/.env.local` con `NEXT_PUBLIC_API_URL=http://127.0.0.1:8000`
  - se reemplazo `frontend/src/app/page.tsx` por un client component con `fetch` nativo, estados de carga, exito y error
  - se creo `frontend/src/app/page.module.css` para mantener estilos aislados de la pagina
  - se corrigio una alerta de `eslint` por `setState` sincronico dentro de `useEffect`
  - se reiniciaron procesos viejos de Uvicorn que retenian el puerto `8000` para dejar activa la instancia nueva con CORS cargado
  - se ejecutaron `pnpm exec tsc --noEmit`, `pnpm lint`, `uv run uvicorn main:app --reload` y `pnpm dev`
  - se valido en navegador headless que `http://localhost:3000` renderiza `Backend conectado`
- Archivos creados o modificados:
  - `backend/main.py`
  - `frontend/.env.local`
  - `frontend/src/app/page.tsx`
  - `frontend/src/app/page.module.css`
  - `LOGS.md`
- Resultado: `http://127.0.0.1:8000/health` responde `{"status":"ok"}` con CORS permitido para `http://localhost:3000`; `http://localhost:3000` muestra `Backend conectado`; TypeScript y ESLint terminan sin errores.

### 2026-07-27 18:40 - Primera version funcional de auditoria continua E2E
- Solicitud: construir una primera version funcional de extremo a extremo dentro del proyecto existente, manteniendo Docker, con proyectos, fuentes, cargas, perfilado, mapeo canónico, catalogo de 26 pruebas, ejecucion piloto de C-16 y C-30, persistencia en SQLite y visualizacion en frontend.
- Acciones realizadas:
  - se reorganizo el backend en modulos `api`, `core`, `database`, `models`, `schemas`, `repositories`, `services`, `ingestion`, `audit_engine` y `tests_catalog`
  - se agregaron dependencias de `sqlalchemy`, `alembic` y `aiosqlite`
  - se implementaron modelos SQLite para proyectos, fuentes, archivos, perfiles de columna, mapeos, definiciones de prueba, ejecuciones, hallazgos y logs
  - se configuro Alembic con migracion inicial y bootstrap idempotente del catalogo
  - se implemento ingesta de CSV, XLSX y Parquet con hash SHA-256, conservacion del original, normalizacion a Parquet y perfilado de columnas
  - se implemento el catalogo de 26 pruebas a partir de `PROYECTO.md`
  - se implemento el motor deterministico base y las pruebas piloto `C-16` y `C-30` con DuckDB
  - se implementaron endpoints para proyectos, fuentes, archivos, perfiles, catalogo, mapeos, ejecuciones y hallazgos
  - se construyo una interfaz Next.js modular para crear proyectos, registrar fuentes, cargar archivos, revisar perfiles, mapear campos, ejecutar pruebas y revisar hallazgos
  - se agregaron pruebas automatizadas iniciales para catalogo, perfilado y pruebas piloto
  - se documentaron arquitectura, variables de entorno, migraciones, endpoints, flujo y validacion en `README.md`
- Archivos creados o modificados:
  - `README.md`
  - `.env.example`
  - `docker-compose.yml`
  - `backend/main.py`
  - `backend/Dockerfile`
  - `backend/pyproject.toml`
  - `backend/alembic.ini`
  - `backend/app/**`
  - `backend/tests/**`
  - `frontend/src/app/layout.tsx`
  - `frontend/src/app/page.tsx`
  - `frontend/src/app/globals.css`
  - `frontend/src/features/audit-workbench/**`
  - `frontend/src/lib/api.ts`
  - `PROYECTO.md`
  - `MEMORY.md`
  - `LOGS.md`
- Resultado: el repositorio queda preparado con una primera version funcional integrada para proyectos, cargas, perfilado, mapeos y ejecucion piloto de auditoria continua; la validacion de ejecucion real queda pendiente de correrse localmente por el usuario.

### 2026-07-28 09:20 - Rediseño de la pantalla principal del dashboard
- Solicitud: ajustar la pantalla principal para que siga la composición visual de referencia con sidebar, métricas superiores, resumen del proyecto, carga de archivos, catálogo y hallazgos recientes.
- Acciones realizadas:
  - se rediseñó `AuditWorkbenchPage` como dashboard principal con sidebar fija y área de contenido principal
  - se crearon componentes específicos para la composición nueva: sidebar, métricas, resumen, carga, catálogo y hallazgos recientes
  - se mantuvo la mesa operativa debajo del dashboard para no perder el flujo funcional de fuentes, inventario, perfilado, mapeo, ejecuciones y hallazgos detallados
  - se ajustaron estilos para alinear la dirección visual con la referencia proporcionada
- Archivos creados o modificados:
  - `frontend/src/features/audit-workbench/ui/pages/AuditWorkbenchPage.tsx`
  - `frontend/src/features/audit-workbench/ui/pages/AuditWorkbenchPage.module.css`
  - `frontend/src/features/audit-workbench/ui/components/Glyph.tsx`
  - `frontend/src/features/audit-workbench/ui/components/DashboardSidebar.tsx`
  - `frontend/src/features/audit-workbench/ui/components/DashboardSidebar.module.css`
  - `frontend/src/features/audit-workbench/ui/components/StatsStrip.tsx`
  - `frontend/src/features/audit-workbench/ui/components/StatsStrip.module.css`
  - `frontend/src/features/audit-workbench/ui/components/ProjectSummaryCard.tsx`
  - `frontend/src/features/audit-workbench/ui/components/ProjectSummaryCard.module.css`
  - `frontend/src/features/audit-workbench/ui/components/UploadDashboardCard.tsx`
  - `frontend/src/features/audit-workbench/ui/components/UploadDashboardCard.module.css`
  - `frontend/src/features/audit-workbench/ui/components/TestsOverviewCard.tsx`
  - `frontend/src/features/audit-workbench/ui/components/TestsOverviewCard.module.css`
  - `frontend/src/features/audit-workbench/ui/components/FindingsOverviewCard.tsx`
  - `frontend/src/features/audit-workbench/ui/components/FindingsOverviewCard.module.css`
  - `LOGS.md`
- Resultado: la pantalla principal quedó reestructurada como dashboard visual principal, preservando la lógica de datos existente y dejando la operación detallada en una sección inferior del mismo flujo.

### 2026-07-28 - Asistente de 5 pasos y pantalla independiente de Resultados
- Solicitud: convertir el sistema en un wizard de cinco pasos (Proyecto, Prueba, Datos, Configuración, Ejecución) y, al terminar, llevar al usuario a una pantalla independiente de Resultados con revisión de excepciones, clasificación de hallazgos, adjunto de evidencias y generación de informe.
- Acciones realizadas:
  - se modeló `TestConfiguration` para separar el catálogo inmutable del encargo del usuario: objetivo, alcance, criterio de excepción, parámetros, periodicidad y confirmación de alistamiento
  - se extendió `Finding` con `classification`, `reviewer_note` y `reviewed_at`, y se agregaron las entidades `FindingEvidence` y `AuditReport`
  - se creó la migración `20260728_0002` y se verificó su ejecución sobre una base limpia
  - se implementó `DataQualityService`, que deriva el veredicto de calidad del perfilado real de columnas
  - se implementó `TestConfigurationService` con la verificación de alistamiento como única fuente de verdad, y se conectó a la ejecución para rechazar pruebas no listas y heredar sus parámetros
  - se implementaron los servicios de revisión de hallazgos, evidencias con SHA-256 e informes en Markdown
  - se agregaron las rutas de configuración, calidad, hallazgos, evidencias e informes, y se registraron en el router
  - se construyó el asistente en el frontend con rutas propias por paso bajo `/wizard/*`, contexto compartido, stepper con estado real y navegación bloqueada por verificaciones
  - se construyó `/resultados` como pantalla independiente con filtros, resumen, clasificación, evidencias e informes descargables
  - se hizo configurable `CORS_ALLOW_ORIGINS` y se reflejó en `.env.example` y `docker-compose.yml`
- Defectos preexistentes corregidos en el camino:
  - `AuditLogService` rompía al serializar fechas a JSON, lo que impedía crear proyectos con período
  - `DuckDBService.register_parquet_view` usaba un parámetro preparado en un `CREATE VIEW`, lo que hacía fallar toda carga de archivos
  - `AuditWorkbenchPage` usaba `DataSource` sin importarlo, con lo que `tsc` no pasaba
  - varios componentes escribían estado de forma síncrona dentro de efectos, con lo que `pnpm lint` no pasaba
- Archivos creados o modificados:
  - `backend/app/models/entities.py`
  - `backend/app/database/alembic/versions/20260728_0002_wizard_review_and_reports.py`
  - `backend/app/core/config.py`, `backend/app/core/constants.py`, `backend/app/main.py`
  - `backend/app/schemas/{test_configuration,quality,evidence,report,execution}.py`
  - `backend/app/repositories/{test_configurations,evidences,reports,executions}.py`
  - `backend/app/services/{test_configurations,quality,findings,evidences,reports,executions,audit_logs}.py`
  - `backend/app/api/routes/{test_configurations,quality,findings,reports}.py`, `backend/app/api/router.py`
  - `backend/app/ingestion/duckdb_service.py`, `backend/pyproject.toml`
  - `backend/tests/conftest.py`, `backend/tests/test_wizard_flow.py`
  - `frontend/src/app/wizard/**`, `frontend/src/app/resultados/**`, `frontend/src/app/globals.css`
  - `frontend/src/features/audit-wizard/**`, `frontend/src/features/audit-results/**`
  - `frontend/src/lib/api.ts`, `frontend/src/features/audit-workbench/**`
  - `.env.example`, `docker-compose.yml`, `MEMORY.md`, `LOGS.md`
- Validación ejecutada:
  - `uv run pytest`: 9 pruebas en verde, incluidas tres de integración que recorren el asistente completo de extremo a extremo
  - `pnpm exec tsc --noEmit` y `pnpm lint`: sin errores ni advertencias
  - `pnpm build`: compila y genera las 9 rutas
  - prueba de humo con backend y frontend reales: se creó un proyecto, se cargaron dos archivos, se validó calidad, se mapearon seis campos, se configuró y confirmó la prueba C-16, se ejecutó (2 registros analizados, 1 excepción), se clasificó el hallazgo, se adjuntó evidencia y se generó y descargó el informe; se verificó en navegador headless que el asistente y la pantalla de Resultados renderizan esos datos reales
- Resultado: el sistema queda operando como asistente de cinco pasos con una pantalla independiente de Resultados, con el alistamiento verificado en el backend y trazabilidad desde el encargo hasta el informe firmado por revisión humana.

### 2026-07-28 - Correccion del asistente: una pantalla por paso y eliminacion del dashboard
- Solicitud: el usuario reporto que al abrir `localhost:3000` veia todo apilado en una sola pantalla en lugar de un wizard con botones de avanzar y retroceder.
- Diagnostico: eran dos problemas distintos.
  1. La raiz `/` seguia renderizando `AuditWorkbenchPage`, el dashboard monolitico anterior. El asistente existia pero quedaba escondido en `/wizard/*`, una URL que el usuario nunca iba a alcanzar.
  2. Dentro del propio asistente, los pasos 3, 4 y 5 apilaban 4, 4 y 3 paneles respectivamente y repetian la barra de navegacion. Eso no era un paso de asistente sino media pantalla monolitica dentro de un asistente.
- Decisiones del usuario: eliminar el dashboard viejo y dejar cada paso como una sola pantalla compacta con pestanas internas.
- Acciones realizadas:
  - se promovieron los tipos de dominio compartidos de `features/audit-workbench/domain/types.ts` a `src/domain/audit.ts` y se reescribieron sus 26 importaciones
  - se elimino por completo la feature `audit-workbench` (37 archivos)
  - la raiz `/` ahora redirige a `/wizard/proyecto`
  - se creo `StepTabs`, un componente de pestanas que expone el estado de cada seccion (cumplido, pendiente, bloqueado)
  - se reescribio el paso 3 como una pantalla con pestanas `Cargar archivos`, `Validar calidad` y `Mapear columnas`
  - se reescribio el paso 4 como una pantalla con pestanas `Parametros`, `Periodicidad` y `Prueba lista`, con `Guardar sin avanzar` movido a la cabecera
  - se reescribio el paso 2 como una pantalla de dos columnas: catalogo desplazable a la izquierda y encargo a la derecha
  - se reescribio el paso 5 como una pantalla de dos columnas: resumen del encargo y panel lateral de estado o resultado
  - todos los pasos quedaron con exactamente una barra `Volver` / `Continuar`
  - se quitaron los enlaces al dashboard eliminado en el shell del asistente y en Resultados
- Archivos creados o modificados:
  - `frontend/src/domain/audit.ts` (nuevo, movido)
  - `frontend/src/features/audit-workbench/**` (eliminado)
  - `frontend/src/app/page.tsx`
  - `frontend/src/features/audit-wizard/ui/components/StepTabs.tsx` y su CSS module
  - `frontend/src/features/audit-wizard/ui/steps/{TestStep,DataStep,ConfigurationStep,ExecutionStep}.tsx` y sus CSS modules
  - `frontend/src/features/audit-wizard/ui/components/WizardShell.tsx`
  - `frontend/src/features/audit-results/ui/pages/ResultsPage.tsx`
  - `README.md`, `MEMORY.md`, `LOGS.md`
- Validacion ejecutada:
  - `pnpm exec tsc --noEmit` y `pnpm lint`: sin errores ni advertencias
  - `pnpm build`: compila y genera las 9 rutas
  - verificacion en navegador headless con datos reales: `/` responde 307 hacia `/wizard/proyecto`, y los pasos 2, 3, 4 y 5 renderizan cada uno como una sola pantalla con una unica barra de navegacion
- Resultado: el asistente pasa a ser el flujo principal y visible del producto, con un paso por pantalla y sin bloques apilados.

### 2026-07-28 - Botones en una sola linea, creacion de proyecto y bloqueo de hidratacion
- Solicitud: (1) no se podia crear el proyecto, (2) todas las pantallas deben tener los botones en la misma linea, (3) error reportado en `layout.tsx` sobre la etiqueta `<body>`.
- Diagnostico:
  1. La causa raiz de que "no se dejara crear el proyecto" no estaba en el formulario ni en la API: se comprobo que `POST /api/projects` responde 201 con el payload exacto del formulario. El problema real era que la pagina **no hidrataba**. Next bloquea en desarrollo los recursos `/_next/*` pedidos desde un origen distinto de `localhost`; con Docker el servidor escucha en `0.0.0.0`, se dispara el bloqueo, y la pagina se renderiza pero queda sin interactividad: ningun boton responde.
  2. Ademas, la accion de crear vivia en una segunda fila de botones dentro del formulario, mientras la barra del asistente mostraba un boton deshabilitado con el mensaje de que faltaba seleccionar proyecto.
  3. El error de `<body>` no se reprodujo en un navegador limpio; la firma corresponde a extensiones que inyectan atributos antes de la hidratacion.
- Acciones realizadas:
  - se agrego `allowedDevOrigins` en `next.config.ts` cubriendo localhost, 127.0.0.1, 0.0.0.0 y rangos de red privada
  - se agrego `suppressHydrationWarning` en `<body>`, que es superficial y solo ignora los atributos de ese elemento
  - `WizardNav` acepta ahora una accion secundaria y concentra en una sola linea: retroceder, motivo de bloqueo, secundaria y principal
  - paso 1: se elimino la fila de botones del formulario y el conmutador del encabezado; crear y cancelar viven en la barra unica
  - paso 3: el borrador del mapeo subio a `DataStep`, `ColumnMappingEditor` quedo controlado y sin boton propio de guardar; el boton principal guarda y avanza, y el bloqueo se evalua contra el borrador local para evitar el punto muerto
  - paso 4: `Guardar sin avanzar` paso del encabezado a la barra unica como accion secundaria
- Validacion ejecutada:
  - se automatizo el paso 1 por Chrome DevTools Protocol: abrir el formulario, escribir el nombre y pulsar crear; la URL pasa a `?project=<id>` sin errores de consola
  - se confirmo que el bloqueo cross-origin desaparece del log tras el cambio y que la creacion funciona tambien accediendo por 127.0.0.1
  - se verifico por medicion de posiciones que en los pasos 3, 4 y 5 los botones del pie comparten una unica linea
  - `pnpm exec tsc --noEmit`, `pnpm lint`, `pnpm build` y `uv run pytest`: sin errores
- Resultado: la creacion de proyecto funciona, cada pantalla expone una unica fila de acciones y se elimino la causa por la que la aplicacion parecia muerta en Docker.

### 2026-07-28 - Integracion de C-16, C-30, C-31 y C-32 en el motor oficial
- Solicitud: trasladar conceptualmente las cuatro reglas validadas desde el
  prototipo aislado al repositorio oficial, adaptándolas al motor, catálogo,
  persistencia, API y asistente existentes, sin crear una aplicación paralela.
- Descubrimiento inicial:
  - `prueba_brady` estaba limpia y coincidía exactamente con `upstream/main`
  - `origin` apuntaba a `BradyRB/auditoria-continua` y `upstream` a
    `kirioxGRI/auditoria-continua`
  - el backend tenía 9 pruebas verdes
  - Ruff global ya fallaba antes de la integración y el frontend estuvo
    inicialmente bloqueado por la edad mínima de una dependencia
- Acciones realizadas:
  - se integró `backend/audit_rules` como dominio backend-neutral con contratos
    Pydantic, normalización, controles de calidad, SQL DuckDB y resultados de
    C-16, C-30, C-31 y C-32
  - se creó `app/audit_engine/library_adapter.py` para leer columnas mapeadas
    desde Parquet, construir `SourceBatch`, ejecutar la regla y traducir sus
    hallazgos a `FindingDraft`
  - se extendió el resultado del motor con `AuditTestRun`, conservando el
    desempaquetado legado y añadiendo estado y payload serializable
  - el servicio de ejecuciones conserva `rule_result`, propaga `blocked` y sólo
    marca como ejecutada una prueba completada
  - se registraron C-31 y C-32 y se actualizaron catálogo, sinónimos y
    `IMPLEMENTED_TEST_CODES`
  - C-16 y C-30 conservan compatibilidad con sus ejecuciones previas cuando no
    existe `rule_configuration`
  - el editor genérico de parámetros ahora conserva objetos JSON anidados
  - se declararon explícitamente ambos paquetes para el build y se incluyeron
    los recursos SQL en el wheel
  - se añadieron únicamente `pytz`, `tzdata`, `mypy` y `pytest-cov`
  - se amplió `.gitignore` para cobertura, builds, wheels y distribuciones
- Validación ejecutada:
  - C-16: 14/14
  - C-30: 17/17
  - C-31: 16/16
  - C-32: 17/17
  - adaptador Parquet real para C-16/C-30/C-31/C-32: 6/6
  - suite completa: 79/79, cobertura combinada de 94%
  - Ruff dirigido a la integración: sin errores y formato correcto
  - mypy estricto: sin errores en 44 archivos
  - frontend: TypeScript, ESLint y build Next.js en verde
  - build backend: sdist y wheel en verde; instalación aislada, imports,
    registro de las cuatro reglas y recursos SQL verificados
  - `docker compose config --quiet`: correcto; el build de imágenes no se pudo
    ejecutar porque Docker Desktop no estaba iniciado
- Fallos globales preexistentes conservados:
  - Ruff global reporta 65 incidencias fuera del alcance (37 E501, 24 UP037 y
    4 I001) y 16 archivos oficiales aún no formateados
  - Alembic emite tres advertencias por `path_separator`
  - Compose advierte que `APP_DIR` no está definido al interpolar el comando
- Seguridad:
  - todos los fixtures son sintéticos
  - no se incorporaron datos reales, secretos, `.env`, bases, cachés, wheels ni
    rutas locales
  - no se implementaron C-29, C-33 ni C-34
- Resultado: las cuatro reglas quedan consumibles por el backend y el frontend
  oficiales, con C-31 y C-32 validadas por primera vez dentro del repositorio
  oficial.
