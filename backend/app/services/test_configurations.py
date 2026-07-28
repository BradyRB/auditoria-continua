from __future__ import annotations

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.constants import IMPLEMENTED_TEST_CODES
from app.models.entities import TestConfiguration
from app.repositories.projects import AuditProjectRepository
from app.repositories.test_configurations import TestConfigurationRepository
from app.repositories.tests_catalog import AuditTestDefinitionRepository
from app.schemas.test_configuration import (
    ReadinessCheck,
    TestConfigurationRead,
    TestConfigurationWrite,
    TestReadinessRead,
)
from app.services.audit_logs import AuditLogService
from app.services.mappings import MappingService
from app.services.quality import DataQualityService


class TestConfigurationService:
    """Gestiona la prueba tal como la define el usuario dentro de un proyecto."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.projects = AuditProjectRepository(session)
        self.definitions = AuditTestDefinitionRepository(session)
        self.repository = TestConfigurationRepository(session)
        self.mappings = MappingService(session)
        self.quality = DataQualityService(session)
        self.audit_logs = AuditLogService(session)

    async def list_configurations(self, project_id: str) -> list[TestConfigurationRead]:
        await self._require_project(project_id)
        configurations = await self.repository.list_by_project(project_id)
        return [TestConfigurationRead.model_validate(item) for item in configurations]

    async def get_configuration(
        self, project_id: str, test_code: str
    ) -> TestConfigurationRead | None:
        await self._require_project(project_id)
        configuration = await self.repository.get(project_id, test_code)
        if configuration is None:
            return None
        return TestConfigurationRead.model_validate(configuration)

    async def upsert_configuration(
        self, project_id: str, payload: TestConfigurationWrite
    ) -> TestConfigurationRead:
        await self._require_project(project_id)
        definition = await self.definitions.get_by_code(payload.test_code)
        if definition is None or not definition.enabled:
            raise ValueError("Test is not available in the catalog.")

        configuration = await self.repository.get(project_id, payload.test_code)
        if configuration is None:
            configuration = TestConfiguration(project_id=project_id, test_code=payload.test_code)
            # El objetivo del catálogo actúa como punto de partida editable.
            configuration.objective = payload.objective or definition.objective
            await self.repository.add(configuration)
        elif payload.objective is not None:
            configuration.objective = payload.objective

        configuration.scope = payload.scope
        configuration.exception_criteria = payload.exception_criteria
        configuration.parameters = payload.parameters
        configuration.periodicity = payload.periodicity
        configuration.next_run_on = payload.next_run_on

        readiness = await self._evaluate_readiness(project_id, payload.test_code, configuration)
        # Sólo se puede confirmar como lista una prueba que realmente pasa las verificaciones.
        configuration.confirmed_ready = payload.confirmed_ready and readiness.is_ready
        configuration.status = self._derive_status(configuration, readiness)

        await self.audit_logs.record(
            "test_configuration.saved",
            "test_configuration",
            configuration.id,
            {
                "project_id": project_id,
                "test_code": payload.test_code,
                "periodicity": configuration.periodicity,
                "confirmed_ready": configuration.confirmed_ready,
                "is_ready": readiness.is_ready,
            },
        )
        await self.session.commit()
        await self.session.refresh(configuration)
        return TestConfigurationRead.model_validate(configuration)

    async def get_readiness(self, project_id: str, test_code: str) -> TestReadinessRead:
        await self._require_project(project_id)
        configuration = await self.repository.get(project_id, test_code)
        return await self._evaluate_readiness(project_id, test_code, configuration)

    async def mark_executed(self, project_id: str, test_code: str) -> None:
        configuration = await self.repository.get(project_id, test_code)
        if configuration is not None:
            configuration.status = "executed"

    async def _evaluate_readiness(
        self, project_id: str, test_code: str, configuration: TestConfiguration | None
    ) -> TestReadinessRead:
        definition = await self.definitions.get_by_code(test_code)
        if definition is None:
            raise ValueError("Test not found.")

        checks: list[ReadinessCheck] = []

        checks.append(
            ReadinessCheck(
                key="test_defined",
                label="Prueba definida",
                passed=configuration is not None,
                blocking=True,
                detail=(
                    "La prueba está registrada en el proyecto."
                    if configuration is not None
                    else "Aún no se ha guardado la definición de la prueba."
                ),
            )
        )

        has_criteria = bool(
            configuration
            and configuration.objective
            and configuration.scope
            and configuration.exception_criteria
        )
        checks.append(
            ReadinessCheck(
                key="scope_defined",
                label="Objetivo, alcance y criterio de excepción",
                passed=has_criteria,
                blocking=True,
                detail=(
                    "Los tres campos del encargo están completos."
                    if has_criteria
                    else "Falta completar objetivo, alcance o criterio de excepción."
                ),
            )
        )

        quality = await self.quality.evaluate_project(project_id)
        quality_ok = quality.verdict != "blocked"
        checks.append(
            ReadinessCheck(
                key="data_quality",
                label="Calidad de datos",
                passed=quality_ok,
                blocking=True,
                detail=(
                    f"{quality.files_total} archivo(s) evaluado(s); veredicto: {quality.verdict}."
                    if quality.files_total
                    else "No hay archivos cargados en el proyecto."
                ),
            )
        )

        mappings = await self.mappings.get_project_mappings(project_id, test_code)
        checks.append(
            ReadinessCheck(
                key="mappings_complete",
                label="Mapeo de columnas confirmado",
                passed=mappings.is_complete,
                blocking=True,
                detail=(
                    "Todos los campos canónicos requeridos están mapeados y confirmados."
                    if mappings.is_complete
                    else f"Campos sin mapear: {', '.join(mappings.missing_fields)}."
                ),
            )
        )

        has_periodicity = bool(configuration and configuration.periodicity)
        checks.append(
            ReadinessCheck(
                key="periodicity_defined",
                label="Periodicidad definida",
                passed=has_periodicity,
                blocking=True,
                detail=(
                    f"Periodicidad: {configuration.periodicity}."
                    if configuration and configuration.periodicity
                    else "Falta definir cada cuánto se repite la prueba."
                ),
            )
        )

        engine_available = test_code in IMPLEMENTED_TEST_CODES
        checks.append(
            ReadinessCheck(
                key="engine_available",
                label="Motor determinístico disponible",
                passed=engine_available,
                blocking=True,
                detail=(
                    "La prueba cuenta con ejecución determinística implementada."
                    if engine_available
                    else (
                        "Esta fase sólo implementa ejecución determinística para "
                        f"{', '.join(sorted(IMPLEMENTED_TEST_CODES))}."
                    )
                ),
            )
        )

        blocking_reasons = [item.detail for item in checks if item.blocking and not item.passed]
        return TestReadinessRead(
            project_id=project_id,
            test_code=test_code,
            is_ready=not blocking_reasons,
            checks=checks,
            missing_fields=mappings.missing_fields,
            blocking_reasons=blocking_reasons,
        )

    def _derive_status(self, configuration: TestConfiguration, readiness: TestReadinessRead) -> str:
        if configuration.confirmed_ready:
            return "ready"
        if readiness.is_ready:
            return "configured"
        return "draft"

    async def _require_project(self, project_id: str) -> None:
        project = await self.projects.get(project_id)
        if project is None:
            raise ValueError("Project not found.")
