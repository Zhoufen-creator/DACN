from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.errors import AppError
from app.integrations.decision import decide
from app.integrations.ml import NotebookAdapter, to_record
from app.models.predictions import Decision, Prediction, ReviewStatus
from app.models.registry import ModelVersion
from app.models.policies import PolicyConfig
from app.models.transactions import Transaction
from app.models.users import Role
from app.repositories import policies, registry
from app.repositories.records import add, get_record
from app.core.security import require_admin
from app.schemas.predictions import Predict
from app.services.registry import assert_model_ready, primary_model


def resolve(db: Session, model, record_id: int | None, defaults, description: str):
    if record_id is not None:
        record = get_record(db, model, record_id)
        if not record.is_active:
            raise AppError(409, "inactive_version", f"{description} này đã ngừng sử dụng.")
        return record
    records = defaults(db)
    if not records:
        raise AppError(503, "version_unavailable", f"Chưa có {description} sẵn sàng.")
    if len(records) > 1:
        raise AppError(409, "version_required", f"Cần chỉ định phiên bản {description}.")
    return records[0]


def predict(db: Session, data: Predict, user):
    transaction = get_record(db, Transaction, data.transaction_id)
    if transaction.evaluation_only:
        raise AppError(409, "evaluation_only", "Dữ liệu kiểm thử cần được xử lý trong đợt mô phỏng.")
    if user.role == Role.ANALYST:
        from app.repositories import demo as demo_repository
        from app.services.demo import scenario_policy, select_policy

        if data.model_version_id is not None or data.policy_id is not None:
            raise AppError(403, "forbidden", "Chỉ quản trị viên được chọn mô hình và chính sách.")
        model = primary_model(db)
        if model is None:
            raise AppError(503, "version_unavailable", "Chưa có mô hình sẵn sàng.")
        policy = select_policy(db, model, scenario_policy(db, demo_repository.config(db).scenario))
    else:
        model = resolve(db, ModelVersion, data.model_version_id, registry.default_models, "mô hình")
        policy = resolve(db, PolicyConfig, data.policy_id, policies.default_thresholds, "chính sách")
    assert_model_ready(model)
    prediction = evaluate_transaction(db, transaction, model, policy)
    add(db, prediction)
    db.commit()
    db.refresh(prediction)
    return prediction


def detail(db, prediction_id, user):
    row = get_record(db, Prediction, prediction_id)
    if row.test_run_id is not None:
        require_admin(user)
    if user.role == Role.ANALYST:
        model = primary_model(db)
        if model is None or model.id != row.model_version_id:
            raise AppError(404, "not_found", "Không tìm thấy kết quả của mô hình đang áp dụng.")
    return row


def evaluate_transaction(db, transaction, model, policy, run_id=None, defer_capacity=False):
    from app.services.history import history_for

    config = settings()
    adapter = NotebookAdapter(config.artifact_root, research_root=config.dacn_root)
    record = to_record(transaction.amount, transaction.source_transaction_time, transaction.features_json)
    history = history_for(db, transaction.dataset_key, transaction.id, [transaction.features_json.get("card1")])
    output = adapter.predict(model, record, history)
    return make_prediction(transaction, model, policy, output, run_id, defer_capacity)


def make_prediction(transaction, model, policy, output, run_id=None, defer_capacity=False):
    decision = decide(output, transaction.amount, policy, batch=defer_capacity)
    return Prediction(
        transaction_id=transaction.id, model_version_id=model.id, policy_id=policy.id, test_run_id=run_id,
        raw_score=output.raw_score, predicted_prob=output.predicted_prob,
        calibrated_prob=output.calibrated_prob, expected_costs_json=decision.costs,
        review_benefit=decision.review_benefit, system_decision=None if defer_capacity else decision.action,
        review_status=(ReviewStatus.PENDING_REVIEW if not defer_capacity and decision.action == Decision.REVIEW
                       else ReviewStatus.NOT_REQUIRED),
    )
