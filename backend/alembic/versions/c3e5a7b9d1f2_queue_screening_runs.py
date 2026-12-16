"""queue screening runs for a background worker

Revision ID: c3e5a7b9d1f2
Revises: b7d2e4f6a8c1
Create Date: 2026-12-16 15:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = "c3e5a7b9d1f2"
down_revision: Union[str, None] = "b7d2e4f6a8c1"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Enum labels are stored by member name. ADD VALUE may run inside the migration transaction on
    # PostgreSQL 12+, as long as the new label isn't used in that same transaction.
    op.execute("ALTER TYPE screening_run_status ADD VALUE IF NOT EXISTS 'QUEUED' BEFORE 'RUNNING'")

    op.add_column("screening_runs", sa.Column("progress_done", sa.Integer(), server_default="0", nullable=False))
    op.add_column("screening_runs", sa.Column("attempts", sa.Integer(), server_default="0", nullable=False))
    op.add_column("screening_runs", sa.Column("started_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("screening_runs", sa.Column("heartbeat_at", sa.DateTime(timezone=True), nullable=True))
    op.create_index("ix_screening_runs_status_created_at", "screening_runs", ["status", "created_at"], unique=False)

    # Runs created by the old synchronous pipeline are complete; record their progress.
    op.execute(
        "UPDATE screening_runs SET progress_done = "
        "(SELECT count(*) FROM screening_results r WHERE r.screening_run_id = screening_runs.id), "
        "started_at = created_at"
    )


def downgrade() -> None:
    op.drop_index("ix_screening_runs_status_created_at", table_name="screening_runs")
    op.drop_column("screening_runs", "heartbeat_at")
    op.drop_column("screening_runs", "started_at")
    op.drop_column("screening_runs", "attempts")
    op.drop_column("screening_runs", "progress_done")
    # PostgreSQL can't drop an enum label; fail any queued runs so the leftover label is unused.
    op.execute("UPDATE screening_runs SET status = 'FAILED' WHERE status = 'QUEUED'")
