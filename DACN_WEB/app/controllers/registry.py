from fastapi import APIRouter, Query

from app.core.database import DB
from app.core.security import CurrentUser, require_admin
from app.schemas.registry import ModelOut
from app.services import registry


router = APIRouter(prefix="/manage", tags=["Quản trị"])


@router.get("/models")
def models(db: DB, user: CurrentUser, limit: int = Query(50, ge=1, le=100), offset: int = Query(0, ge=0)):
    require_admin(user)
    return registry.management_listing(db, limit, offset)


@router.get("/models/approved")
def approved(user: CurrentUser):
    require_admin(user)
    return registry.approved()


@router.post("/models/register/{kind}", status_code=201, response_model=ModelOut)
def register_model(kind: str, db: DB, user: CurrentUser):
    require_admin(user)
    return registry.register_approved(db, kind, user)


@router.post("/models/{model_id}/activate", response_model=ModelOut)
def activate_model(model_id: int, db: DB, user: CurrentUser):
    require_admin(user)
    return registry.activate(db, model_id, user)
