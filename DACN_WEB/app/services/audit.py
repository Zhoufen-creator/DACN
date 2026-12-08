from app.models.audit import AuditLog
from app.repositories import audit
from app.repositories.records import add


def record(db, actor, action, entity, entity_id, **detail):
    add(db, AuditLog(
        actor_id=actor.id, action=action, entity=entity, entity_id=entity_id, detail=detail,
    ))


def listing(db, action, limit, offset):
    return [{"id": row.id, "actor": username, "action": row.action, "entity": row.entity,
             "entity_id": row.entity_id, "detail": row.detail, "created_at": row.created_at}
            for row, username in audit.listing(db, action, limit, offset)]
