from sqlalchemy import func, select, update
from sqlalchemy.dialects.postgresql import insert

from app.models.policies import PolicyConfig, PolicyMethod
from app.repositories.records import list_records


def listing(db, limit, offset):
    return list_records(db, PolicyConfig, limit, offset)


def next_version(db, name):
    return (db.scalar(select(func.max(PolicyConfig.version)).where(PolicyConfig.name == name)) or 0) + 1


def insert_default(db, **values):
    statement = insert(PolicyConfig).values(**values)
    db.execute(statement.on_conflict_do_nothing(index_elements=["name", "version"]))


def deactivate_older(db, row):
    db.execute(update(PolicyConfig).where(
        PolicyConfig.name == row.name, PolicyConfig.id != row.id, PolicyConfig.is_active.is_(True)
    ).values(is_active=False))


def default_thresholds(db):
    return db.scalars(select(PolicyConfig).where(
        PolicyConfig.decision_method == PolicyMethod.ARTIFACT_THRESHOLD, PolicyConfig.is_active.is_(True)
    ).limit(2)).all()
