from fastapi import APIRouter, Query

from app.core.database import DB
from app.core.security import CurrentUser, require_admin
from app.services import audit as audit_service


router = APIRouter(prefix="/manage", tags=["Quản trị"])


@router.get("/audit")
def audit(db: DB, user: CurrentUser, action: str | None = None,
          limit: int = Query(50, ge=1, le=100), offset: int = Query(0, ge=0)):
    require_admin(user)
    return audit_service.listing(db, action, limit, offset)
