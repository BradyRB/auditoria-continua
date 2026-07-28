# MEMORY.md

## Puntos clave del repositorio
- Proyecto: Kiriox `auditoria_continua`
- Objetivo: construir un sistema de auditoria continua de clase mundial
- Enfoque: arquitectura modular, trazabilidad total y orientacion a produccion
- Repositorio remoto principal: `https://github.com/kirioxGRI/auditoria-continua.git` (con guion; la URL antigua `auditoria_continua` con guion bajo quedó como redirección)

## Principios permanentes
- Pensar y construir como dueno del sistema completo.
- Priorizar auditabilidad, claridad matematica, mantenibilidad, seguridad y escalabilidad.
- No implementar soluciones mecanicas ni de corto plazo si existe una alternativa mas solida.
- Mantener separacion estricta entre analisis lineal y analisis estructural basado en grafos.

## Modelo de dominio esperado
- procesos
- obligaciones
- tareas
- funciones
- riesgos
- controles
- pruebas
- evidencias

## Reglas tecnicas
- Base objetivo del producto: Next.js como capa de aplicacion y frontend.
- Diseno modular y mantenible desde el inicio.
- Frontend totalmente componentizado por responsabilidad.
- Cada componente debe tener su propio archivo y sus propios estilos.
- Evitar componentes gigantes, estilos mezclados y logica acoplada.

## Regla de trabajo para agentes
Antes de iniciar cualquier tarea, el agente debe leer:

1. `AGENTS.md`
2. `PROYECTO.md`
3. `MEMORY.md`
4. `LOGS.md`

## Regla de actualizacion
- Actualizar este archivo solo con decisiones duraderas, principios estables o contexto que deba persistir entre sesiones.

## Decisiones duraderas de esta fase
- SQLite queda como estado transaccional base de la aplicación en esta etapa.
- DuckDB se organiza por proyecto en `/storage/duckdb/{project_id}.duckdb`.
- Los originales viven en `/data/uploads` y los datasets normalizados en `/data/normalized`.
- El catálogo de pruebas se siembra de forma idempotente en el arranque del backend.
- El mapeo canónico en esta fase es determinístico y requiere confirmación humana.
- Los `source_type` de compatibilidad de C-16 son `terminated_employees` y
  `active_directory`. El contrato validado acepta además
  `ad_authentication_events`.
- C-30 usa `loan_portfolio_subledger`, `general_ledger_balances` y
  `account_mapping`; C-31 usa `deposit_subledger`,
  `general_ledger_deposit_balances` y `deposit_account_mapping`; C-32 usa
  `core_balances`, `accounting_system_balances` y `core_accounting_mapping`.
- La lógica de dominio de C-16, C-30, C-31 y C-32 vive en
  `backend/audit_rules` y permanece desacoplada de FastAPI, SQLite y Next.js.
  `app/audit_engine/library_adapter.py` es la única traducción entre Parquet
  mapeado, contratos Pydantic, `FindingDraft` y el servicio de ejecuciones.
- Las reglas validadas reciben `rule_configuration` y `source_metadata` como
  JSON explícito. Nunca se inventan fecha de corte, vigencia de fuente,
  tolerancia, signo o política de mapeo. Una calidad bloqueante se conserva como
  estado de ejecución `blocked`.
- El resultado serializable completo de una regla se conserva en
  `AuditExecution.parameters["rule_result"]`; los hallazgos continúan en el
  modelo oficial `Finding`.
- C-16 y C-30 conservan un modo legado temporal cuando no reciben
  `rule_configuration`; C-31 y C-32 siempre exigen el contrato validado.

