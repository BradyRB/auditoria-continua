"""Recorrido de extremo a extremo del asistente y de la pantalla de resultados."""

from pathlib import Path

import polars as pl
import pytest
from httpx import AsyncClient

pytestmark = pytest.mark.asyncio


async def _create_project(client: AsyncClient, name: str) -> str:
    response = await client.post(
        "/api/projects",
        json={
            "name": name,
            "organization": "Cooperativa Demo",
            "description": "Proyecto de prueba",
            "period_start": "2026-01-01",
            "period_end": "2026-06-30",
        },
    )
    assert response.status_code == 201, response.text
    return response.json()["id"]


async def _create_source(client: AsyncClient, project_id: str, name: str, source_type: str) -> str:
    response = await client.post(
        f"/api/projects/{project_id}/sources",
        json={"name": name, "source_type": source_type, "description": None},
    )
    assert response.status_code == 201, response.text
    return response.json()["id"]


async def _upload(client: AsyncClient, project_id: str, source_id: str, path: Path) -> dict:
    with path.open("rb") as handle:
        response = await client.post(
            f"/api/projects/{project_id}/files",
            data={"data_source_id": source_id},
            files={"file": (path.name, handle, "text/csv")},
        )
    assert response.status_code == 201, response.text
    return response.json()


def _write_c16_fixtures(tmp_path: Path) -> tuple[Path, Path]:
    terminated = tmp_path / "desvinculados.csv"
    active_directory = tmp_path / "active_directory.csv"

    pl.DataFrame(
        {
            "employee_identifier": ["1001", "1002"],
            "termination_date": ["2026-01-10", "2026-02-15"],
        }
    ).write_csv(terminated)

    pl.DataFrame(
        {
            "ad_username": ["jdoe", "mroe"],
            "ad_employee_identifier": ["1001", "1002"],
            "ad_enabled": ["true", "false"],
            "ad_last_login": ["2026-07-20 10:00:00", "2026-01-01 08:00:00"],
        }
    ).write_csv(active_directory)

    return terminated, active_directory


async def test_wizard_blocks_execution_until_every_step_is_complete(
    client: AsyncClient, tmp_path: Path
) -> None:
    project_id = await _create_project(client, "Bloqueo por alistamiento")

    # Paso 2: la prueba existe pero sin datos ni mapeos.
    response = await client.put(
        f"/api/projects/{project_id}/test-configurations",
        json={
            "test_code": "C-16",
            "objective": "Detectar ex-empleados con cuenta activa.",
            "scope": "Bajas del primer semestre 2026.",
            "exception_criteria": "Cuenta habilitada después de la fecha de baja.",
            "periodicity": "monthly",
            "confirmed_ready": True,
        },
    )
    assert response.status_code == 200, response.text
    configuration = response.json()
    # No puede declararse lista mientras faltan datos y mapeos.
    assert configuration["confirmed_ready"] is False
    assert configuration["status"] == "draft"

    readiness = (
        await client.get(f"/api/projects/{project_id}/test-configurations/C-16/readiness")
    ).json()
    assert readiness["is_ready"] is False
    failing = {item["key"] for item in readiness["checks"] if not item["passed"]}
    assert {"data_quality", "mappings_complete"} <= failing

    execution = await client.post(
        f"/api/projects/{project_id}/executions", json={"test_code": "C-16", "parameters": {}}
    )
    assert execution.status_code == 400
    assert "not ready" in execution.json()["detail"]


