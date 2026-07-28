# C-30 · Auxiliar de cartera × mayor

## Definición funcional

Concilia el auxiliar de cartera de préstamos, que contiene el detalle
operativo, contra el mayor contable.

El objetivo es detectar descuadres entre el detalle operativo y la contabilidad
que puedan esconder faltantes o registros indebidos. La prueba detecta
diferencias y excepciones; por sí sola no prueba fraude, apropiación,
manipulación, error contable definitivo ni responsabilidad individual.

## Alcance

El módulo recibe tres lotes ya leídos por el caller, normaliza y valida su
contenido, aplica un mapa contable determinista, agrega los saldos en DuckDB y
devuelve un resultado Pydantic serializable.

No lee archivos, no persiste resultados, no se conecta al core ni al sistema
contable, no genera asientos y no modifica saldos.

## Fuentes y contratos

Los metadatos de linaje se declaran una vez por fuente en `SourceBatch`:
`source_as_of`, `extracted_at`, `source_system`, `source_timezone` y
`schema_version`.

### `loan_portfolio_subledger`

Auxiliar de préstamos por período. Sus campos canónicos incluyen:

- referencias técnicas: `record_id`, `source_record_reference`;
- identidad operativa: `loan_id`; `borrower_id` es opcional y no se devuelve;
- dimensiones: `accounting_account`, `product_code`, `portfolio_type`,
  `currency_code`, `branch_code`, `cost_center`, `component_type`;
- componentes: `principal_balance`, `accrued_interest_balance`,
  `other_balance`, `total_book_balance`;
- estado y fechas: `loan_status`, `origination_date`, `maturity_date`,
  `as_of_date`.

La configuración selecciona un campo o una suma controlada de componentes.
`total_book_balance` no puede combinarse con otro componente para evitar doble
conteo.

### `general_ledger_balances`

Balance de comprobación o mayor previamente agregado:

- `record_id`, `source_record_reference`;
- `accounting_account`, `account_name`;
- las dimensiones opcionales disponibles;
- `opening_balance`, `debit_amount`, `credit_amount`, `ending_balance`;
- `as_of_date`.

La versión actual solo permite seleccionar `ending_balance`. No calcula
universalmente `opening + debit - credit`, porque esa fórmula depende de la
naturaleza y signo de las cuentas.

### `account_mapping`

Mapa versionado entre auxiliar y mayor:

- `mapping_id`, `mapping_version`, `source_record_reference`;
- selectores opcionales: cuenta de origen, producto, tipo de cartera, moneda,
  sucursal, centro y componente;
- `target_gl_account`;
- `effective_from`, `effective_to`, `enabled`, `priority`.

No existe matching difuso ni aproximación de cuentas.

## Fecha de corte

El módulo distingue:

- `as_of_date`: fecha del saldo por registro;
- `source_as_of`: vigencia declarada del extracto;
- `extracted_at`: generación o recepción;
- `cutoff_at`: corte oficial inyectado por el caller;
- `source_timezone`: zona de interpretación.

Se reportan fechas ausentes o inválidas, registros fuera del corte, múltiples
fechas dentro de una fuente, extractos antiguos, fuentes posteriores al corte
y fechas de vigencia diferentes entre auxiliar y mayor. Los códigos que
bloquean se definen en `blocking_quality_rules`.

Un resultado `blocked` no contiene hallazgos ni grupos reconciliados.

## Importe conciliable

`AuxiliaryAmountDefinition` acepta únicamente:

- `principal_balance`;
- `accrued_interest_balance`;
- `other_balance`;
- `total_book_balance`.

La suma se expresa como una tupla de componentes conocidos; la configuración no
acepta SQL. `LedgerAmountDefinition` selecciona `ending_balance`.

La definición utilizada queda registrada en `parameters_used`.

## Normalización financiera

