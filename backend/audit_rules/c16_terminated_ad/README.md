# C-16 · Desvinculados × Active Directory

## Definición funcional

Cruza la lista de empleados desvinculados de Recursos Humanos contra las
cuentas activas en Active Directory para detectar exempleados que conservan
una cuenta de red habilitada.

El objetivo es identificar accesos residuales que representan un riesgo de
acceso no autorizado. La prueba no atribuye fraude ni intención.

## Fuentes

### `rrhh_desvinculados`

| Campo canónico | Requisito | Alias incluidos |
|---|---:|---|
| `record_reference` | recomendado | `_record_reference`, `source_record_id` |
| `employee_id` | condicional | `id_empleado`, `codigo_empleado`, `legajo` |
| `national_id` | condicional | `cedula`, `cédula`, `documento_identidad` |
| `username` | condicional | `usuario`, `user_name` |
| `full_name` | opcional | `nombre_completo`, `nombre` |
| `termination_date` | obligatorio | `fecha_baja`, `fecha_desvinculacion` |
| `department` | opcional | `departamento`, `area`, `área` |
| `position` | opcional | `puesto`, `cargo` |
| `employment_status` | opcional | `estado_laboral` |

### `ad_accounts_snapshot`

| Campo canónico | Requisito | Alias incluidos |
|---|---:|---|
| `record_reference` | recomendado | `_record_reference`, `source_record_id` |
| `username` | condicional | `samaccountname`, `user_principal_name`, `usuario` |
| `employee_id` | condicional | `employeeid`, `id_empleado`, `codigo_empleado` |
| `national_id` | condicional | `cedula`, `cédula`, `documento_identidad` |
| `display_name` | opcional | `displayname`, `nombre_mostrado` |
| `enabled` | uno de dos | `habilitada`, `is_enabled` |
| `account_status` | uno de dos | `estado_cuenta`, `status` |
| `created_at` | opcional | `whencreated`, `fecha_creacion` |
| `last_logon_at` | opcional | `lastlogon`, `lastlogontimestamp`, `ultimo_acceso` |
| `last_logon_source` | recomendado si hay fecha | `atributo_ultimo_acceso` |
| `distinguished_name` | opcional | `distinguishedname`, `dn` |

### `ad_authentication_events`

Fuente opcional. Es la única que permite afirmar actividad posterior.

| Campo canónico | Requisito | Alias incluidos |
|---|---:|---|
| `record_reference` | recomendado | `_record_reference`, `source_record_id` |
| `username` | condicional | `usuario`, `user_name` |
| `employee_id` | condicional | `id_empleado`, `codigo_empleado` |
| `national_id` | condicional | `cedula`, `cédula`, `documento_identidad` |
| `event_at` | obligatorio | `fecha_evento`, `timestamp`, `occurred_at` |
| `event_type` | opcional | `tipo_evento` |
| `authentication_success` | obligatorio | `autenticacion_exitosa`, `success` |
| `source_host` | opcional | `host_origen` |
| `source_ip` | opcional | `ip_origen` |

Los metadatos de vigencia (`source_as_of`, `extracted_at`, sistema, zona
horaria y versión) se declaran una vez en `SourceBatch`, no se repiten por fila.

## Semántica temporal

- `source_as_of`: momento representado por el extracto.
- `extracted_at`: momento de generación o recepción.
- `cutoff_at`: corte oficial de la ejecución.
- `termination_date`: momento o fecha efectiva de salida.
- `event_at`: momento de un evento de autenticación.

Si `termination_date` solo tiene fecha, una autenticación en el mismo día no se
clasifica como posterior porque se desconoce la hora efectiva. Solo un evento
en una fecha posterior confirma actividad. Si la baja incluye hora, la
comparación es exacta.

`lastLogon`, `lastLogonTimestamp` y atributos similares se conservan como
evidencia contextual. Debe informarse `last_logon_source`; la regla no los usa
para confirmar actividad.

## Normalización

- Unicode NFKC, espacios exteriores y case-fold.
- Cadenas vacías pasan a nulo.
- Cédulas eliminan separadores no alfanuméricos.
- `employee_id` elimina espacios, puntos, guiones y guiones bajos.
- `username` conserva dominio y puntuación; solo normaliza caso y espacios.
- Un identificador float se rechaza.
- Un identificador entero se acepta con advertencia porque pudo perder ceros.
- Fechas ISO con zona se convierten a UTC.
- Fechas sin zona utilizan `source_timezone`.
- Estados se comparan contra vocabularios configurados.

No se normalizan nombres para matching.

## Matching

La regla crea candidatos exactos en este orden configurable:

