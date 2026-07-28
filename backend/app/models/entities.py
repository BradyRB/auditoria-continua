from __future__ import annotations

from datetime import date, datetime
from uuid import uuid4

from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    JSON,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base


def _uuid() -> str:
    return str(uuid4())


class TimestampMixin:
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=False), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=False), onupdate=func.now(), nullable=True
    )


class AuditProject(Base, TimestampMixin):
    __tablename__ = "audit_projects"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    organization: Mapped[str | None] = mapped_column(String(255), nullable=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    period_start: Mapped[date | None] = mapped_column(Date, nullable=True)
    period_end: Mapped[date | None] = mapped_column(Date, nullable=True)
    status: Mapped[str] = mapped_column(String(50), default="draft", nullable=False)

    data_sources: Mapped[list["DataSource"]] = relationship(back_populates="project")
    uploaded_files: Mapped[list["UploadedFile"]] = relationship(back_populates="project")
    mappings: Mapped[list["FieldMapping"]] = relationship(back_populates="project")
    executions: Mapped[list["AuditExecution"]] = relationship(back_populates="project")
    findings: Mapped[list["Finding"]] = relationship(back_populates="project")
    test_configurations: Mapped[list["TestConfiguration"]] = relationship(back_populates="project")
    reports: Mapped[list["AuditReport"]] = relationship(back_populates="project")


class DataSource(Base):
    __tablename__ = "data_sources"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    project_id: Mapped[str] = mapped_column(ForeignKey("audit_projects.id"), nullable=False)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    source_type: Mapped[str] = mapped_column(String(100), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=False), server_default=func.now(), nullable=False
    )

    project: Mapped["AuditProject"] = relationship(back_populates="data_sources")
    uploaded_files: Mapped[list["UploadedFile"]] = relationship(back_populates="data_source")


class UploadedFile(Base):
    __tablename__ = "uploaded_files"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    project_id: Mapped[str] = mapped_column(ForeignKey("audit_projects.id"), nullable=False)
    data_source_id: Mapped[str | None] = mapped_column(ForeignKey("data_sources.id"), nullable=True)
    original_name: Mapped[str] = mapped_column(String(255), nullable=False)
    stored_name: Mapped[str] = mapped_column(String(255), nullable=False)
    original_path: Mapped[str] = mapped_column(Text, nullable=False)
    normalized_path: Mapped[str | None] = mapped_column(Text, nullable=True)
    extension: Mapped[str] = mapped_column(String(20), nullable=False)
    mime_type: Mapped[str | None] = mapped_column(String(255), nullable=True)
    size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    row_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    column_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    processing_status: Mapped[str] = mapped_column(String(50), default="pending", nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=False), server_default=func.now(), nullable=False
    )

    project: Mapped["AuditProject"] = relationship(back_populates="uploaded_files")
    data_source: Mapped["DataSource | None"] = relationship(back_populates="uploaded_files")
    column_profiles: Mapped[list["ColumnProfile"]] = relationship(back_populates="uploaded_file")
    mappings: Mapped[list["FieldMapping"]] = relationship(back_populates="uploaded_file")


class ColumnProfile(Base):
    __tablename__ = "column_profiles"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    uploaded_file_id: Mapped[str] = mapped_column(ForeignKey("uploaded_files.id"), nullable=False)
    column_name: Mapped[str] = mapped_column(String(255), nullable=False)
    detected_type: Mapped[str] = mapped_column(String(100), nullable=False)
    null_count: Mapped[int] = mapped_column(Integer, nullable=False)
    null_percentage: Mapped[float] = mapped_column(nullable=False)
    distinct_count: Mapped[int] = mapped_column(Integer, nullable=False)
    duplicate_count: Mapped[int] = mapped_column(Integer, nullable=False)
    minimum_value: Mapped[str | None] = mapped_column(Text, nullable=True)
    maximum_value: Mapped[str | None] = mapped_column(Text, nullable=True)
    sample_values: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)

    uploaded_file: Mapped["UploadedFile"] = relationship(back_populates="column_profiles")


class FieldMapping(Base):
    __tablename__ = "field_mappings"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    project_id: Mapped[str] = mapped_column(ForeignKey("audit_projects.id"), nullable=False)
    uploaded_file_id: Mapped[str] = mapped_column(ForeignKey("uploaded_files.id"), nullable=False)
    test_code: Mapped[str] = mapped_column(String(20), nullable=False)
    canonical_field: Mapped[str] = mapped_column(String(255), nullable=False)
    source_column: Mapped[str] = mapped_column(String(255), nullable=False)
    transformation: Mapped[str | None] = mapped_column(Text, nullable=True)
    confirmed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=False), server_default=func.now(), nullable=False
    )

    project: Mapped["AuditProject"] = relationship(back_populates="mappings")
    uploaded_file: Mapped["UploadedFile"] = relationship(back_populates="mappings")