- Los cálculos se ejecutan con `DECIMAL(38,12)`.
- `decimal_precision` puede ser hasta 38 y `decimal_scale` hasta 12.
- Antes del cast se validan sintaxis, precisión y escala.
- Un valor con más decimales que la escala se rechaza; no se redondea.
- Los `float` de Python se rechazan como importes de entrada.
- Cada moneda declara separador decimal y de miles.
- Se aceptan signos iniciales y negativos entre paréntesis.
- Las cuentas se tratan como texto, conservan ceros, puntos, guiones y
  segmentos. Solo se recortan espacios exteriores y se normaliza el caso.
- Una cuenta recibida como número se rechaza porque pudo perder ceros.
- Los códigos dimensionales se recortan y normalizan a mayúsculas.

Los valores de origen permanecen en las tablas efímeras de la ejecución; la
evidencia devuelve únicamente información mínima.

## Convención de signos

`SignConvention` admite:

- `as_provided`;
- `invert_auxiliary`;
- `invert_ledger`.

La biblioteca no elige una convención. Las expectativas de signo por moneda
solo generan calidad; no corrigen el saldo.

## Mapeo contable

Una regla aplica cuando todos sus selectores no nulos coinciden exactamente con
el registro del auxiliar.

La resolución sigue este orden:

1. menor `priority` explícita;
2. mayor número de selectores;
3. peso de selectores según `mapping_precedence`.

Si el mejor nivel conduce a varias cuentas destino, el registro queda
`AMBIGUOUS_MAPPING` y no se agrega. Si reglas duplicadas conducen a la misma
cuenta, el resultado conserva todas las referencias y reporta
`DUPLICATE_MAPPING_RULE`.

Reglas inactivas, inválidas, fuera de vigencia o con dimensiones no autorizadas
no participan.

## Dimensiones y granularidad

La cuenta contable destino siempre forma parte de la clave. Las dimensiones
opcionales pertenecen a una lista cerrada:

- moneda;
- sucursal;
- centro de costo;
- producto;
- tipo de cartera;
- componente.

Si se configuran varias monedas sin conversión, `currency_code` debe ser una
dimensión. La versión actual no convierte monedas.

Cada grupo calcula saldos, diferencia, porcentaje cuando el mayor no es cero,
tolerancia, conteos, mapeos, corte y clasificación.

## Tolerancias

`absolute_tolerance` es obligatoria. `relative_tolerance` es opcional y se
expresa como razón: `0.01` equivale a 1 %. `ToleranceMode` determina si se usa:

- solo la absoluta;
- cualquiera de las dos;
- ambas.

Cuando el mayor es cero, no se divide; `difference_percentage` es nulo y decide
la tolerancia absoluta. El límite es inclusivo.

La ausencia de una tolerancia institucional aprobada debe resolverse antes de
Producción. Los valores de pruebas son exclusivamente sintéticos.

## Clasificaciones

- `RECONCILED`: dentro de tolerancia; métrica, no hallazgo.
- `DIFFERENCE_ABOVE_TOLERANCE`: diferencia numérica para revisión.
- `UNMAPPED_SUBLEDGER_RECORDS`: auxiliar sin regla válida.
- `GL_BALANCE_WITHOUT_SUBLEDGER`: mayor en alcance sin auxiliar.
- `SUBLEDGER_BALANCE_WITHOUT_GL`: auxiliar mapeado sin mayor.
- `AMBIGUOUS_MAPPING`: varias cuentas destino empatadas.
- `CUTOFF_MISMATCH`: fechas incompatibles.
- `INVALID_OR_INCOMPLETE_DATA`: datos que no pueden evaluarse.

## Evidencia y privacidad

Cada hallazgo contiene la clave contable agregada, saldos, diferencia,
tolerancia, conteos autorizados, referencias técnicas, sistemas y mapeos.

No se incluyen nombres ni filas completas. `borrower_id` se omite porque la
conciliación agregada no necesita identidad personal. Las referencias de
calidad se reemplazan por hashes SHA-256 truncados y deterministas.

