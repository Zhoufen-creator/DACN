from sqlalchemy import select

from app.models.audit import AuditLog
from app.models.users import User


def listing(db, action, limit, offset):
    query = select(AuditLog, User.username).join(User, User.id == AuditLog.actor_id)
    if action:
        query = query.where(AuditLog.action == action)
    return db.execute(query.order_by(AuditLog.id.desc()).limit(limit).offset(offset))
