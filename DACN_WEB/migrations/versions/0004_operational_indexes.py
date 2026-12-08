"""Add indexes for latest predictions and pending review priority."""

from alembic import op
import sqlalchemy as sa


revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None


def upgrade():
    op.create_index(
        "ix_predictions_operational_latest", "predictions",
        ["transaction_id", sa.text("predicted_at DESC"), sa.text("id DESC")],
        postgresql_include=["system_decision", "review_status"],
        postgresql_where=sa.text("test_run_id IS NULL"),
    )
    op.create_index(
        "ix_predictions_review_priority", "predictions",
        ["review_status", sa.text("review_benefit DESC NULLS LAST"), "predicted_at", "id"],
        postgresql_where=sa.text("test_run_id IS NULL AND system_decision = 'REVIEW'"),
    )


def downgrade():
    op.drop_index("ix_predictions_review_priority", table_name="predictions")
    op.drop_index("ix_predictions_operational_latest", table_name="predictions")
