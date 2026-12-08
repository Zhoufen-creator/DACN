"""Mark accounts restricted to demo mode."""

from alembic import op
import sqlalchemy as sa


revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        "users", sa.Column("is_demo", sa.Boolean(), nullable=False, server_default=sa.false())
    )


def downgrade():
    op.execute("UPDATE users SET is_active = false WHERE is_demo")
    op.drop_column("users", "is_demo")