## Decisiones duraderas del asistente y de resultados
- El flujo de trabajo del producto es un asistente de cinco pasos (Proyecto, Prueba, Datos, Configuración, Ejecución) más una pantalla independiente de Resultados. Los pasos son rutas propias bajo `/wizard/*`; Resultados vive en `/resultados`.
- El asistente **es** el producto: la raíz `/` redirige al paso 1. Se eliminó el dashboard monolítico `AuditWorkbenchPage`, que tenía todas las operaciones apiladas en una sola pantalla y contradecía el flujo guiado.
- Regla de diseño del asistente: **un paso = una pantalla = una barra de navegación**. Ningún paso apila varios paneles ni repite los botones de avanzar y retroceder. Cuando un paso tiene varias tareas internas se resuelven con pestañas (`StepTabs`) dentro de la misma pantalla, y cada pestaña expone su estado (cumplido, pendiente, bloqueado).
- Todas las acciones de un paso viven en `WizardNav`, en una sola línea: retroceder a la izquierda, y a la derecha el motivo de bloqueo, la acción secundaria y la principal. Ningún componente interno puede abrir su propia fila de botones: si el usuario ve dos zonas de acciones no sabe cuál lo hace avanzar.
- El botón principal de un paso guarda y avanza en un solo gesto. El bloqueo se evalúa contra el borrador local, no contra el estado ya persistido, para que el usuario no quede atrapado esperando un guardado que el propio botón va a hacer.
- `allowedDevOrigins` en `next.config.ts` es obligatorio: en desarrollo Next bloquea los recursos `/_next/*` pedidos desde un origen distinto de `localhost`. Con Docker el servidor escucha en `0.0.0.0` y sin esa lista la página renderiza pero **no hidrata**, con lo que ningún botón responde y parece un error de la aplicación.
- `<body>` lleva `suppressHydrationWarning` porque las extensiones del navegador le inyectan atributos antes de que React hidrate.
- Los tipos de dominio compartidos entre el asistente y Resultados viven en `frontend/src/domain/audit.ts`, no dentro de una feature.
- El proyecto y la prueba viajan en la URL (`?project=&test=`) para que cada paso sea recargable y enlazable. El resto del estado se deriva siempre del backend.
- Se separa el catálogo inmutable (`AuditTestDefinition`) del encargo concreto del usuario (`TestConfiguration`: objetivo, alcance, criterio de excepción, parámetros y periodicidad). El catálogo propone; la organización decide.
- El alistamiento de una prueba lo calcula el backend en `GET /api/projects/{id}/test-configurations/{code}/readiness`. Es la única fuente de verdad: la casilla "prueba lista" sólo puede confirmarse si las verificaciones bloqueantes pasan, y la ejecución se rechaza si la configuración existe y no está lista.
- La calidad de datos se deriva del perfilado real de columnas, no de heurísticas ocultas. Veredictos: `passed`, `warning`, `blocked`. `blocked` impide ejecutar.
- La clasificación de un hallazgo es siempre humana (`confirmed_exception`, `false_positive`, `needs_more_information`, `not_applicable`). El motor nunca la asigna ni cierra un hallazgo por sí solo.
- Los informes se generan por ejecución, se persisten como Markdown en `/storage/reports/{project_id}` y excluyen por defecto los hallazgos descartados. Si quedan excepciones sin clasificar, el informe lo hace constar.
- Las evidencias se guardan en `/storage/evidence/{project_id}/{finding_id}` con SHA-256 para trazabilidad.
- `CORS_ALLOW_ORIGINS` es configurable por entorno; el backend ya no fija el origen de desarrollo.

## Convenciones de frontend confirmadas
- El proyecto usa Next.js 16 con App Router. `params` y `searchParams` son promesas y existen los helpers globales `PageProps<'/ruta'>` y `LayoutProps<'/ruta'>`. Antes de escribir código hay que leer `frontend/node_modules/next/dist/docs/`.
- El lint de React Compiler prohíbe `setState` síncrono dentro de efectos. Los patrones aceptados en este repo son `useTransition` para cargas y el ajuste de estado derivado durante el render comparando contra un valor sincronizado.
- Los tokens visuales compartidos viven como variables CSS en `globals.css`; cada componente los consume desde su propio CSS module.


