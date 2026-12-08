from sqlalchemy import select, update

from app.models.registry import ModelVersion
from app.repositories.records import list_records


def listing(db, limit, offset):
    return list_records(db, ModelVersion, limit, offset)


def active_models(db):
    return db.scalars(select(ModelVersion).where(ModelVersion.is_active.is_(True)).order_by(ModelVersion.id)).all()


def default_models(db):
    return db.scalars(select(ModelVersion).where(ModelVersion.is_active.is_(True)).limit(2)).all()


def by_version(db, kind, version):
    return db.scalar(select(ModelVersion).where(ModelVersion.name == kind, ModelVersion.version == version))


def deactivate_older(db, row):
    db.execute(update(ModelVersion).where(
        ModelVersion.name == row.name, ModelVersion.id != row.id, ModelVersion.is_active.is_(True)
    ).values(is_active=False))
