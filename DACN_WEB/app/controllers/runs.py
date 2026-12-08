from fastapi import APIRouter, Query
from fastapi.responses import StreamingResponse

from app.core.database import DB
from app.core.security import CurrentUser, require_admin
from app.schemas.runs import RunInput, RunOut
from app.services import runs


router = APIRouter(prefix="/runs", tags=["Mô phỏng và kiểm thử"])


@router.get("", response_model=list[RunOut])
def listing(db: DB, user: CurrentUser, limit: int = Query(50, ge=1, le=100), offset: int = Query(0, ge=0)):
    require_admin(user)
    return runs.listing(db, limit, offset)


@router.post("", status_code=202, response_model=RunOut)
def create(data: RunInput, db: DB, user: CurrentUser):
    require_admin(user)
    return runs.start(db, user, data)


@router.get("/compare")
def compare(db: DB, user: CurrentUser, ids: list[int] = Query(min_length=2, max_length=5)):
    require_admin(user)
    return runs.compare(db, ids)


@router.get("/{run_id}", response_model=RunOut)
def detail(run_id: int, db: DB, user: CurrentUser):
    require_admin(user)
    return runs.detail(db, run_id)


@router.post("/{run_id}/cancel", response_model=RunOut)
def cancel(run_id: int, db: DB, user: CurrentUser):
    require_admin(user)
    return runs.cancel(db, user, run_id)


@router.get("/{run_id}/results")
def results(run_id: int, db: DB, user: CurrentUser,
            limit: int = Query(50, ge=1, le=100), offset: int = Query(0, ge=0)):
    require_admin(user)
    return runs.results(db, run_id, limit, offset)


@router.get("/{run_id}/export")
def export(run_id: int, db: DB, user: CurrentUser):
    require_admin(user)
    stream = runs.prepare_export(db, run_id)
    return StreamingResponse(stream, media_type="text/csv", headers={
        "Cache-Control": "no-store", "Content-Disposition": f'attachment; filename="run-{run_id}.csv"', 
    })
