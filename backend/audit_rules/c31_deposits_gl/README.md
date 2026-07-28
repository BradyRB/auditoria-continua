# C-31 · Auxiliar de captaciones × mayor

## Requisito del programa

Concilia el auxiliar de captaciones, incluidos ahorros y depósitos, contra el
mayor contable a una fecha de corte homogénea. Su objetivo es detectar
descuadres en los pasivos con el público que requieran investigación.

## Diseño técnico

`run_c31(sources, configuration, execution_context)` recibe tres `SourceBatch`:
`deposit_subledger`, `general_ledger_deposit_balances` y
`deposit_account_mapping`. Pydantic valida el borde; DuckDB normaliza y procesa
el volumen en memoria con `DECIMAL(38,12)` y `rule.sql` versionado.

El monto conciliable solo puede componerse con campos cerrados y seleccionados
en `DepositAmountDefinition`. El signo del pasivo nunca se infiere. El mapeo
usa selectores cerrados, vigencia, prioridad, especificidad y precedencia. Un
empate hacia cuentas distintas se clasifica como ambiguo y no se compara.

Las tolerancias son inclusivas y pueden ser globales o específicas por cuenta,
moneda, producto, sucursal o centro de costo. El resultado registra regla,
base relativa y tolerancia aplicada. Si la base es cero, no divide y usa la
tolerancia absoluta.

## Clasificaciones

- `RECONCILED`
- `DIFFERENCE_ABOVE_TOLERANCE`
- `UNMAPPED_DEPOSIT_RECORDS`
- `GL_BALANCE_WITHOUT_DEPOSIT_SUBLEDGER`
- `DEPOSIT_SUBLEDGER_WITHOUT_GL_BALANCE`
- `AMBIGUOUS_DEPOSIT_MAPPING`
- `CUTOFF_MISMATCH`
- `INVALID_OR_INCOMPLETE_DATA`

Una incompatibilidad temporal configurada como bloqueante suprime conclusiones
financieras. Los problemas de calidad conservan código, fuente, conteo, importe
cuando aplica, referencias enmascaradas y revisión recomendada.

## Privacidad y determinismo

La conciliación es agregada. `customer_id` no se carga en DuckDB ni se expone
en hallazgos. No hay I/O implícito, red, persistencia, reloj ni aleatoriedad.
La misma entrada y contexto producen el mismo JSON.