## Stack
1. **Next.js** — frontend y panel de administración.
2. **Python + FastAPI** — backend, APIs y orquestación de pruebas.
3. **DuckDB** — ejecución de cruces, conciliaciones y consultas SQL analíticas.
4. **SQLite** — almacenamiento del estado, configuraciones, ejecuciones y hallazgos.
5. **Polars** — limpieza, transformación y normalización de archivos grandes.
6. **Pydantic** — validación de estructuras, parámetros y resultados.
7. **Pandas / OpenPyXL** — importación y exportación de Excel cuando sea necesario.
8. **PyArrow** — manejo eficiente de CSV, Parquet y transferencia de datos hacia DuckDB.
9. **Celery o RQ** — ejecución de pruebas en segundo plano.
10. **Redis** — cola de tareas y control temporal de ejecuciones.
11. **MinIO o almacenamiento local** — conservación de archivos originales y evidencias.
12. **LLM mediante API** — interpretación de resultados y generación de explicaciones.
13. **Docker Compose** — despliegue reproducible de todos los componentes.
14. **Pytest** — validación automática de las reglas de auditoría.
15. **GitHub Actions** — integración continua y ejecución de pruebas técnicas.

## Esto es lo que estamos construyendo:
## QUÉ HAREMOS
Programa de pruebas de auditoría para agente de inteligencia artificial

1. Propósito

Ejecutar pruebas automatizadas de auditoría continua orientadas a detectar fraude, incumplimientos de políticas, debilidades de control interno, accesos indebidos, conflictos de interés e inconsistencias entre sistemas en entidades financieras reguladas, especialmente cooperativas de ahorro y crédito.

El programa contiene:

7 pruebas sustantivas sobre una fuente o proceso específico.

19 cruces de datos entre fuentes independientes.

2. Rol del agente

El agente debe:

Validar que las fuentes requeridas estén disponibles, completas y correspondan al mismo período de análisis.

Normalizar identificadores antes de realizar cruces: cédula, RNC, número de empleado, usuario, cuenta, préstamo, garantía, teléfono, correo y dirección.

Ejecutar cada prueba utilizando parámetros, políticas y umbrales suministrados por la organización.

Identificar excepciones sin asumir que constituyen fraude confirmado.

Conservar trazabilidad hasta los registros de origen.

Cuantificar la cantidad de casos, los montos involucrados y la exposición potencial cuando los datos lo permitan.

Explicar con precisión por qué cada registro fue marcado.

Evitar falsos positivos mediante validaciones adicionales y reglas de exclusión documentadas.

No alterar registros, bloquear operaciones ni ejecutar acciones correctivas automáticamente.

Remitir los hallazgos a revisión humana.

3. Reglas generales de ejecución

No inventar valores, relaciones, políticas, umbrales ni datos faltantes.

Cuando falte información indispensable, declarar la prueba como no ejecutable e identificar los campos o fuentes ausentes.

Diferenciar entre coincidencia exacta, coincidencia parcial y coincidencia probabilística.

Registrar las transformaciones aplicadas a los datos.

Utilizar fechas de corte homogéneas en conciliaciones.

Evitar duplicar hallazgos cuando una misma excepción aparezca en varias reglas.

Tratar las coincidencias por apellido, dirección, teléfono o correo como indicios, no como prueba concluyente de parentesco o conflicto de interés.

En listas restrictivas, utilizar coincidencia fonética o difusa, pero exigir revisión humana antes de concluir que existe una correspondencia real.

4. Formato de salida por hallazgo

Cada excepción debe contener, como mínimo:

prueba_id: ""
prueba_nombre: ""
tipo: "sustantiva | cruce_de_datos"
periodo_analizado: ""
entidad_o_registro_afectado: ""
identificadores_clave: {}
regla_incumplida: ""
evidencia: []
fecha_evento: ""
monto_involucrado: null
nivel_confianza: "alto | medio | bajo"
severidad_preliminar: "critica | alta | media | baja"
explicacion: ""
fuentes_utilizadas: []
limitaciones: []
requiere_revision_humana: true

5. Pruebas sustantivas

P-02 — Evergreening o mora oculta

Propósito: Detectar cartera deteriorada que aparenta mantenerse vigente mediante reestructuraciones, refinanciamientos, reprogramaciones o nuevos desembolsos sucesivos.

Criterios de detección:

Renovaciones o reestructuraciones reiteradas del mismo deudor.

Cancelación de un préstamo seguida de un nuevo desembolso al mismo deudor en un intervalo corto.

Reprogramaciones que reinician la antigüedad de la obligación.

Cambios de clasificación de riesgo que no sean consistentes con el comportamiento de pago.

Datos requeridos:

Maestro de préstamos con fechas de originación, reestructuración y cancelación.

