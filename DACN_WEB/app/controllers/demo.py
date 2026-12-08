from uuid import UUID

from fastapi import APIRouter, Query

from app.core.database import DB
from app.core.security import CurrentUser, require_admin
from app.repositories import demo as repository
from app.schemas.demo import DemoRun, QuickConfig, ReplayControl, WhatIf
from app.services import demo


router = APIRouter(prefix="/demo", tags=["Trình bày nghiên cứu"])


@router.get("/research")
def research(user: CurrentUser):
    require_admin(user)
    return demo.research_status()


@router.get("/config")
def config(db: DB, user: CurrentUser):
    require_admin(user)
    return demo.settings_view(db)


@router.put("/config")
def update(data: QuickConfig, db: DB, user: CurrentUser):
    require_admin(user)
    return demo.update_settings(db, user, data)


@router.get("/test-transactions")
def test_transactions(user: CurrentUser, limit: int = Query(25, ge=1, le=100), offset: int = Query(0, ge=0)):
    require_admin(user)
    return demo.test_rows(offset, limit)


@router.post("/what-if")
def what_if(data: WhatIf, db: DB, user: CurrentUser):
    require_admin(user)
    return demo.what_if(db, data)


@router.get("/groups")
def groups(db: DB, user: CurrentUser, limit: int = Query(25, ge=1, le=100), offset: int = Query(0, ge=0)):
    require_admin(user)
    return repository.groups(db, limit, offset)


@router.post("/groups", status_code=202)
def start(data: DemoRun, db: DB, user: CurrentUser):
    require_admin(user)
    return demo.start(db, user, data)


@router.get("/groups/{group_id}")
def group(group_id: UUID, db: DB, user: CurrentUser, reveal: bool = False):
    require_admin(user)
    return demo.group(db, group_id, reveal)


@router.get("/groups/{group_id}/results")
def results(group_id: UUID, db: DB, user: CurrentUser, reveal: bool = False, differences: bool = False, newest: bool = False,
            limit: int = Query(25, ge=1, le=100), offset: int = Query(0, ge=0)):
    require_admin(user)
    return demo.results(db, group_id, limit, offset, reveal, differences, newest)


@router.post("/groups/{group_id}/control")
def control(group_id: UUID, data: ReplayControl, db: DB, user: CurrentUser):
    require_admin(user)
    return demo.control(db, group_id, data, user)
