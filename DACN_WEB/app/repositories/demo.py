from sqlalchemy import distinct, exists, func, or_, select

from app.models.demo import DemoConfig
from app.models.policies import PolicyConfig
from app.models.predictions import Prediction
from app.models.runs import TestRun, TestType
from app.models.transactions import Transaction


def config(db, *, lock=False):
    return db.get(DemoConfig, 1, with_for_update=lock)


def policy(db, name):
    return db.scalar(select(PolicyConfig).where(PolicyConfig.name == name, PolicyConfig.version == 1))


def analyst_source():
    return or_(Prediction.test_run_id.is_(None), exists(select(TestRun.id).where(
        TestRun.id == Prediction.test_run_id, TestRun.test_type == TestType.REPLAY,
        TestRun.configuration_json["analyst_replay"].as_boolean().is_(True),
    )))


def feed(db, model_id, limit, offset):
    return db.execute(select(Prediction, Transaction).join(Transaction).where(
        Prediction.model_version_id == model_id, Prediction.test_run_id.is_not(None),
        analyst_source(), Prediction.system_decision.is_not(None),
    ).order_by(Prediction.id.desc()).limit(limit).offset(offset))


def groups(db, limit, offset):
    group = TestRun.configuration_json["group_id"].as_string()
    latest = select(group.label("group_id"), TestRun.id, TestRun.name, TestRun.test_type).where(
        group.is_not(None)
    ).distinct(group).order_by(group, TestRun.id.desc()).subquery()
    return db.execute(select(latest).order_by(latest.c.id.desc()).limit(limit).offset(offset)).mappings().all()


def group_runs(db, group_id, *, lock=False):
    query = select(TestRun).where(TestRun.configuration_json["group_id"].as_string() == group_id).order_by(TestRun.id)
    return db.scalars(query.with_for_update() if lock else query).all()


def results(db, run_ids, limit, offset, differences, newest):
    ids = select(Prediction.transaction_id).where(Prediction.test_run_id.in_(run_ids))
    if differences:
        ids = ids.group_by(Prediction.transaction_id).having(func.count(distinct(Prediction.system_decision)) > 1)
    else:
        ids = ids.distinct()
    order = Prediction.transaction_id.desc() if newest else Prediction.transaction_id
    ids = ids.order_by(order).limit(limit).offset(offset)
    return db.execute(select(Prediction, Transaction).join(Transaction).where(
        Prediction.test_run_id.in_(run_ids), Prediction.transaction_id.in_(ids),
    ).order_by(order, Prediction.test_run_id))
