from sqlalchemy import func, or_, select, true
from sqlalchemy.dialects.postgresql import insert

from app.models.predictions import Prediction
from app.models.transactions import Transaction


def latest_prediction(model_id=None):
    query = (
        select(Prediction.system_decision, Prediction.review_status)
        .where(Prediction.transaction_id == Transaction.id, Prediction.test_run_id.is_(None))
    )
    if model_id is not None:
        query = query.where(Prediction.model_version_id == model_id)
    return query.order_by(Prediction.predicted_at.desc(), Prediction.id.desc()).correlate(Transaction).limit(1).lateral()


def listing(db, limit, offset, q, source, amount_min, amount_max, since, until, status, decision,
            evaluated, include_evaluation, model_id=None):
    latest = latest_prediction(model_id)
    query = select(Transaction, latest.c.system_decision, latest.c.review_status).outerjoin(latest, true())
    if not include_evaluation:
        query = query.where(Transaction.evaluation_only.is_(False))
    if q:
        match = Transaction.source_reference.icontains(q, autoescape=True)
        if q.isascii() and q.isdigit() and len(q) <= 10 and int(q) <= 2_147_483_647:
            match = or_(match, Transaction.id == int(q))
        query = query.where(match)
    for field, value in ((Transaction.source_type, source), (latest.c.review_status, status),
                         (latest.c.system_decision, decision)):
        if value is not None:
            query = query.where(field == value)
    for condition in (
        Transaction.amount >= amount_min if amount_min is not None else None,
        Transaction.amount <= amount_max if amount_max is not None else None,
        Transaction.created_at >= since if since is not None else None,
        Transaction.created_at <= until if until is not None else None,
    ):
        if condition is not None:
            query = query.where(condition)
    if evaluated is not None:
        query = query.where(latest.c.review_status.is_not(None) if evaluated else latest.c.review_status.is_(None))
    return db.execute(query.order_by(Transaction.id.desc()).limit(limit).offset(offset))


def datasets(db, limit, offset):
    query = select(
        Transaction.dataset_key, Transaction.dataset_name, Transaction.evaluation_only,
        func.count().label("row_count"), func.min(Transaction.created_at).label("imported_at")
    ).where(Transaction.dataset_key.is_not(None)).group_by(
        Transaction.dataset_key, Transaction.dataset_name, Transaction.evaluation_only
    ).order_by(func.min(Transaction.created_at).desc(), Transaction.dataset_key)
    return [dict(row) for row in db.execute(query.limit(limit).offset(offset)).mappings()]


def prediction_history(db, transaction_id, limit, offset, model_id=None):
    query = select(Prediction).where(
        Prediction.transaction_id == transaction_id, Prediction.test_run_id.is_(None)
    )
    if model_id is not None:
        query = query.where(Prediction.model_version_id == model_id)
    return db.scalars(query.order_by(Prediction.predicted_at.desc(), Prediction.id.desc()).limit(limit).offset(offset)).all()


def insert_rows(db, rows):
    table = Transaction.__table__
    query = insert(table).on_conflict_do_nothing(
        index_elements=["dataset_key", "source_row"]
    ).returning(table.c.id)
    return len(db.execute(query, rows).all())


def dataset_bounds(db, key):
    return db.execute(select(func.count(), func.max(Transaction.id)).where(Transaction.dataset_key == key)).one()


def dataset_chunk(db, key, cursor, upper_id, size):
    return db.scalars(select(Transaction).where(
        Transaction.dataset_key == key, Transaction.id > cursor, Transaction.id <= upper_id,
    ).order_by(Transaction.id).limit(size)).all()
