from sqlalchemy import func, select

from app.models.predictions import Prediction
from app.models.runs import TestRun
from app.models.transactions import Transaction


def _results_query(run_id):
    return select(Prediction, Transaction).join(Transaction, Transaction.id == Prediction.transaction_id).where(
        Prediction.test_run_id == run_id
    ).order_by(Transaction.id)


def result_rows(db, run_id, *, limit=None, offset=0, streaming=False):
    query = _results_query(run_id).limit(limit).offset(offset)
    if streaming:
        query = query.execution_options(yield_per=100)
    return db.execute(query)


def transaction_ids(db, run_id):
    return list(db.scalars(select(Prediction.transaction_id).where(
        Prediction.test_run_id == run_id
    ).order_by(Prediction.transaction_id)))


def lock_run(db, run_id):
    return db.scalar(select(TestRun).where(TestRun.id == run_id).with_for_update())


def next_due(db, statuses, now):
    return db.scalar(select(TestRun).where(TestRun.status.in_(statuses), TestRun.next_step_at <= now)
                     .order_by(TestRun.next_step_at, TestRun.id).limit(1).with_for_update(skip_locked=True))


def next_scheduled_at(db, statuses):
    return db.scalar(select(func.min(TestRun.next_step_at)).where(TestRun.status.in_(statuses)))


def ranked_predictions(db, run_id):
    return db.scalars(select(Prediction).where(Prediction.test_run_id == run_id).order_by(
        Prediction.transaction_id
    )).all()
