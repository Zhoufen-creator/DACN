"""Chi phí 3 mức theo số liệu thực tế: mức Thấp / Vừa / Cao, chặn nhầm tính theo số tiền giao dịch."""
from alembic import op
import sqlalchemy as sa


revision = "0006_real_cost"
down_revision = "0005_research_demo"
branch_labels = None
depends_on = None

OLD_METHOD = ("(decision_method = 'ARTIFACT_THRESHOLD' AND review_cost IS NULL AND false_block_cost IS NULL AND "
              "detect_rate IS NULL AND max_review_limit IS NULL) OR (decision_method = 'EXPECTED_COST' AND "
              "review_cost IS NOT NULL AND false_block_cost IS NOT NULL AND detect_rate IS NOT NULL)")
NEW_METHOD = ("(decision_method = 'ARTIFACT_THRESHOLD' AND review_cost IS NULL AND false_block_cost IS NULL AND "
              "detect_rate IS NULL AND max_review_limit IS NULL AND block_margin IS NULL) OR "
              "(decision_method = 'EXPECTED_COST' AND review_cost IS NOT NULL AND detect_rate IS NOT NULL AND "
              "(false_block_cost IS NOT NULL OR block_margin IS NOT NULL))")
FORMULA = ("(block_margin IS NULL AND block_churn IS NULL AND block_s_bar IS NULL) OR "
           "(block_margin BETWEEN 0 AND 1 AND block_churn BETWEEN 0 AND 1 AND block_s_bar >= 0 "
           "AND block_s_bar < 'Infinity'::float8)")


def upgrade():
    for name in ("block_margin", "block_churn", "block_s_bar"):
        op.add_column("policy_configs", sa.Column(name, sa.Float()))
    op.drop_constraint("policy_method_parameters", "policy_configs", type_="check")
    op.create_check_constraint("policy_method_parameters", "policy_configs", NEW_METHOD)
    op.create_check_constraint("policy_block_formula", "policy_configs", FORMULA)
    op.drop_constraint("demo_cost_scenario", "demo_config", type_="check")
    op.alter_column("demo_config", "scenario", type_=sa.String(10), server_default="Vừa")
    op.execute("UPDATE demo_config SET scenario = 'Vừa'")
    op.create_check_constraint("demo_cost_scenario", "demo_config", "scenario IN ('Thấp', 'Vừa', 'Cao')")
    # Kịch bản A/B/C cũ (chi phí giả định) không dùng nữa; giữ lại vì các dự đoán cũ còn tham chiếu.
    op.execute("UPDATE policy_configs SET is_active = false WHERE name IN ('Kịch bản A', 'Kịch bản B', 'Kịch bản C')")


def downgrade():
    op.drop_constraint("demo_cost_scenario", "demo_config", type_="check")
    op.execute("UPDATE demo_config SET scenario = 'B'")
    op.alter_column("demo_config", "scenario", type_=sa.String(1), server_default="B")
    op.create_check_constraint("demo_cost_scenario", "demo_config", "scenario IN ('A', 'B', 'C')")
    op.execute("DELETE FROM policy_configs WHERE block_margin IS NOT NULL AND id NOT IN (SELECT policy_id FROM predictions) "
               "AND id NOT IN (SELECT policy_id FROM test_runs)")
    op.drop_constraint("policy_block_formula", "policy_configs", type_="check")
    op.drop_constraint("policy_method_parameters", "policy_configs", type_="check")
    op.create_check_constraint("policy_method_parameters", "policy_configs", OLD_METHOD)
    for name in ("block_s_bar", "block_churn", "block_margin"):
        op.drop_column("policy_configs", name)