Historial de desembolsos por deudor.

Tablas de amortización y estados de cuenta.

Clasificación de riesgo por período.

Política de reestructuración vigente.

Resultado esperado: Relación de créditos potencialmente renovados para ocultar mora, con secuencia temporal, saldo expuesto, número de reestructuraciones e impacto estimado sobre provisiones e índice de morosidad.

P-04 — Desembolsos fuera de política

Propósito: Identificar créditos aprobados o desembolsados sin cumplir las condiciones definidas en la política de crédito.

Criterios de detección:

Relación cuota/ingreso superior al límite autorizado.

Garantía ausente, insuficiente o no correspondiente al producto o monto.

Aprobación realizada por un nivel jerárquico sin facultad suficiente.

Excepciones sin autorización o justificación documentada.

Datos requeridos:

Política de crédito vigente.

Límites de cuota/ingreso.

Matriz de garantías por producto y monto.

Matriz de niveles de aprobación.

Maestro de créditos con monto, ingreso, cuota, garantía y usuario aprobador.

Expedientes y autorizaciones de excepción.

Resultado esperado: Créditos fuera de política, regla incumplida, aprobador, monto expuesto y evidencia disponible de excepción o autorización.

P-05 — Concentración de garantes y garantías

Propósito: Detectar concentración excesiva de riesgo en un mismo garante o reutilización de una garantía en varios créditos.

Criterios de detección:

Un garante respalda más préstamos o exposición que el límite permitido.

Una garantía real aparece vinculada simultáneamente a varios préstamos vigentes.

El valor disponible de la garantía es inferior a la exposición total respaldada.

Datos requeridos:

Tabla de garantes y garantías vinculada a los préstamos.

Identificador único del garante y de la garantía.

Préstamos asociados, saldos y montos garantizados.

Avalúos vigentes.

Política de límites por persona y por bien.

Resultado esperado: Garantes o garantías concentrados, préstamos relacionados, exposición agregada, límite aplicable y exceso detectado.

P-06 — Cuentas dormidas reactivadas

Propósito: Detectar posible apropiación o uso indebido de cuentas inactivas.

Criterios de detección:

Reactivación de una cuenta previamente inactiva.

Cambio reciente de teléfono, correo o dirección.

Retiro o transacción relevante poco después de la reactivación o del cambio de contacto.

Actividad realizada por canal, dispositivo, ubicación o usuario inusual, cuando estos datos estén disponibles.

Datos requeridos:

Historial de estatus y actividad de cuentas.

Fecha de inactividad y reactivación.

Bitácora de cambios de datos de contacto con fecha y usuario.

Historial de transacciones con monto, fecha y canal.

Resultado esperado: Cuentas reactivadas con actividad posterior inusual, cronología de eventos, usuario que efectuó los cambios y monto involucrado.

P-07 — Tasas o condiciones fuera de rango

Propósito: Identificar depósitos, certificados o préstamos registrados con tasas, plazos o condiciones no autorizadas.

Criterios de detección:

Tasa pactada fuera del rango vigente para el producto y período.

Tasa preferencial sin aprobación o sustento documental.

Plazo o condición contractual fuera de los parámetros aprobados.

Diferencia entre la tasa aprobada y la aplicada en el sistema.

Datos requeridos:

Tabla de tasas y condiciones autorizadas por producto y período.

Actas o decisiones del comité de tasas o ALCO.

Maestro de captaciones y colocaciones.

Usuario que registró o modificó la operación.

Autorizaciones de excepción.

Resultado esperado: Operaciones fuera de rango, diferencia detectada, usuario responsable, costo o beneficio financiero estimado y respaldo de autorización, si existe.

P-10 — Desviación del perfil KYC

Propósito: Detectar transacciones incompatibles con el ingreso, actividad económica o comportamiento esperado declarado por el socio.

Criterios de detección:

Volumen o frecuencia transaccional superior a los umbrales definidos por Cumplimiento.

Movimientos incompatibles con el ingreso declarado.

Cambio abrupto frente al patrón histórico del socio.

Operaciones no coherentes con la actividad económica registrada.

Datos requeridos:

Perfil KYC vigente.

Ingreso y actividad económica declarados.

