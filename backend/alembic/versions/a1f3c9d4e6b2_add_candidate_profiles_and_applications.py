"""add candidate profile fields and applications table

Revision ID: a1f3c9d4e6b2
Revises: 75898e8d97c5
Create Date: 2026-08-26 12:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = "a1f3c9d4e6b2"
down_revision: Union[str, None] = "75898e8d97c5"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("candidates", sa.Column("user_id", sa.Integer(), nullable=True))
    op.add_column("candidates", sa.Column("resume_file", sa.LargeBinary(), nullable=True))
    op.add_column("candidates", sa.Column("resume_filename", sa.String(length=255), nullable=True))
    op.add_column("candidates", sa.Column("resume_content_type", sa.String(length=100), nullable=True))
    op.add_column("candidates", sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True))

    op.create_index(op.f("ix_candidates_user_id"), "candidates", ["user_id"], unique=True)
    op.create_foreign_key(
        "fk_candidates_user_id_users", "candidates", "users", ["user_id"], ["id"], ondelete="CASCADE"
    )

    # create_table below creates the "application_status" enum type automatically as part of
    # the table's DDL (no separate .create() call needed -- doing both would try to CREATE TYPE twice).
    op.create_table(
        "applications",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("candidate_id", sa.Integer(), nullable=False),
        sa.Column("job_id", sa.Integer(), nullable=False),
        sa.Column(
            "status",
            sa.Enum(
                "APPLIED", "SCREENING", "SHORTLISTED", "INTERVIEW", "REJECTED",
                name="application_status",
            ),
            nullable=False,
            server_default="APPLIED",
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["candidate_id"], ["candidates.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["job_id"], ["jobs.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("candidate_id", "job_id", name="uq_applications_candidate_job"),
    )
    op.create_index(op.f("ix_applications_candidate_id"), "applications", ["candidate_id"])
    op.create_index(op.f("ix_applications_job_id"), "applications", ["job_id"])


def downgrade() -> None:
    op.drop_index(op.f("ix_applications_job_id"), table_name="applications")
    op.drop_index(op.f("ix_applications_candidate_id"), table_name="applications")
    op.drop_table("applications")

    application_status = sa.Enum(
        "APPLIED", "SCREENING", "SHORTLISTED", "INTERVIEW", "REJECTED", name="application_status"
    )
    application_status.drop(op.get_bind(), checkfirst=True)

    op.drop_constraint("fk_candidates_user_id_users", "candidates", type_="foreignkey")
    op.drop_index(op.f("ix_candidates_user_id"), table_name="candidates")

    op.drop_column("candidates", "updated_at")
    op.drop_column("candidates", "resume_content_type")
    op.drop_column("candidates", "resume_filename")
    op.drop_column("candidates", "resume_file")
    op.drop_column("candidates", "user_id")
