from math import isfinite

from app.core.errors import AppError
from app.models.policies import PolicyConfig, PolicyMethod
from app.models.registry import ModelVersion
from app.repositories import policies
from app.repositories.records import add, get_record, lock_scope
from app.services.audit import record
from app.services.registry import assert_model_ready


def detail(db, policy_id):
    return get_record(db, PolicyConfig, policy_id)


def listing(db, limit, offset):
    return policies.listing(db, limit, offset)


def create(db, data, user):
    lock_scope(db, 302)
    row = PolicyConfig(
        **data.model_dump(), version=policies.next_version(db, data.name), decision_method=PolicyMethod.EXPECTED_COST,
        is_active=False, is_simulation_assumption=True, updated_by=user.id,
    )
    add(db, row, flush=True)
    record(db, user, "POLICY_CREATE", "policy", row.id, version=row.version)
    db.commit()
    return row


def activate(db, policy_id, model_version_id, user):
    lock_scope(db, 302)
    row = get_record(db, PolicyConfig, policy_id)
    model = get_record(db, ModelVersion, model_version_id)
    if not model.is_active:
        raise AppError(409, "inactive_version", "Mô hình chưa kích hoạt.")
    assert_model_ready(model)
    if row.decision_method == PolicyMethod.EXPECTED_COST and not model.calibrator_path:
        raise AppError(409, "calibrator_required", "Chính sách cần bộ hiệu chỉnh của mô hình.")
    policies.deactivate_older(db, row)
    if not row.is_active:
        row.is_active = True
        record(db, user, "POLICY_ACTIVATE", "policy", row.id, model_version_id=model.id)
    db.commit()
    return row


def add_from_cli(db, admin, args):
    if not all(isfinite(v) and v >= 0 for v in (args.review_cost, args.block_cost, args.detect_rate)):
        raise ValueError("Tham số chi phí hoặc tỷ lệ phát hiện không hợp lệ.")
    if args.detect_rate > 1 or args.version < 1:
        raise ValueError("Tỷ lệ phát hiện phải thuộc [0, 1] và phiên bản phải lớn hơn 0.")
    policy = PolicyConfig(
        name=args.name, version=args.version, decision_method=PolicyMethod.EXPECTED_COST,
        review_cost=args.review_cost, false_block_cost=args.block_cost,
        detect_rate=args.detect_rate, is_simulation_assumption=True, is_active=True,
        updated_by=admin.id,
    )
    add(db, policy, flush=True)
    record(db, admin, 'POLICY_CREATE', 'policy', policy.id, version=policy.version)