## Calidad de datos

El reporte cubre, entre otros:

- fuente o columnas requeridas ausentes;
- fechas faltantes, antiguas, posteriores o incompatibles;
- importes nulos, `float`, sintaxis, precisión o escala inválidas;
- cuentas vacías o numéricas;
- monedas vacías, desconocidas o distintas entre fuentes;
- dimensiones incompletas o inconsistentes;
- estados fuera del alcance;
- duplicados de registros y mapeos;
- reglas inactivas, inválidas o fuera de vigencia;
- mapeos ambiguos y registros no mapeados;
- cuentas del mayor fuera del mapa;
- signos inesperados;
- diferencia entre total recibido y total aceptado.

Cada problema contiene código, categoría, fuente, nivel, conteo, importe cuando
aplica, referencias enmascaradas, indicador de bloqueo y revisión recomendada.

## Excepción frente a hallazgo confirmado

Una diferencia numérica confirma que dos saldos suministrados no coinciden bajo
la configuración aplicada. No confirma su causa. Un registro no mapeado
confirma ausencia de correspondencia en el mapa recibido, no ausencia de una
política contable real.

Toda excepción requiere revisión humana y evidencia externa antes de atribuir
una causa o responsabilidad.

## Posibles falsos positivos

- fecha o alcance del extracto mal declarados;
- mapa incompleto o versión incorrecta;
- signos incompatibles entre sistemas;
- componentes contables distintos a los configurados;
- registros de cierre todavía no reflejados en una fuente;
- dimensiones con codificación diferente.

## Posibles falsos negativos

- cuentas omitidas tanto del mapa como del mayor entregado;
- exclusión incorrecta de estados o productos;
- tolerancias demasiado amplias;
- agregación previa incorrecta del mayor;
- saldos ya compensados dentro de un grupo demasiado amplio;
- datos rechazados sin remediación.

## Limitaciones

- No calcula saldos finales desde movimientos.
- No convierte monedas.
- No admite expresiones arbitrarias ni ajustes explicados.
- No deduce causas de diferencias.
- No persiste fingerprints ni estados de revisión.
- No sustituye la aprobación del mapa ni de las políticas contables.

## Integración

```python
from audit_rules import run_c30

result = run_c30(
    sources=sources,
    configuration=configuration,
    execution_context=execution_context,
)
payload = result.model_dump(mode="json")
```

El caller debe inyectar identificador y tiempos de ejecución, construir los
`SourceBatch` y validar que la configuración corresponde a una aprobación
vigente. Véase `docs/c30-backend-integration.md`.

## Patrón reutilizable

C-30 deja un patrón técnico reusable para conciliaciones: contrato de fuente,
definición segura de importe, mapa determinista, agregación dimensional,
anti-joins y resultado neutral. Este patrón puede orientar C-31 o C-32, pero
ninguna de esas reglas está implementada.

## Decisiones que debe confirmar el auditor o la entidad

1. Fecha oficial de corte.
2. Zona horaria.
3. Antigüedad máxima de los extractos.
4. Campo o componentes que forman el saldo conciliable.
5. Convención de signos.
6. Precisión y escala decimal.
7. Tolerancia absoluta.
8. Tolerancia relativa y su modo de combinación.
9. Monedas incluidas.
10. Método de conversión si existen varias monedas.
11. Dimensiones de conciliación.
12. Cuentas contables incluidas.
13. Productos incluidos.
14. Estados de préstamos incluidos.
15. Tratamiento de créditos castigados.
16. Tratamiento de intereses, cargos y otros componentes.
17. Mapa contable aprobado, versión y prioridades.
18. Tratamiento de cuentas sin correspondencia.
19. Saldos negativos esperados.
20. Explicaciones formales permitidas.

Estas decisiones se amplían en `docs/c30-business-decisions.md`.
