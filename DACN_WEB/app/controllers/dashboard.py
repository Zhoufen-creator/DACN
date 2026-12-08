from fastapi import APIRouter, Query

from app.core.database import DB
from app.core.security import CurrentUser
from app.services.dashboard import overview


router = APIRouter(tags=["Tổng quan"])


@router.get("/dashboard")
def dashboard(db: DB, user: CurrentUser, days: int = Query(30, ge=1, le=365)):
    return overview(db, days, user)
