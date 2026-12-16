"""scope bulk-uploaded candidates to the uploading HR user

Revision ID: b7d2e4f6a8c1
Revises: f2a8b1c3d4e5
Create Date: 2026-12-16 12:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = "b7d2e4f6a8c1"
down_revision: Union[str, None] = "f2a8b1c3d4e5"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("candidates", sa.Column("uploaded_by_id", sa.Integer(), nullable=True))
    op.create_index(op.f("ix_candidates_uploaded_by_id"), "candidates", ["uploaded_by_id"], unique=False)
    op.create_foreign_key(
        "fk_candidates_uploaded_by_id_users",
        "candidates",
        "users",
        ["uploaded_by_id"],
        ["id"],
        ondelete="CASCADE",
    )

    # Candidates' self-service profiles were never meant to be in the legacy matching pipeline
    # (they only reach HR through an Application). Drop any Match rows that pulled them in.
    op.execute(
        "DELETE FROM matches WHERE candidate_id IN (SELECT id FROM candidates WHERE user_id IS NOT NULL)"
    )


def downgrade() -> None:
    op.drop_constraint("fk_candidates_uploaded_by_id_users", "candidates", type_="foreignkey")
    op.drop_index(op.f("ix_candidates_uploaded_by_id"), table_name="candidates")
    op.drop_column("candidates", "uploaded_by_id")
