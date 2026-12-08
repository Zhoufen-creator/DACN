from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.core.errors import AppError


def get_record(db: Session, model, record_id: int):
    record = find(db, model, record_id)
    if record is None:
        raise AppError(404, "not_found", "Không tìm thấy bản ghi.")
    return record


def list_records(db: Session, model, limit: int, offset: int):
    return db.scalars(select(model).order_by(model.id.desc()).limit(limit).offset(offset)).all()


def find(db: Session, model, record_id: int):
    return db.get(model, record_id)


def add(db, record, *, flush=False):
    db.add(record)
    if flush:
        db.flush()


def lock_scope(db, key: int):
    db.execute(text("SELECT pg_advisory_xact_lock(:key)"), {"key": key})
