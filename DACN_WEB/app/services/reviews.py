from app.core.errors import AppError
from app.models.predictions import Decision, ReviewStatus
from app.models.reviews import AnalystDecision, ReviewLog
from app.models.runs import TestRun, TestType
from app.models.users import Role
from app.repositories import demo, reviews
from app.repositories.records import add
from app.schemas.predictions import PredictionOut, analyst_prediction
from app.services.registry import primary_model


def change(db, prediction_id, user, decision=None, note=None):
    row = reviews.lock_prediction(db, prediction_id)
    replay = db.get(TestRun, row.test_run_id) if row and row.test_run_id else None
    if row is None or (replay and (replay.test_type != TestType.REPLAY or not replay.configuration_json.get("analyst_replay"))):
        raise AppError(404, "not_found", "Không tìm thấy lượt kiểm tra vận hành.")
    if user.role == Role.ANALYST:
        demo.config(db, lock=True)
        primary = primary_model(db)
        if primary is None or row.model_version_id != primary.id:
            raise AppError(404, "not_found", "Không tìm thấy lượt kiểm tra của mô hình đang áp dụng.")
    previous = row.review_status
    if decision is None:
        allowed = previous == ReviewStatus.PENDING_REVIEW or (
            previous == ReviewStatus.ESCALATED and user.role == Role.ADMIN
        )
        if not allowed or row.system_decision != Decision.REVIEW:
            raise AppError(409, "review_transition", "Lượt kiểm tra không thể tiếp nhận ở trạng thái này.")
        row.assigned_to = user.id
        row.review_status = ReviewStatus.IN_PROGRESS
        event = "CLAIM"
    else:
        if previous != ReviewStatus.IN_PROGRESS or row.assigned_to != user.id:
            raise AppError(409, "review_transition", "Chỉ người đang phụ trách mới có thể xử lý lượt này.")
        row.review_status = (
            ReviewStatus.ESCALATED if decision == AnalystDecision.ESCALATE else ReviewStatus.RESOLVED
        )
        if decision == AnalystDecision.ESCALATE:
            row.assigned_to = None
        event = "DECISION"
    add(db, ReviewLog(
        prediction_id=row.id, analyst_id=user.id, event=event, analyst_decision=decision,
        note=note, from_status=previous, to_status=row.review_status,
    ))
    db.commit()
    return row


def listing(db, user, status, limit, offset):
    if user.role == Role.ANALYST:
        primary = primary_model(db)
        if primary is None:
            return []
        return [{**analyst_prediction(row).model_dump(), "amount": amount, "received_at": row.predicted_at}
                for row, amount, *_ in reviews.listing(db, status, limit, offset, analyst_model_id=primary.id)]
    return [
        {**PredictionOut.model_validate(p).model_dump(), "amount": amount, "received_at": received,
         "model_name": name, "model_version": version, "assignee": username}
        for p, amount, received, name, version, username in reviews.listing(db, status, limit, offset)
    ]


def feed(db, limit, offset):
    primary = primary_model(db)
    if primary is None:
        return []
    return [{**analyst_prediction(row).model_dump(), "amount": tx.amount, "received_at": row.predicted_at}
            for row, tx in demo.feed(db, primary.id, limit, offset)]


def history(db, user, transaction_id, prediction_id, decision, limit, offset, completed_only=False):
    result = []
    for log, p, name in reviews.history(db, transaction_id, prediction_id, decision, limit, offset, completed_only):
        row = {"id": log.id, "prediction_id": p.id, "transaction_id": p.transaction_id, "actor": name,
         "event": log.event, "decision": log.analyst_decision, "note": log.note,
         "from_status": log.from_status, "to_status": log.to_status, "reviewed_at": log.reviewed_at}
        if user.role == Role.ADMIN:
            row.update(system_decision=p.system_decision, model_version_id=p.model_version_id, policy_id=p.policy_id)
        result.append(row)
    return result
