from datetime import datetime, timedelta, timezone

from app.models.predictions import Decision, ReviewStatus
from app.models.users import Role
from app.repositories import dashboard, registry
from app.services.registry import model_state, primary_model


def overview(db, days, user):
    now = datetime.now(timezone.utc)
    since = now.replace(hour=0, minute=0, second=0, microsecond=0) - timedelta(days=days - 1)
    is_admin = user.role == Role.ADMIN
    primary = primary_model(db) if not is_admin else None
    model_id = None if is_admin else (primary.id if primary else 0)
    groups, review_counts, prediction_count, timeline, recent, activity = dashboard.snapshot(db, since, model_id)
    counts = {decision: 0 for decision in Decision}
    counts.update({key: count for key, count in groups if key is not None})
    total = sum(count for _, count in groups)
    evaluated = sum(counts.values())

    stages = {status: 0 for status in ReviewStatus if status != ReviewStatus.NOT_REQUIRED}
    stages.update(review_counts)
    calendar = [
        {"day": (since + timedelta(days=idx)).date().isoformat(),
         "count": timeline.get((since + timedelta(days=idx)).replace(tzinfo=None), 0)}
        for idx in range(days)
    ]
    models = registry.active_models(db) if is_admin else []
    states = [{"id": model.id, "name": model.name, "version": model.version,
               "availability": model_state(model)} for model in models]
    return {"since": since, "total": total, "evaluated": evaluated, "unevaluated": total - evaluated,
            "decisions": counts, "review_states": stages, "prediction_count": prediction_count,
            "timeline": calendar, "recent": [dict(row) for row in recent], "models": states,
            "recent_reviews": [dict(row) for row in activity],
            "inference_available": any(item["availability"] == "AVAILABLE" for item in states),
            "backend": "ok", "database": "ok"}
