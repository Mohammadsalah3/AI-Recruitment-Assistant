"""add job management fields

Revision ID: 75898e8d97c5
Revises: c185ed925f9f
Create Date: 2026-08-26 00:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = "75898e8d97c5"
down_revision: Union[str, None] = "c185ed925f9f"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # SQLAlchemy's Enum type stores the Python enum member's NAME (not .value) by default,
    # matching the existing user_role column's ('HR', 'CANDIDATE') convention.
    job_status = sa.Enum("DRAFT", "PUBLISHED", "CLOSED", name="job_status")
    job_status.create(op.get_bind(), checkfirst=True)

    op.add_column(
        "jobs", sa.Column("responsibilities", sa.JSON(), nullable=False, server_default=sa.text("'[]'"))
    )
    op.add_column(
        "jobs", sa.Column("required_skills", sa.JSON(), nullable=False, server_default=sa.text("'[]'"))
    )
    op.add_column(
        "jobs", sa.Column("preferred_skills", sa.JSON(), nullable=False, server_default=sa.text("'[]'"))
    )
    op.add_column("jobs", sa.Column("required_experience", sa.String(length=255), nullable=True))
    op.add_column("jobs", sa.Column("education_requirement", sa.String(length=255), nullable=True))
    op.add_column("jobs", sa.Column("location", sa.String(length=255), nullable=True))
    op.add_column("jobs", sa.Column("work_type", sa.String(length=50), nullable=True))
    op.add_column(
        "jobs", sa.Column("screening_questions", sa.JSON(), nullable=False, server_default=sa.text("'[]'"))
    )
    op.add_column(
        "jobs",
        sa.Column("status", job_status, nullable=False, server_default="DRAFT"),
    )
    op.add_column("jobs", sa.Column("hr_id", sa.Integer(), nullable=True))
    op.add_column("jobs", sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True))

    op.create_index(op.f("ix_jobs_hr_id"), "jobs", ["hr_id"])
    op.create_foreign_key(
        "fk_jobs_hr_id_users", "jobs", "users", ["hr_id"], ["id"], ondelete="SET NULL"
    )


def downgrade() -> None:
    op.drop_constraint("fk_jobs_hr_id_users", "jobs", type_="foreignkey")
    op.drop_index(op.f("ix_jobs_hr_id"), table_name="jobs")

    op.drop_column("jobs", "updated_at")
    op.drop_column("jobs", "hr_id")
    op.drop_column("jobs", "status")
    op.drop_column("jobs", "screening_questions")
    op.drop_column("jobs", "work_type")
    op.drop_column("jobs", "location")
    op.drop_column("jobs", "education_requirement")
    op.drop_column("jobs", "required_experience")
    op.drop_column("jobs", "preferred_skills")
    op.drop_column("jobs", "required_skills")
    op.drop_column("jobs", "responsibilities")

    job_status = sa.Enum("DRAFT", "PUBLISHED", "CLOSED", name="job_status")
    job_status.drop(op.get_bind(), checkfirst=True)
