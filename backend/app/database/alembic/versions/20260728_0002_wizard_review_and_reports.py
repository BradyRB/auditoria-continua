"""wizard configuration, finding review, evidences and reports

Revision ID: 20260728_0002
Revises: 20260727_0001
Create Date: 2026-07-28 11:00:00
"""

import sqlalchemy as sa
from alembic import op

revision = "20260728_0002"
down_revision = "20260727_0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "test_configurations",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column(
            "project_id", sa.String(length=36), sa.ForeignKey("audit_projects.id"), nullable=False
        ),
        sa.Column("test_code", sa.String(length=20), nullable=False),
        sa.Column("objective", sa.Text(), nullable=True),
        sa.Column("scope", sa.Text(), nullable=True),
        sa.Column("exception_criteria", sa.Text(), nullable=True),
        sa.Column("parameters", sa.JSON(), nullable=False),
        sa.Column("periodicity", sa.String(length=50), nullable=False, server_default="on_demand"),
        sa.Column("next_run_on", sa.Date(), nullable=True),
        sa.Column("status", sa.String(length=50), nullable=False, server_default="draft"),
        sa.Column("confirmed_ready", sa.Boolean(), nullable=False, server_default=sa.text("0")),
        sa.Column(
            "created_at", sa.DateTime(), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")
        ),
        sa.Column("updated_at", sa.DateTime(), nullable=True),
        sa.UniqueConstraint("project_id", "test_code", name="uq_test_config_project_test"),
    )
    op.create_index("ix_test_configurations_project", "test_configurations", ["project_id"])

    op.add_column("findings", sa.Column("classification", sa.String(length=50), nullable=True))
    op.add_column("findings", sa.Column("reviewer_note", sa.Text(), nullable=True))
    op.add_column("findings", sa.Column("reviewed_at", sa.DateTime(), nullable=True))

    op.create_table(
        "finding_evidences",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("finding_id", sa.String(length=36), sa.ForeignKey("findings.id"), nullable=False),
        sa.Column("original_name", sa.String(length=255), nullable=False),
        sa.Column("stored_name", sa.String(length=255), nullable=False),
        sa.Column("stored_path", sa.Text(), nullable=False),
        sa.Column("mime_type", sa.String(length=255), nullable=True),
        sa.Column("size_bytes", sa.Integer(), nullable=False),
        sa.Column("sha256", sa.String(length=64), nullable=False),
        sa.Column("note", sa.Text(), nullable=True),
        sa.Column(
            "created_at", sa.DateTime(), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")
        ),
    )
    op.create_index("ix_finding_evidences_finding", "finding_evidences", ["finding_id"])

    op.create_table(
        "audit_reports",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column(
            "project_id", sa.String(length=36), sa.ForeignKey("audit_projects.id"), nullable=False
        ),
        sa.Column(
            "execution_id",
            sa.String(length=36),
            sa.ForeignKey("audit_executions.id"),
            nullable=False,
        ),
        sa.Column("test_code", sa.String(length=20), nullable=False),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("summary", sa.JSON(), nullable=False),
        sa.Column("stored_path", sa.Text(), nullable=False),
        sa.Column(
            "generated_at",
            sa.DateTime(),
            nullable=False,
            server_default=sa.text("CURRENT_TIMESTAMP"),
        ),
    )
    op.create_index("ix_audit_reports_project", "audit_reports", ["project_id"])
    op.create_index("ix_audit_reports_execution", "audit_reports", ["execution_id"])


def downgrade() -> None:
    op.drop_index("ix_audit_reports_execution", table_name="audit_reports")
    op.drop_index("ix_audit_reports_project", table_name="audit_reports")
    op.drop_table("audit_reports")

    op.drop_index("ix_finding_evidences_finding", table_name="finding_evidences")
    op.drop_table("finding_evidences")

    op.drop_column("findings", "reviewed_at")
    op.drop_column("findings", "reviewer_note")
    op.drop_column("findings", "classification")

    op.drop_index("ix_test_configurations_project", table_name="test_configurations")
    op.drop_table("test_configurations")
