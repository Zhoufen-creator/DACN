from sqlalchemy.orm import Session

from app.core.security import require_admin
from app.models.transactions import Transaction
from app.models.users import Role, User
from app.repositories import transactions
from app.repositories.records import add, get_record
from app.schemas.transactions import TransactionIn, TransactionOut
from app.schemas.predictions import analyst_prediction
from app.services.registry import primary_model


def create(db: Session, data: TransactionIn, user: User):
    if "ground_truth_class" in data.model_fields_set:
        require_admin(user)
    row = Transaction(**data.model_dump())
    add(db, row)
    db.commit()
    db.refresh(row)
    return row


def listing(db, limit, offset, q, source, amount_min, amount_max, since, until, status, decision,
            evaluated, include_evaluation, user):
    model_id = None
    if user.role == Role.ANALYST:
        model = primary_model(db)
        model_id = model.id if model else 0
    rows = transactions.listing(db, limit, offset, q, source, amount_min, amount_max, since, until,
                                status, decision, evaluated, include_evaluation, model_id)
    return [
        TransactionOut.model_validate(row).model_copy(
            update={"latest_decision": system, "latest_review_status": state}
        ) for row, system, state in rows
    ]


def datasets(db, limit, offset):
    return transactions.datasets(db, limit, offset)


def evaluation(db, transaction_id):
    return get_record(db, Transaction, transaction_id)


def detail(db, transaction_id, user):
    row = get_record(db, Transaction, transaction_id)
    if row.evaluation_only:
        require_admin(user)
    return row


def history(db, transaction_id, user, limit, offset):
    detail(db, transaction_id, user)
    if user.role == Role.ANALYST:
        model = primary_model(db)
        return [analyst_prediction(row) for row in transactions.prediction_history(db, transaction_id, limit, offset, model.id)] if model else []
    return transactions.prediction_history(db, transaction_id, limit, offset)