class TestConfiguration(Base, TimestampMixin):
    """Prueba definida por el usuario dentro de un proyecto.

    Separa el catálogo inmutable (`AuditTestDefinition`) del encargo concreto:
    objetivo, alcance, criterio de excepción, parámetros y periodicidad.
    """

    __tablename__ = "test_configurations"
    __table_args__ = (UniqueConstraint("project_id", "test_code", name="uq_test_config_project_test"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    project_id: Mapped[str] = mapped_column(ForeignKey("audit_projects.id"), nullable=False)
    test_code: Mapped[str] = mapped_column(String(20), nullable=False)
    objective: Mapped[str | None] = mapped_column(Text, nullable=True)
    scope: Mapped[str | None] = mapped_column(Text, nullable=True)
    exception_criteria: Mapped[str | None] = mapped_column(Text, nullable=True)
    parameters: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    periodicity: Mapped[str] = mapped_column(String(50), default="on_demand", nullable=False)
    next_run_on: Mapped[date | None] = mapped_column(Date, nullable=True)
    status: Mapped[str] = mapped_column(String(50), default="draft", nullable=False)
    confirmed_ready: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    project: Mapped["AuditProject"] = relationship(back_populates="test_configurations")


class AuditTestDefinition(Base):
    __tablename__ = "audit_test_definitions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    code: Mapped[str] = mapped_column(String(20), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    category: Mapped[str] = mapped_column(String(100), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    objective: Mapped[str] = mapped_column(Text, nullable=False)
    required_sources: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    required_fields: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    default_severity: Mapped[str] = mapped_column(String(50), nullable=False)
    enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class AuditExecution(Base):
    __tablename__ = "audit_executions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    project_id: Mapped[str] = mapped_column(ForeignKey("audit_projects.id"), nullable=False)
    test_code: Mapped[str] = mapped_column(String(20), nullable=False)
    status: Mapped[str] = mapped_column(String(50), nullable=False, default="pending")
    parameters: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=False), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=False), nullable=True)
    records_analyzed: Mapped[int | None] = mapped_column(Integer, nullable=True)
    exceptions_found: Mapped[int | None] = mapped_column(Integer, nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)

    project: Mapped["AuditProject"] = relationship(back_populates="executions")
    findings: Mapped[list["Finding"]] = relationship(back_populates="execution")


class Finding(Base):
    __tablename__ = "findings"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    execution_id: Mapped[str] = mapped_column(ForeignKey("audit_executions.id"), nullable=False)
    project_id: Mapped[str] = mapped_column(ForeignKey("audit_projects.id"), nullable=False)
    test_code: Mapped[str] = mapped_column(String(20), nullable=False)
    record_key: Mapped[str] = mapped_column(String(255), nullable=False)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    observed_value: Mapped[str | None] = mapped_column(Text, nullable=True)
    expected_value: Mapped[str | None] = mapped_column(Text, nullable=True)
    severity: Mapped[str] = mapped_column(String(50), nullable=False)
    confidence: Mapped[str] = mapped_column(String(50), nullable=False)
    source_file_ids: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    evidence: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    review_status: Mapped[str] = mapped_column(String(50), default="pending_review", nullable=False)
    classification: Mapped[str | None] = mapped_column(String(50), nullable=True)
    reviewer_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=False), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=False), server_default=func.now(), nullable=False
    )

    execution: Mapped["AuditExecution"] = relationship(back_populates="findings")
    project: Mapped["AuditProject"] = relationship(back_populates="findings")
    evidences: Mapped[list["FindingEvidence"]] = relationship(
        back_populates="finding", cascade="all, delete-orphan"
    )


class FindingEvidence(Base):
    """Archivo de respaldo adjuntado por el auditor a una excepción."""

    __tablename__ = "finding_evidences"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    finding_id: Mapped[str] = mapped_column(ForeignKey("findings.id"), nullable=False)
    original_name: Mapped[str] = mapped_column(String(255), nullable=False)
    stored_name: Mapped[str] = mapped_column(String(255), nullable=False)
    stored_path: Mapped[str] = mapped_column(Text, nullable=False)
    mime_type: Mapped[str | None] = mapped_column(String(255), nullable=True)
    size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    note: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=False), server_default=func.now(), nullable=False
    )

    finding: Mapped["Finding"] = relationship(back_populates="evidences")


class AuditReport(Base):
    """Informe consolidado generado a partir de una ejecución revisada."""

    __tablename__ = "audit_reports"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    project_id: Mapped[str] = mapped_column(ForeignKey("audit_projects.id"), nullable=False)
    execution_id: Mapped[str] = mapped_column(ForeignKey("audit_executions.id"), nullable=False)
    test_code: Mapped[str] = mapped_column(String(20), nullable=False)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    summary: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    stored_path: Mapped[str] = mapped_column(Text, nullable=False)
    generated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=False), server_default=func.now(), nullable=False
    )

    project: Mapped["AuditProject"] = relationship(back_populates="reports")


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    action: Mapped[str] = mapped_column(String(100), nullable=False)
    entity_type: Mapped[str] = mapped_column(String(100), nullable=False)
    entity_id: Mapped[str] = mapped_column(String(36), nullable=False)
    details: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=False), server_default=func.now(), nullable=False
    )
