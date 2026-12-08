from sqlalchemy import func, select, true

from app.models.predictions import Decision, Prediction
from app.models.reviews import ReviewLog
from app.models.transactions import Transaction
from app.models.users import User
from app.repositories.transactions import latest_prediction


def snapshot(db, since, model_id=None):
    active_source = Transaction.evaluation_only.is_(False)
    operational = Prediction.test_run_id.is_(None)
    if model_id is not None:
        operational &= Prediction.model_version_id == model_id
    latest = latest_prediction(model_id)
    # Resolve the newest operational prediction for all visible transactions in one pass.
    latest_in_period = (
        select(Prediction.transaction_id, Prediction.system_decision)
        .join(Transaction, Transaction.id == Prediction.transaction_id)
        .where(operational, active_source, Transaction.created_at >= since)
        .distinct(Prediction.transaction_id)
        .order_by(Prediction.transaction_id, Prediction.predicted_at.desc(), Prediction.id.desc())
        .subquery()
    )
    groups = db.execute(
        select(latest_in_period.c.system_decision, func.count()).select_from(Transaction)
        .outerjoin(latest_in_period, latest_in_period.c.transaction_id == Transaction.id)
        .where(active_source, Transaction.created_at >= since)
        .group_by(latest_in_period.c.system_decision)
    ).all()
    stages = dict(db.execute(select(Prediction.review_status, func.count()).join(Transaction).where(
        active_source, operational, Prediction.system_decision == Decision.REVIEW,
        Transaction.created_at >= since,
    ).group_by(Prediction.review_status)).all())
    prediction_count = db.scalar(select(func.count()).select_from(Prediction).join(Transaction).where(
        active_source, operational, Transaction.created_at >= since,
    ))
    day = func.date_trunc("day", func.timezone("UTC", Transaction.created_at))
    timeline = dict(db.execute(select(day, func.count()).where(
        active_source, Transaction.created_at >= since,
    ).group_by(day).order_by(day)).all())
    recent = db.execute(select(
        Transaction.id, Transaction.amount, Transaction.created_at, latest.c.system_decision, latest.c.review_status
    ).select_from(Transaction).outerjoin(latest, true()).where(
        active_source, Transaction.created_at >= since,
    ).order_by(Transaction.id.desc()).limit(8)).mappings()
    activity = db.execute(select(
        ReviewLog.id, ReviewLog.event, ReviewLog.analyst_decision, ReviewLog.reviewed_at,
        Prediction.transaction_id, User.username,
    ).join(Prediction, Prediction.id == ReviewLog.prediction_id)
     .join(Transaction, Transaction.id == Prediction.transaction_id)
     .join(User, User.id == ReviewLog.analyst_id).where(
        active_source, operational, ReviewLog.reviewed_at >= since,
    ).order_by(ReviewLog.id.desc()).limit(5)).mappings()
    return groups, stages, prediction_count, timeline, recent, activity
