"""Initial PostgreSQL schema"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = '0001'
down_revision = None
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        'model_versions',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('name', sa.String(length=100), nullable=False),
        sa.Column('version', sa.String(length=100), nullable=False),
        sa.Column('artifact_path', sa.Text(), nullable=False),
        sa.Column('calibrator_path', sa.Text(), nullable=True),
        sa.Column('feature_schema_json', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column('metadata_json', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column('supports_shap', sa.Boolean(), server_default='false', nullable=False),
        sa.Column('eval_metrics_json', postgresql.JSONB(none_as_null=True, astext_type=sa.Text()), nullable=True),
        sa.Column('is_active', sa.Boolean(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('name', 'version'),
    )
    op.create_table(
        'transactions',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('source_type', sa.String(length=40), nullable=False),
        sa.Column('source_reference', sa.String(length=250), nullable=True),
        sa.Column('amount', sa.Float(), nullable=False),
        sa.Column('features_json', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column('ground_truth_class', sa.Integer(), nullable=True),
        sa.Column('source_transaction_time', sa.Float(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.CheckConstraint("amount >= 0 AND amount < 'Infinity'::float8", name='transaction_amount'),
        sa.CheckConstraint('ground_truth_class IN (0, 1)', name='transaction_ground_truth'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index(op.f('ix_transactions_source_type'), 'transactions', ['source_type'], unique=False)
    op.create_table(
        'users',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('username', sa.String(length=64), nullable=False),
        sa.Column('password_hash', sa.String(length=255), nullable=False),
        sa.Column('full_name', sa.String(length=160), nullable=False),
        sa.Column('role', sa.Enum('ADMIN', 'ANALYST', name='user_role', native_enum=False, create_constraint=True), nullable=False),
        sa.Column('is_active', sa.Boolean(), server_default='true', nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('username'),
    )
    op.create_table(
        'policy_configs',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('name', sa.String(length=100), nullable=False),
        sa.Column('version', sa.Integer(), nullable=False),
        sa.Column('decision_method', sa.Enum('ARTIFACT_THRESHOLD', 'EXPECTED_COST', name='policy_method', native_enum=False, create_constraint=True), nullable=False),
        sa.Column('is_simulation_assumption', sa.Boolean(), nullable=False),
        sa.Column('review_cost', sa.Float(), nullable=True),
        sa.Column('false_block_cost', sa.Float(), nullable=True),
        sa.Column('detect_rate', sa.Float(), nullable=True),
        sa.Column('max_review_limit', sa.Integer(), nullable=True),
        sa.Column('is_active', sa.Boolean(), nullable=False),
        sa.Column('updated_by', sa.Integer(), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.CheckConstraint("(decision_method = 'ARTIFACT_THRESHOLD' AND review_cost IS NULL AND false_block_cost IS NULL AND detect_rate IS NULL AND max_review_limit IS NULL) OR (decision_method = 'EXPECTED_COST' AND review_cost IS NOT NULL AND false_block_cost IS NOT NULL AND detect_rate IS NOT NULL)", name='policy_method_parameters'),
        sa.CheckConstraint("false_block_cost >= 0 AND false_block_cost < 'Infinity'::float8", name='policy_block_cost'),
        sa.CheckConstraint("review_cost >= 0 AND review_cost < 'Infinity'::float8", name='policy_review_cost'),
        sa.CheckConstraint('detect_rate BETWEEN 0 AND 1', name='policy_detect_rate'),
        sa.CheckConstraint('max_review_limit >= 0', name='policy_review_limit'),
        sa.CheckConstraint('version > 0', name='policy_version_positive'),
        sa.ForeignKeyConstraint(['updated_by'], ['users.id'], ),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('name', 'version'),
    )
    op.create_index(op.f('ix_policy_configs_updated_by'), 'policy_configs', ['updated_by'], unique=False)
    op.create_table(
        'test_runs',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('name', sa.String(length=100), nullable=False),
        sa.Column('test_type', sa.Enum('REPLAY', 'BATCH', 'MODEL_COMPARISON', name='test_type', native_enum=False, create_constraint=True), nullable=False),
        sa.Column('dataset_reference', sa.Text(), nullable=False),
        sa.Column('model_version_id', sa.Integer(), nullable=False),
        sa.Column('policy_id', sa.Integer(), nullable=False),
        sa.Column('configuration_json', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column('metrics_json', postgresql.JSONB(none_as_null=True, astext_type=sa.Text()), nullable=True),
        sa.Column('status', sa.Enum('PENDING', 'RUNNING', 'COMPLETED', 'FAILED', name='test_status', native_enum=False, create_constraint=True), nullable=False),
        sa.Column('created_by', sa.Integer(), nullable=False),
        sa.Column('started_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('completed_at', sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint('completed_at >= started_at', name='test_run_time_order'),
        sa.ForeignKeyConstraint(['created_by'], ['users.id'], ),
        sa.ForeignKeyConstraint(['model_version_id'], ['model_versions.id'], ),
        sa.ForeignKeyConstraint(['policy_id'], ['policy_configs.id'], ),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index(op.f('ix_test_runs_created_by'), 'test_runs', ['created_by'], unique=False)
    op.create_index(op.f('ix_test_runs_model_version_id'), 'test_runs', ['model_version_id'], unique=False)
    op.create_index(op.f('ix_test_runs_policy_id'), 'test_runs', ['policy_id'], unique=False)
    op.create_table(
        'predictions',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('transaction_id', sa.Integer(), nullable=False),
        sa.Column('model_version_id', sa.Integer(), nullable=False),
        sa.Column('policy_id', sa.Integer(), nullable=False),
        sa.Column('test_run_id', sa.Integer(), nullable=True),
        sa.Column('raw_score', sa.Float(), nullable=True),
        sa.Column('predicted_prob', sa.Float(), nullable=True),
        sa.Column('calibrated_prob', sa.Float(), nullable=True),
        sa.Column('expected_costs_json', postgresql.JSONB(none_as_null=True, astext_type=sa.Text()), nullable=True),
        sa.Column('review_benefit', sa.Float(), nullable=True),
        sa.Column('system_decision', sa.Enum('APPROVE', 'REVIEW', 'RECOMMEND_BLOCK', name='system_decision', native_enum=False, create_constraint=True), nullable=True),
        sa.Column('review_status', sa.Enum('NOT_REQUIRED', 'PENDING_REVIEW', 'IN_PROGRESS', 'RESOLVED', 'ESCALATED', name='review_status', native_enum=False, create_constraint=True), nullable=False),
        sa.Column('predicted_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.CheckConstraint('calibrated_prob BETWEEN 0 AND 1', name='prediction_calibrated_probability'),
        sa.CheckConstraint('predicted_prob BETWEEN 0 AND 1', name='prediction_probability'),
        sa.ForeignKeyConstraint(['model_version_id'], ['model_versions.id'], ),
        sa.ForeignKeyConstraint(['policy_id'], ['policy_configs.id'], ),
        sa.ForeignKeyConstraint(['test_run_id'], ['test_runs.id'], ),
        sa.ForeignKeyConstraint(['transaction_id'], ['transactions.id'], ),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index(op.f('ix_predictions_model_version_id'), 'predictions', ['model_version_id'], unique=False)
    op.create_index(op.f('ix_predictions_policy_id'), 'predictions', ['policy_id'], unique=False)
    op.create_index(op.f('ix_predictions_test_run_id'), 'predictions', ['test_run_id'], unique=False)
    op.create_index('ix_predictions_transaction_history', 'predictions', ['transaction_id', 'predicted_at'], unique=False)
    op.create_table(
        'review_logs',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('prediction_id', sa.Integer(), nullable=False),
        sa.Column('analyst_id', sa.Integer(), nullable=False),
        sa.Column('analyst_decision', sa.Enum('CONFIRM_FRAUD', 'APPROVE_LEGIT', 'ESCALATE', name='analyst_decision', native_enum=False, create_constraint=True), nullable=False),
        sa.Column('note', sa.Text(), nullable=True),
        sa.Column('reviewed_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['analyst_id'], ['users.id'], ),
        sa.ForeignKeyConstraint(['prediction_id'], ['predictions.id'], ),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index(op.f('ix_review_logs_analyst_id'), 'review_logs', ['analyst_id'], unique=False)
    op.create_index(op.f('ix_review_logs_prediction_id'), 'review_logs', ['prediction_id'], unique=False)


def downgrade():
    op.drop_index(op.f('ix_review_logs_prediction_id'), table_name='review_logs')
    op.drop_index(op.f('ix_review_logs_analyst_id'), table_name='review_logs')
    op.drop_table('review_logs')
    op.drop_index('ix_predictions_transaction_history', table_name='predictions')
    op.drop_index(op.f('ix_predictions_test_run_id'), table_name='predictions')
    op.drop_index(op.f('ix_predictions_policy_id'), table_name='predictions')
    op.drop_index(op.f('ix_predictions_model_version_id'), table_name='predictions')
    op.drop_table('predictions')
    op.drop_index(op.f('ix_test_runs_policy_id'), table_name='test_runs')
    op.drop_index(op.f('ix_test_runs_model_version_id'), table_name='test_runs')
    op.drop_index(op.f('ix_test_runs_created_by'), table_name='test_runs')
    op.drop_table('test_runs')
    op.drop_index(op.f('ix_policy_configs_updated_by'), table_name='policy_configs')
    op.drop_table('policy_configs')
    op.drop_table('users')
    op.drop_index(op.f('ix_transactions_source_type'), table_name='transactions')
    op.drop_table('transactions')
    op.drop_table('model_versions')
