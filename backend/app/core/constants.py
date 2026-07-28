CANONICAL_FIELD_SYNONYMS: dict[str, tuple[str, ...]] = {
    "employee_identifier": (
        "employee_identifier",
        "employee_id",
        "employee_number",
        "employee_code",
        "cedula",
        "documento",
        "identificador_empleado",
        "id_empleado",
    ),
    "termination_date": (
        "termination_date",
        "termination_dt",
        "fecha_baja",
        "fecha_salida",
        "fecha_desvinculacion",
        "end_date",
    ),
    "ad_username": ("ad_username", "username", "samaccountname", "user_name", "usuario_ad"),
    "ad_employee_identifier": (
        "ad_employee_identifier",
        "employeeid",
        "employee_identifier_ad",
        "id_empleado_ad",
    ),
    "ad_enabled": ("ad_enabled", "enabled", "active", "estatus_activo", "habilitado"),
    "ad_last_login": ("ad_last_login", "last_login", "lastlogon", "ultimo_acceso"),
    "account_code": ("account_code", "cuenta", "codigo_cuenta", "ledger_account"),
    "period": ("period", "periodo", "fecha_corte", "cutoff_date"),
    "auxiliary_balance": (
        "auxiliary_balance",
        "saldo_auxiliar",
        "balance_auxiliar",
        "loan_balance",
    ),
    "ledger_balance": ("ledger_balance", "saldo_mayor", "balance_mayor", "general_ledger_balance"),
    "record_id": ("record_id", "id_registro", "row_id"),
    "accounting_account": (
        "accounting_account",
        "account_code",
        "cuenta_contable",
        "codigo_cuenta",
    ),
    "product_code": ("product_code", "codigo_producto", "producto"),
    "portfolio_type": ("portfolio_type", "tipo_cartera"),
    "deposit_type": ("deposit_type", "tipo_captacion", "tipo_deposito"),
    "balance_type": ("balance_type", "tipo_saldo"),
    "module_code": ("module_code", "codigo_modulo", "modulo"),
    "core_account_code": ("core_account_code", "cuenta_core"),
    "currency_code": ("currency_code", "currency", "moneda"),
    "branch_code": ("branch_code", "branch", "sucursal"),
    "cost_center": ("cost_center", "centro_costo"),
    "business_unit": ("business_unit", "unidad_negocio"),
    "component_type": ("component_type", "tipo_componente"),
    "principal_balance": ("principal_balance", "saldo_capital", "saldo_principal"),
    "total_book_balance": ("total_book_balance", "saldo_libros", "saldo_total"),
    "balance_amount": ("balance_amount", "saldo_core", "core_balance"),
    "ending_balance": ("ending_balance", "saldo_final", "ledger_balance"),
    "loan_status": ("loan_status", "estado_prestamo", "status"),
    "account_status": ("account_status", "estado_cuenta", "status"),
    "as_of_date": ("as_of_date", "fecha_corte", "cutoff_date"),
    "mapping_id": ("mapping_id", "id_mapeo"),
    "source_account": ("source_account", "cuenta_origen"),
    "target_gl_account": ("target_gl_account", "cuenta_mayor_destino"),
    "target_accounting_account": (
        "target_accounting_account",
        "cuenta_contable_destino",
    ),
    "enabled": ("enabled", "activo", "habilitado"),
    "mapping_version": ("mapping_version", "version_mapeo"),
    "sign_multiplier": ("sign_multiplier", "multiplicador_signo"),
}

IMPLEMENTED_TEST_CODES = {"C-16", "C-30", "C-31", "C-32"}

# Periodicidad con la que la organización repite una prueba configurada.
PERIODICITY_OPTIONS: tuple[str, ...] = (
    "on_demand",
    "daily",
    "weekly",
    "monthly",
    "quarterly",
    "semiannual",
    "annual",
)

# Clasificación humana de una excepción. El motor nunca la asigna por sí solo.
FINDING_CLASSIFICATIONS: tuple[str, ...] = (
    "confirmed_exception",
    "false_positive",
    "needs_more_information",
    "not_applicable",
)

FINDING_REVIEW_STATUSES: tuple[str, ...] = (
    "pending_review",
    "in_review",
    "classified",
    "closed",
)

# Estado terminal de un archivo que completó normalización y perfilado.
FILE_READY_STATUSES: frozenset[str] = frozenset({"profiled"})

# Umbrales de calidad de datos aplicados sobre el perfilado de columnas.
QUALITY_NULL_WARNING_RATIO = 5.0
QUALITY_NULL_BLOCKING_RATIO = 40.0
QUALITY_MAX_EVIDENCE_SIZE_MB = 50

SUPPORTED_EVIDENCE_EXTENSIONS: frozenset[str] = frozenset(
    {
        ".pdf",
        ".png",
        ".jpg",
        ".jpeg",
        ".csv",
        ".xlsx",
        ".xls",
        ".docx",
        ".txt",
        ".msg",
        ".eml",
        ".zip",
    }
)