async def test_wizard_completes_and_results_screen_supports_review(
    client: AsyncClient, tmp_path: Path
) -> None:
    # Paso 1: proyecto.
    project_id = await _create_project(client, "Recorrido completo C-16")

    # Paso 3: fuentes y archivos.
    terminated_source = await _create_source(
        client, project_id, "RRHH desvinculados", "terminated_employees"
    )
    ad_source = await _create_source(client, project_id, "Active Directory", "active_directory")

    terminated_path, ad_path = _write_c16_fixtures(tmp_path)
    await _upload(client, project_id, terminated_source, terminated_path)
    await _upload(client, project_id, ad_source, ad_path)

    # Paso 3: validación de calidad.
    quality = (await client.get(f"/api/projects/{project_id}/data-quality")).json()
    assert quality["files_total"] == 2
    assert quality["verdict"] != "blocked", quality

    # Paso 3: mapeo de columnas, tomando las propuestas determinísticas.
    proposals = (
        await client.get(f"/api/projects/{project_id}/mappings", params={"test_code": "C-16"})
    ).json()["proposals"]
    assert all(item["source_column"] for item in proposals), proposals

    saved = await client.put(
        f"/api/projects/{project_id}/mappings",
        json={
            "test_code": "C-16",
            "mappings": [
                {
                    "uploaded_file_id": item["uploaded_file_id"],
                    "canonical_field": item["canonical_field"],
                    "source_column": item["source_column"],
                    "transformation": None,
                    "confirmed": True,
                }
                for item in proposals
            ],
        },
    )
    assert saved.status_code == 200, saved.text
    assert saved.json()["is_complete"] is True

    # Pasos 2 y 4: encargo, parámetros y periodicidad, ahora sí confirmables.
    configuration = (
        await client.put(
            f"/api/projects/{project_id}/test-configurations",
            json={
                "test_code": "C-16",
                "objective": "Detectar ex-empleados con cuenta de red habilitada.",
                "scope": "Bajas registradas entre enero y junio de 2026.",
                "exception_criteria": "Cuenta de AD habilitada con fecha de baja registrada.",
                "parameters": {"dias_tolerancia": 0},
                "periodicity": "monthly",
                "next_run_on": "2026-08-31",
                "confirmed_ready": True,
            },
        )
    ).json()
    assert configuration["confirmed_ready"] is True
    assert configuration["status"] == "ready"

    readiness = (
        await client.get(f"/api/projects/{project_id}/test-configurations/C-16/readiness")
    ).json()
    assert readiness["is_ready"] is True, readiness["blocking_reasons"]

    # Paso 5: ejecución.
    execution_response = await client.post(
        f"/api/projects/{project_id}/executions", json={"test_code": "C-16", "parameters": {}}
    )
    assert execution_response.status_code == 201, execution_response.text
    execution = execution_response.json()
    assert execution["status"] == "completed"
    # Sólo el empleado 1001 conserva la cuenta habilitada.
    assert execution["exceptions_found"] == 1
    # Los parámetros del paso 4 se heredan en la ejecución.
    assert execution["parameters"]["dias_tolerancia"] == 0

    finding_id = execution["findings"][0]["id"]
    assert execution["findings"][0]["classification"] is None

    # Resultados: clasificar el hallazgo.
    classified = await client.patch(
        f"/api/findings/{finding_id}",
        json={
            "classification": "confirmed_exception",
            "reviewer_note": "Confirmado con RRHH el 2026-07-28.",
        },
    )
    assert classified.status_code == 200, classified.text
    assert classified.json()["classification"] == "confirmed_exception"
    assert classified.json()["review_status"] == "classified"

    # Resultados: adjuntar evidencia.
    evidence_path = tmp_path / "soporte.txt"
    evidence_path.write_text("Correo de confirmacion de RRHH", encoding="utf-8")
    with evidence_path.open("rb") as handle:
        attached = await client.post(
            f"/api/findings/{finding_id}/evidences",
            data={"note": "Correo de RRHH"},
            files={"file": (evidence_path.name, handle, "text/plain")},
        )
    assert attached.status_code == 201, attached.text
    assert attached.json()["sha256"]

    findings = (
        await client.get(
            f"/api/projects/{project_id}/findings", params={"classification": "confirmed_exception"}
        )
    ).json()
    assert len(findings) == 1
    assert len(findings[0]["evidences"]) == 1

    # Resultados: generar informe.
    report = await client.post(
        f"/api/executions/{execution['id']}/report", json={"include_dismissed": False}
    )
    assert report.status_code == 201, report.text
    summary = report.json()["summary"]
    assert summary["findings_reported"] == 1
    assert summary["findings_pending_classification"] == 0
    assert summary["evidences_attached"] == 1
    assert summary["requires_human_review"] is False

    download = await client.get(f"/api/reports/{report.json()['id']}/download")
    assert download.status_code == 200
    document = download.text
    assert "## 2. Encargo" in document
    assert "Detectar ex-empleados con cuenta de red habilitada." in document
    assert "Excepción confirmada" in document


async def test_rejected_findings_are_excluded_from_the_report(
    client: AsyncClient, tmp_path: Path
) -> None:
    project_id = await _create_project(client, "Falsos positivos fuera del informe")
    terminated_source = await _create_source(
        client, project_id, "RRHH desvinculados", "terminated_employees"
    )
    ad_source = await _create_source(client, project_id, "Active Directory", "active_directory")

    terminated_path, ad_path = _write_c16_fixtures(tmp_path)
    await _upload(client, project_id, terminated_source, terminated_path)
    await _upload(client, project_id, ad_source, ad_path)

    proposals = (
        await client.get(f"/api/projects/{project_id}/mappings", params={"test_code": "C-16"})
    ).json()["proposals"]
    await client.put(
        f"/api/projects/{project_id}/mappings",
        json={
            "test_code": "C-16",
            "mappings": [
                {
                    "uploaded_file_id": item["uploaded_file_id"],
                    "canonical_field": item["canonical_field"],
                    "source_column": item["source_column"],
                    "transformation": None,
                    "confirmed": True,
                }
                for item in proposals
            ],
        },
    )
    await client.put(
        f"/api/projects/{project_id}/test-configurations",
        json={
            "test_code": "C-16",
            "objective": "Detectar cuentas activas de ex-empleados.",
            "scope": "Semestre 2026-01.",
            "exception_criteria": "Cuenta habilitada tras la baja.",
            "periodicity": "quarterly",
            "confirmed_ready": True,
        },
    )

    execution = (
        await client.post(
            f"/api/projects/{project_id}/executions", json={"test_code": "C-16", "parameters": {}}
        )
    ).json()
    finding_id = execution["findings"][0]["id"]

    await client.patch(
        f"/api/findings/{finding_id}",
        json={"classification": "false_positive", "reviewer_note": "Cuenta de servicio."},
    )

    report = (
        await client.post(
            f"/api/executions/{execution['id']}/report", json={"include_dismissed": False}
        )
    ).json()
    assert report["summary"]["findings_total"] == 1
    assert report["summary"]["findings_reported"] == 0

    with_dismissed = (
        await client.post(
            f"/api/executions/{execution['id']}/report", json={"include_dismissed": True}
        )
    ).json()
    assert with_dismissed["summary"]["findings_reported"] == 1
