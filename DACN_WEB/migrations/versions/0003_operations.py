"""Add operational provenance, review ownership and audit history."""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("users", sa.Column("token_version", sa.Integer(), nullable=False, server_default="0"))
    op.add_column("transactions", sa.Column("dataset_key", sa.String(64)))
    op.add_column("transactions", sa.Column("dataset_name", sa.String(120)))
    op.add_column("transactions", sa.Column("source_row", sa.Integer()))
    op.add_column("transactions", sa.Column("evaluation_only", sa.Boolean(), nullable=False, server_default=sa.false()))
    op.create_index("ix_transactions_dataset_key", "transactions", ["dataset_key"])
    op.create_unique_constraint("uq_transaction_dataset_row", "transactions", ["dataset_key", "source_row"])
    op.create_unique_constraint("uq_prediction_run_transaction", "predictions", ["test_run_id", "transaction_id"])
    op.add_column("predictions", sa.Column("assigned_to", sa.Integer()))
    op.create_foreign_key("fk_prediction_assigned_to", "predictions", "users", ["assigned_to"], ["id"])
    op.create_index("ix_predictions_assigned_to", "predictions", ["assigned_to"])
    op.add_column("review_logs", sa.Column("event", sa.String(20), nullable=False, server_default="DECISION"))
    op.add_column("review_logs", sa.Column("from_status", sa.String(24)))
    op.add_column("review_logs", sa.Column("to_status", sa.String(24)))
    op.alter_column("review_logs", "analyst_decision", nullable=True)
    op.add_column("test_runs", sa.Column("next_step_at", sa.DateTime(timezone=True)))
    op.create_index("ix_test_runs_next_step_at", "test_runs", ["next_step_at"])
    op.drop_constraint("test_status", "test_runs", type_="check")
    op.create_check_constraint("test_status", "test_runs", "status IN ('PENDING','RUNNING','COMPLETED','FAILED','CANCELLED')")
    op.create_table(
        "audit_logs",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("actor_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("action", sa.String(40), nullable=False),
        sa.Column("entity", sa.String(30), nullable=False),
        sa.Column("entity_id", sa.Integer(), nullable=False),
        sa.Column("detail", JSONB(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index("ix_audit_logs_actor_id", "audit_logs", ["actor_id"])
    op.create_index("ix_audit_logs_action", "audit_logs", ["action"])


def downgrade():
    raise RuntimeError("Downgrading would discard audit and review history. Restore a database backup instead.")