Transaccionalidad esperada.

Historial transaccional agregado por período.

Umbrales y reglas definidos por Cumplimiento.

Resultado esperado: Socios con desviaciones de perfil, variables que originaron la alerta, magnitud de la desviación y datos requeridos para revisión o actualización de debida diligencia.

P-15 — Actividad anómala en sistemas

Propósito: Detectar manipulación técnica de registros, abuso de privilegios y operaciones sin respaldo documental.

Criterios de detección:

Sentencias directas de modificación o eliminación en la base de datos.

Transacciones fuera del horario laboral autorizado.

Actividad de cuentas administradoras o superusuario.

Cambios sin ticket, aprobación o evidencia documental.

Operaciones incompatibles con el rol asignado al usuario.

Datos requeridos:

Logs de base de datos y aplicaciones.

Auditoría de sentencias de modificación y eliminación.

Registro de sesiones y marcas de tiempo.

Horarios laborales autorizados.

Tickets y autorizaciones de cambio.

Matriz de usuarios privilegiados y roles.

Resultado esperado: Eventos anómalos con usuario, fecha, sistema, acción ejecutada, objetos afectados, ticket relacionado y explicación de la regla activada.

6. Cruces de datos

C-16 — Empleados desvinculados contra Active Directory

Propósito: Detectar ex-empleados que conservan cuentas de red habilitadas.

Cruce: Listado de empleados desvinculados de RRHH contra cuentas activas de Active Directory.

Datos requeridos:

Empleados desvinculados con identificador y fecha de baja.

Cuentas de Active Directory con estatus y último acceso.

Resultado esperado: Cuentas activas asociadas a desvinculados, días transcurridos desde la baja y evidencia de accesos posteriores.

C-17 — Empleados desvinculados contra core bancario

Propósito: Detectar ex-empleados con acceso vigente al sistema transaccional principal.

Cruce: Desvinculados de RRHH contra usuarios activos del core bancario.

Datos requeridos:

Empleados desvinculados con fecha de baja.

Usuarios del core con estatus, rol, perfil y último acceso.

Resultado esperado: Usuarios activos del core pertenecientes a desvinculados, permisos disponibles y actividad posterior a la salida.

C-18 — Empleados desvinculados contra VPN o acceso remoto

Propósito: Detectar credenciales remotas habilitadas para ex-empleados.

Cruce: Desvinculados de RRHH contra usuarios activos de VPN y otras plataformas de acceso remoto.

Datos requeridos:

Empleados desvinculados.

Usuarios o credenciales de acceso remoto con estatus.

Logs de conexiones remotas.

Resultado esperado: Credenciales activas de desvinculados, último acceso, dirección de origen y actividad posterior a la baja.

C-19 — Active Directory contra RRHH: cuentas huérfanas

Propósito: Identificar cuentas de red sin un propietario laboral válido.

Cruce: Cuentas de Active Directory contra empleados activos de RRHH.

Datos requeridos:

Exportación completa de cuentas de Active Directory.

Maestro de empleados activos.

Regla de correspondencia entre usuario e identificador laboral.

Resultado esperado: Cuentas sin empleado correspondiente, tipo de cuenta, estatus, privilegios y última actividad.

C-20 — Core bancario contra Active Directory: usuarios fantasma

Propósito: Detectar usuarios del core que no forman parte del directorio corporativo oficial.

Cruce: Usuarios del core bancario contra cuentas de Active Directory.

Datos requeridos:

Usuarios del core con identificador, estatus y permisos.

Cuentas de Active Directory.

Regla de conciliación entre ambos sistemas.

Resultado esperado: Usuarios del core sin identidad correspondiente en Active Directory, nivel de acceso y última actividad.

C-21 — Usuarios privilegiados contra lista autorizada

Propósito: Detectar privilegios administrativos no aprobados, vencidos o superiores a los autorizados.

Cruce: Usuarios privilegiados de cada sistema contra la lista formal de autorizaciones vigentes.

Datos requeridos:

Usuarios privilegiados de Active Directory, core, bases de datos y demás sistemas críticos.

Lista autorizada con sistema, rol, aprobador y vigencia.

