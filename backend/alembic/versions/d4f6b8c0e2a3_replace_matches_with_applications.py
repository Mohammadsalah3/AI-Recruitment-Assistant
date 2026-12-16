"""replace the legacy matches pipeline with applications

Revision ID: d4f6b8c0e2a3
Revises: c3e5a7b9d1f2
Create Date: 2026-12-16 17:00:00.000000

Quick Match used to bulk-upload CVs as free-floating candidates and rank them in a separate
`matches` table. Bulk-imported CVs are now applications on a job and go through screening runs.

Each existing bulk-uploaded candidate becomes an application on the job it was uploaded for. Quick
Match always created the job, then uploaded the CVs, then matched them, so that job is the most
recent job, created no later than the candidate, that the candidate was matched against (and, for a
candidate whose uploader is known, one owned by that uploader). The candidate is then owned by that
job's HR user. Jobs created before accounts existed have no owner (hr_id NULL); their candidates
are still linked to them, so the history is kept if those jobs are assigned an owner later.
Candidates with no such job (never matched) are left as they are.
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = "d4f6b8c0e2a3"
down_revision: Union[str, None] = "c3e5a7b9d1f2"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute(
        """
        INSERT INTO applications (candidate_id, job_id, status, created_at)
        SELECT DISTINCT ON (c.id) c.id, j.id, 'APPLIED', c.created_at
        FROM candidates c
        JOIN matches m ON m.candidate_id = c.id
        JOIN jobs j ON j.id = m.job_id
        WHERE c.user_id IS NULL
          AND j.created_at <= c.created_at
          AND (c.uploaded_by_id IS NULL OR c.uploaded_by_id = j.hr_id)
        ORDER BY c.id, j.created_at DESC, j.id DESC
        ON CONFLICT ON CONSTRAINT uq_applications_candidate_job DO NOTHING
        """
    )
    op.execute(
        """
        UPDATE candidates c
        SET uploaded_by_id = j.hr_id
        FROM applications a
        JOIN jobs j ON j.id = a.job_id
        WHERE a.candidate_id = c.id
          AND c.user_id IS NULL
          AND c.uploaded_by_id IS NULL
        """
    )
    op.drop_table("matches")


def downgrade() -> None:
    # Recreates the (empty) table only; converted applications are kept.
    op.create_table(
        "matches",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("job_id", sa.Integer(), nullable=False),
        sa.Column("candidate_id", sa.Integer(), nullable=False),
        sa.Column("ranking", sa.Integer(), nullable=True),
        sa.Column("match_score", sa.Float(), nullable=True),
        sa.Column("ats_score", sa.Float(), nullable=True),
        sa.Column("analysis_json", sa.JSON(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["candidate_id"], ["candidates.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["job_id"], ["jobs.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_matches_candidate_id"), "matches", ["candidate_id"], unique=False)
    op.create_index(op.f("ix_matches_job_id"), "matches", ["job_id"], unique=False)
