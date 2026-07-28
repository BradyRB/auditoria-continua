# C-32 · Core × sistema contable

## Requisito del programa

Concilia saldos del sistema operativo/core contra el sistema contable a la
misma fecha, usando un mapa aprobado. Busca diferencias de integridad entre
sistemas; no supone que todo el core, módulo o saldo sea contable.

## Diseño técnico

`run_c32(sources, configuration, execution_context)` recibe `core_balances`,
`accounting_system_balances` y `core_accounting_mapping`. El alcance de módulos,
productos y tipos de saldo es explícito. Los contratos distinguen cuenta
operativa, módulo, producto, tipo de saldo y cuenta contable.

DuckDB procesa en memoria con `DECIMAL(38,12)`. El mapeo admite muchos-a-uno
determinista. Un registro fuente resuelve una sola ruta; uno-a-muchos,
signos empatados, reglas duplicadas o superpuestas se reportan sin distribución
arbitraria. Cada saldo contable se agrega una sola vez después de resolver el
mapa. Los multiplicadores se limitan a `-1` y `1` aprobados por configuración.

Las tolerancias pueden especializarse por cuenta, moneda, producto, módulo,
tipo de saldo, sucursal, centro de costo o unidad de negocio.

## Clasificaciones

- `RECONCILED`
- `DIFFERENCE_ABOVE_TOLERANCE`
- `UNMAPPED_CORE_BALANCE`
- `ACCOUNTING_BALANCE_WITHOUT_CORE`
- `CORE_BALANCE_WITHOUT_ACCOUNTING`
- `AMBIGUOUS_CORE_MAPPING`
- `DUPLICATE_OR_OVERLAPPING_MAPPING`
- `CUTOFF_MISMATCH`
- `INVALID_OR_INCOMPLETE_DATA`

Las excepciones por ambigüedad o datos insuficientes no se presentan como
diferencias financieras concluyentes. La regla no distribuye saldos, inventa
porcentajes, convierte monedas ni explica automáticamente diferencias.