Resultado esperado: Usuarios privilegiados no autorizados, autorizaciones vencidas y diferencias entre el permiso otorgado y el aprobado.

C-22 — Nómina contra plantilla activa de RRHH

Propósito: Detectar pagos a personas que no figuran como empleados activos.

Cruce: Beneficiarios de pagos de nómina contra la plantilla activa de RRHH.

Datos requeridos:

Detalle de nómina por período.

Identificador del empleado, monto y cuenta de destino.

Maestro de empleados activos.

Resultado esperado: Pagos sin empleado activo correspondiente, monto pagado, períodos afectados y cuenta bancaria receptora.

C-23 — Empleados en nómina contra pagos a proveedores

Propósito: Detectar empleados que también reciben pagos como proveedores o comparten cuentas bancarias con ellos.

Cruce: Nómina contra registro de pagos a proveedores.

Datos requeridos:

Nómina con cédula y cuenta bancaria.

Pagos a proveedores con cédula o RNC y cuenta de destino.

Reglas de cruce por identidad y cuenta bancaria.

Resultado esperado: Coincidencias por identidad o cuenta bancaria, pagos recibidos en ambas fuentes y posible conflicto de interés o doble pago.

C-24 — Empleados y directivos contra proveedores

Propósito: Detectar proveedores vinculados con empleados o directivos.

Cruce: Identidades de empleados y directivos contra propietarios, representantes y cuentas del maestro de proveedores.

Datos requeridos:

Maestro de empleados y directivos con cédula.

Maestro de proveedores con RNC, representante, propietarios y cuentas bancarias.

Registros mercantiles, cuando estén disponibles.

Resultado esperado: Vínculos exactos o probables entre personal interno y proveedores, criterio de coincidencia, pagos relacionados y nivel de confianza.

C-25 — Desembolso de crédito contra cuenta del deudor

Propósito: Verificar que cada crédito se desembolse al beneficiario legítimo.

Cruce: Cuenta receptora del desembolso contra cuentas registradas a nombre del deudor.

Datos requeridos:

Maestro de créditos con deudor y cuenta de desembolso.

Maestro de cuentas por socio.

Log de la transacción de desembolso.

Resultado esperado: Desembolsos enviados a cuentas que no pertenecen al deudor, titular receptor, monto, usuario ejecutor y autorización de excepción, si existe.

C-26 — Aprobador del crédito contra beneficiario

Propósito: Detectar autopréstamos, posibles vínculos personales y conflictos de interés.

Cruce: Usuario aprobador contra deudor, partes relacionadas y señales de vínculo.

Datos requeridos:

Créditos con usuario aprobador y deudor.

Declaraciones de partes relacionadas.

Datos de parentesco, cuando sean legalmente utilizables.

Apellido, dirección, teléfono y correo como señales auxiliares.

Resultado esperado: Coincidencias o vínculos potenciales entre aprobador y beneficiario, evidencia utilizada y nivel de confianza. Las señales indirectas deben quedar clasificadas como indicios.

C-27 — Socios contra registro de fallecidos de la JCE

Propósito: Detectar productos activos o actividad posterior al fallecimiento de un socio.

Cruce: Cédulas del maestro de socios contra la fuente autorizada de fallecidos de la JCE.

Datos requeridos:

Maestro de socios con cédula.

Fuente o consulta de fallecidos de la JCE.

Productos y actividad reciente por socio.

Resultado esperado: Socios fallecidos con cuentas, préstamos o transacciones posteriores a la fecha de defunción.

C-28 — Socios contra padrón de identidad de la JCE

Propósito: Detectar identidades inexistentes, inválidas o registradas incorrectamente.

Cruce: Cédulas del maestro de socios contra el servicio o padrón autorizado de la JCE.

Datos requeridos:

Maestro de socios con cédula y datos de identidad.

Servicio o padrón de validación de la JCE.

Resultado esperado: Cédulas no localizadas, inválidas o con datos inconsistentes, diferenciando errores de captura de posibles identidades ficticias.

C-29 — Socios y beneficiarios finales contra listas restrictivas

Propósito: Detectar coincidencias potenciales con listas de sanciones de OFAC, ONU u otras fuentes autorizadas.

Cruce: Identidad de socios y beneficiarios finales contra listas restrictivas vigentes.

