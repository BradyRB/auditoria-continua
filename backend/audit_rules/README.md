# Núcleo de reglas de auditoría

Este paquete contiene lógica de dominio backend-neutral para:

- `run_c16(...)`: desvinculados contra Active Directory;
- `run_c30(...)`: auxiliar de cartera contra mayor;
- `run_c31(...)`: auxiliar de captaciones contra mayor;
- `run_c32(...)`: core contra sistema contable.

No es una segunda aplicación. No define API, persistencia, contenedores ni
interfaz. El backend oficial lo consume mediante
`app.audit_engine.library_adapter`, que:

1. lee las columnas confirmadas de los Parquet normalizados;
2. construye `SourceBatch` con metadatos de linaje;
3. valida la configuración Pydantic de la regla;
4. ejecuta la lógica determinística en DuckDB;
5. traduce hallazgos a `FindingDraft`;
6. conserva el resultado completo, incidencias de calidad y métricas en
   `AuditExecution.parameters["rule_result"]`.

## Contrato del backend

Una ejecución validada recibe dos parámetros JSON:

```json
{
  "rule_configuration": {
    "cutoff_at": "2026-06-30T23:59:59-04:00",
    "timezone": "America/Santo_Domingo"
  },
  "source_metadata": {
    "nombre_canonico_de_fuente": {
      "source_as_of": "2026-06-30T18:00:00-04:00",
      "extracted_at": "2026-07-01T08:00:00-04:00",
      "source_system": "sistema_origen",
      "source_timezone": "America/Santo_Domingo",
      "schema_version": "1.0"
    }
  }
}
```

Cada modelo de configuración es cerrado (`extra="forbid"`). Los campos
completos y sus valores permitidos están declarados en:

- `c16_terminated_ad/contracts.py`;
- `c30_portfolio_gl/contracts.py`;
- `c31_deposits_gl/contracts.py`;
- `c32_core_accounting/contracts.py`.

Si faltan metadatos o la calidad es insuficiente, la regla devuelve un resultado
`blocked`; no fabrica una conclusión financiera. C-16 y C-30 conservan
temporalmente su modo legado cuando `rule_configuration` no está presente para
no romper ejecuciones ya configuradas. C-31 y C-32 exigen siempre el contrato
validado.

Todos los fixtures versionados bajo `tests/rule_core/fixtures` son sintéticos.