1. `employee_id`;
2. `national_id`;
3. `username`, solo con autorización explícita.

Si el mismo par coincide por varias claves, conserva la de mayor prioridad. Si
una cuenta AD apunta a más de un empleado, la cuenta queda ambigua y no genera
hallazgo. Varias cuentas para un empleado se conservan como cuentas distintas y
se reporta la cardinalidad.

Los eventos se asocian por username a una cuenta ya identificada. Si el evento
no contiene username, se permite `employee_id` o `national_id` solamente cuando
el empleado tiene una única cuenta AD resuelta.

## Clasificaciones

### `ENABLED_AFTER_TERMINATION`

La cuenta está habilitada en un snapshot que representa un momento no anterior
a la baja y no posterior al corte. Fuerza: `exposure_only`.

### `ACTIVITY_AFTER_TERMINATION`

Existe un evento exitoso posterior a la baja y no posterior al corte. Fuerza:
`confirmed_post_termination_activity`.

Es un tipo de hallazgo diferente. Si una cuenta está hoy deshabilitada, pero los
eventos prueban actividad previa posterior a la baja, se conserva este hallazgo.

### `DISABLED_AS_EXPECTED`

Cuenta deshabilitada sin eventos exitosos posteriores disponibles. No es un
hallazgo; alimenta métricas de control.

### `INSUFFICIENT_LINKAGE_DATA`

No existe clave fiable o la relación es ambigua. Es calidad/revisión manual.

### `STALE_OR_INCONSISTENT_SOURCE`

El snapshot no puede sostener una conclusión para la baja/corte. Puede bloquear
o advertir según `blocking_quality_codes`.

## Evidencia

Cada hallazgo contiene:

- referencias de las filas fuente;
- clave usada;
- estado de cuenta;
- fechas relevantes;
- cuenta/entidad enmascarada cuando corresponde;
- conteo y referencias de eventos;
- sistemas fuente;
- componentes canónicos de deduplicación.

No se devuelve la fila completa ni `full_name` por defecto.

Para que los componentes de deduplicación sean estables entre extractos, el
backend debe suministrar un `record_reference` estable por fila. Si no existe,
la biblioteca usa la posición del registro dentro del lote.

## Posibles falsos positivos

- snapshot etiquetado con una fecha que no representa su contenido real;
- estados de cuenta mal mapeados;
- identificadores reutilizados o compartidos;
- cuenta técnica atribuida erróneamente a una persona;
- baja administrativa registrada antes de su fecha efectiva.

## Posibles falsos negativos

- extracto AD incompleto;
- falta de identificadores comunes;
- eventos no suministrados o retenidos por un período insuficiente;
- eventos exitosos sin identidad correlacionable;
- cuenta eliminada antes del snapshot sin conservar historial;
- semántica inexacta de atributos de último acceso.

## Revisión humana

Todos los hallazgos requieren revisión. También requieren revisión:

- una cuenta vinculada a más de un empleado;
- duplicados de claves;
- valores de estado desconocidos;
- identificadores numéricos;
- fechas inválidas;
- fuentes antiguas o posteriores al corte.

## Configuración

`C16Configuration` recibe:

- corte y timezone;
- antigüedad máxima;
- vocabularios de estados;
- claves habilitadas y prioridad;
- autorización de username;
- período de gracia y su estado de aprobación;
- códigos de calidad que bloquean;
- campos permitidos y enmascarados;
- severidades sugeridas.

Las severidades por defecto son `unclassified`; no representan criterios
regulatorios.

## Contrato de salida

`AuditTestResult` contiene resúmenes de fuentes, conteos, hallazgos, calidad,
advertencias, métricas, parámetros e implementación. Es un modelo Pydantic
serializable con:

```python
result.model_dump(mode="json")
result.model_dump_json(indent=2)
```

La biblioteca no persiste fingerprints. Devuelve
`deduplication_key_components` para que el backend defina su estrategia estable
y su manejo de secretos.

## Integración

El backend debe:

1. leer archivos o consultas;
2. construir `SourceBatch`;
3. construir configuración y contexto;
4. llamar `run_c16`;
5. persistir o exponer el resultado según sus propias decisiones.

No debe replicar la regla SQL ni reinterpretar `last_logon_at` como evento.

## Decisiones que debe confirmar el auditor o la entidad

Véase `docs/business-decisions.md`. Como mínimo:

- fecha de corte;
- zona horaria;
- antigüedad del extracto;
- vocabularios de estado;
- identificadores confiables;
- uso de username;
- período de gracia;
- semántica de última actividad;
- disponibilidad de eventos;
- severidades;
- campos permitidos en evidencia.