Datos requeridos:

Nombre completo.

Cédula o pasaporte.

Fecha de nacimiento.

Nacionalidad y otros atributos disponibles.

Listas restrictivas actualizadas.

Motor de coincidencia exacta, fonética y difusa.

Resultado esperado: Coincidencias potenciales con puntuación de similitud, atributos coincidentes y divergentes, fuente de la lista y necesidad de revisión humana. El agente no debe declarar una coincidencia definitiva ni bloquear operaciones por sí solo.

C-30 — Auxiliar de cartera contra mayor contable

Propósito: Detectar diferencias entre el detalle operativo de préstamos y la contabilidad.

Cruce: Saldo del auxiliar de cartera contra las cuentas correspondientes del mayor general.

Datos requeridos:

Auxiliar de préstamos por período.

Balance de comprobación o mayor de las cuentas de cartera.

Mapa de cuentas.

Fecha de corte común.

Resultado esperado: Diferencias por cuenta, producto o moneda, monto neto del descuadre y registros que explican la diferencia cuando estén disponibles.

C-31 — Auxiliar de captaciones contra mayor contable

Propósito: Detectar diferencias entre el detalle de ahorros o depósitos y los pasivos registrados en contabilidad.

Cruce: Saldo del auxiliar de captaciones contra las cuentas correspondientes del mayor general.

Datos requeridos:

Auxiliar de captaciones por período.

Mayor de las cuentas de captación.

Mapa de cuentas.

Fecha de corte común.

Resultado esperado: Diferencias por cuenta, producto o moneda, monto del descuadre y partidas pendientes de conciliación.

C-32 — Core bancario contra sistema contable

Propósito: Verificar la integridad de los saldos transferidos entre el sistema operativo y la contabilidad.

Cruce: Saldos del core contra saldos del sistema contable a la misma fecha.

Datos requeridos:

Extracto de saldos del core.

Extracto de saldos contables.

Mapa de correspondencia entre productos y cuentas contables.

Fecha de corte homogénea.

Resultado esperado: Diferencias no explicadas por cuenta, producto, moneda o interfaz, con cuantificación del descuadre y fecha de origen cuando pueda determinarse.

C-33 — Datos de contacto compartidos entre socios

Propósito: Detectar agrupaciones de socios potencialmente relacionados o identidades ficticias.

Cruce: Teléfono, correo y dirección normalizados entre todos los socios.

Datos requeridos:

Maestro de socios.

Teléfonos, correos y direcciones normalizados.

Reglas para excluir datos genéricos o legítimamente compartidos.

Resultado esperado: Grupos de socios que comparten datos de contacto, productos asociados, exposición agregada y señales adicionales de relación. La coincidencia debe tratarse como indicio.

C-34 — Garantía contra préstamos vigentes

Propósito: Detectar una misma garantía utilizada simultáneamente para respaldar varios créditos y exposición superior a su valor disponible.

Cruce: Identificador único de la garantía contra todos los préstamos vigentes asociados.

Datos requeridos:

Tabla de garantías con identificador único.

Relación entre garantías y préstamos vigentes.

Avalúos.

Monto garantizado y saldo de cada crédito.

Resultado esperado: Garantías asociadas a varios créditos, exposición total, valor disponible, exceso detectado y préstamos involucrados.

7. Resumen de ejecución

Al finalizar, el agente debe generar un resumen consolidado con:

Pruebas ejecutadas, no ejecutadas y ejecutadas parcialmente.

Fuentes recibidas y fuentes faltantes.

Total de excepciones por prueba.

Montos potencialmente expuestos.

Casos de mayor severidad.

Hallazgos duplicados o relacionados.

Limitaciones de calidad de datos.

Recomendaciones de validación humana y próximos pasos de auditoría.

8. Glosario mínimo

AD: Active Directory.

ALCO: Comité de Activos y Pasivos.

JCE: Junta Central Electoral de la República Dominicana.

KYC: Conozca a su Cliente.

OFAC: Office of Foreign Assets Control.

ONU: Organización de las Naciones Unidas.

RNC: Registro Nacional del Contribuyente.

RRHH: Recursos Humanos.

VPN: Red Privada Virtual.
