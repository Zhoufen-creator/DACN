from sqlalchemy import select

from app.models.predictions import Decision, Prediction
from app.models.registry import ModelVersion
from app.models.reviews import ReviewLog
from app.models.transactions import Transaction
from app.models.users import User
from app.repositories.demo import analyst_source


def listing(db, status, limit, offset, *, analyst_model_id=None):
    assigned = User.__table__.alias("assigned")
    rows = select(Prediction, Transaction.amount, Transaction.created_at, ModelVersion.name,
                  ModelVersion.version, assigned.c.username).join(Transaction).join(ModelVersion).outerjoin(
                      assigned, assigned.c.id == Prediction.assigned_to
                  ).where(analyst_source(), Prediction.system_decision == Decision.REVIEW)
    if analyst_model_id is not None:
        rows = rows.where(Prediction.model_version_id == analyst_model_id)
    if status is not None:
        rows = rows.where(Prediction.review_status == status)
    rows = rows.order_by(Prediction.review_benefit.desc().nulls_last(), Prediction.predicted_at, Prediction.id)
    return db.execute(rows.limit(limit).offset(offset))


def history(db, transaction_id, prediction_id, decision, limit, offset, completed_only=False):
    query = select(ReviewLog, Prediction, User.username).join(
        Prediction, Prediction.id == ReviewLog.prediction_id
    ).join(User, User.id == ReviewLog.analyst_id).where(analyst_source())
    if transaction_id is not None:
        query = query.where(Prediction.transaction_id == transaction_id)
    if prediction_id is not None:
        query = query.where(ReviewLog.prediction_id == prediction_id)
    if decision is not None:
        query = query.where(ReviewLog.analyst_decision == decision)
    if completed_only:
        query = query.where(ReviewLog.to_status == "RESOLVED")
    return db.execute(query.order_by(ReviewLog.id.desc()).offset(offset).limit(limit))


def lock_prediction(db, prediction_id):
    return db.scalar(select(Prediction).where(Prediction.id == prediction_id).with_for_update())
