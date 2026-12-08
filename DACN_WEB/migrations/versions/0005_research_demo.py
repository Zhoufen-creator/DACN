from alembic import op
import sqlalchemy as sa


revision = "0005_research_demo"
down_revision = "0004"
branch_labels = None
depends_on = None


def upgrade():
    config = op.create_table(
        "demo_config",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=False),
        sa.Column("primary_model_id", sa.Integer(), sa.ForeignKey("model_versions.id")),
        sa.Column("scenario", sa.String(1), nullable=False, server_default="B"),
        sa.Column("review_limit", sa.Integer(), server_default="100"),
        sa.CheckConstraint("id = 1", name="demo_singleton"),
        sa.CheckConstraint("scenario IN ('A', 'B', 'C')", name="demo_cost_scenario"),
        sa.CheckConstraint("review_limit >= 0", name="demo_review_limit"),
    )
    op.bulk_insert(config, [{"id": 1}])


def downgrade():
    op.drop_table("demo_config")
