"""add screening runs/results and embedding cache columns

Revision ID: f2a8b1c3d4e5
Revises: a1f3c9d4e6b2
Create Date: 2026-08-26 13:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = "f2a8b1c3d4e5"
down_revision: Union[str, None] = "a1f3c9d4e6b2"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("jobs", sa.Column("requirements_embedding", sa.JSON(), nullable=True))
    op.add_column("jobs", sa.Column("requirements_embedding_source_hash", sa.String(length=64), nullable=True))
    op.add_column("candidates", sa.Column("profile_embedding", sa.JSON(), nullable=True))
    op.add_column("candidates", sa.Column("profile_embedding_source_hash", sa.String(length=64), nullable=True))

    # create_table below creates the "screening_run_status"/"screening_ai_status" enum types
    # automatically as part of the tables' DDL (no separate .create() call needed).
    op.create_table(
        "screening_runs",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("job_id", sa.Integer(), nullable=False),
        sa.Column("hr_id", sa.Integer(), nullable=True),
        sa.Column("top_k", sa.Integer(), nullable=False),
        sa.Column("applicant_count", sa.Integer(), nullable=False),
        sa.Column(
            "status",
            sa.Enum("RUNNING", "COMPLETED", "FAILED", name="screening_run_status"),
            nullable=False,
            server_default="RUNNING",
        ),
        sa.Column("scoring_weights", sa.JSON(), nullable=True),
        sa.Column("error_message", sa.String(length=1000), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["job_id"], ["jobs.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["hr_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_screening_runs_job_id"), "screening_runs", ["job_id"])

    op.create_table(
        "screening_results",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("screening_run_id", sa.Integer(), nullable=False),
        sa.Column("application_id", sa.Integer(), nullable=False),
        sa.Column("candidate_id", sa.Integer(), nullable=False),
        sa.Column("rank", sa.Integer(), nullable=False),
        sa.Column("semantic_score", sa.Float(), nullable=False),
        sa.Column("skill_score", sa.Float(), nullable=False),
        sa.Column("experience_score", sa.Float(), nullable=False),
        sa.Column("overall_score", sa.Float(), nullable=False),
        sa.Column("skill_analysis", sa.JSON(), nullable=False),
        sa.Column("experience_analysis", sa.JSON(), nullable=False),
        sa.Column(
            "ai_status",
            sa.Enum("SUCCESS", "FAILED", name="screening_ai_status"),
            nullable=False,
        ),
        sa.Column("ai_error", sa.String(length=1000), nullable=True),
        sa.Column("ai_analysis", sa.JSON(), nullable=True),
        sa.Column("interview_questions", sa.JSON(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["screening_run_id"], ["screening_runs.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["application_id"], ["applications.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["candidate_id"], ["candidates.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("screening_run_id", "application_id", name="uq_screening_run_application"),
    )
    op.create_index(op.f("ix_screening_results_screening_run_id"), "screening_results", ["screening_run_id"])
    op.create_index(op.f("ix_screening_results_application_id"), "screening_results", ["application_id"])


def downgrade() -> None:
    op.drop_index(op.f("ix_screening_results_application_id"), table_name="screening_results")
    op.drop_index(op.f("ix_screening_results_screening_run_id"), table_name="screening_results")
    op.drop_table("screening_results")

    screening_ai_status = sa.Enum("SUCCESS", "FAILED", name="screening_ai_status")
    screening_ai_status.drop(op.get_bind(), checkfirst=True)

    op.drop_index(op.f("ix_screening_runs_job_id"), table_name="screening_runs")
    op.drop_table("screening_runs")

    screening_run_status = sa.Enum("RUNNING", "COMPLETED", "FAILED", name="screening_run_status")
    screening_run_status.drop(op.get_bind(), checkfirst=True)

    op.drop_column("candidates", "profile_embedding_source_hash")
    op.drop_column("candidates", "profile_embedding")
    op.drop_column("jobs", "requirements_embedding_source_hash")
    op.drop_column("jobs", "requirements_embedding")
