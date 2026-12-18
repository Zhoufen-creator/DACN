from datetime import datetime
from hashlib import sha256
from tempfile import SpooledTemporaryFile
from typing import Annotated

from fastapi import APIRouter, Path, Query, Request, Response
from starlette.concurrency import run_in_threadpool

from app.core.database import DB
from app.core.errors import AppError
from app.core.security import CurrentUser, require_admin
from app.models.predictions import Decision, ReviewStatus
from app.schemas.predictions import AnalystPredictionOut, PredictionOut
from app.schemas.transactions import AdminTransactionOut, TransactionIn, TransactionOut
from app.services import transactions
from app.services.imports import MAX_BYTES, import_csv


router = APIRouter(prefix="/transactions", tags=["Giao dịch"])
TxId = Annotated[int, Path(ge=1, le=2_147_483_647)]


@router.post("", status_code=201, response_model=TransactionOut)
def create(data: TransactionIn, response: Response, db: DB, user: CurrentUser):
    response.headers["Cache-Control"] = "private, no-store"
    return transactions.create(db, data, user)


@router.get("", response_model=list[TransactionOut])
def list_transactions(
    response: Response, db: DB, user: CurrentUser,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    offset: Annotated[int, Query(ge=0, le=2_147_483_647)] = 0,
    q: Annotated[str, Query(max_length=120)] = "",
    source: Annotated[str | None, Query(max_length=40)] = None,
    amount_min: Annotated[float | None, Query(ge=0, allow_inf_nan=False)] = None,
    amount_max: Annotated[float | None, Query(ge=0, allow_inf_nan=False)] = None,
    since: datetime | None = None, until: datetime | None = None,
    status: ReviewStatus | None = None, decision: Decision | None = None,
    evaluated: bool | None = None, include_evaluation: bool = False,
):
    response.headers["Cache-Control"] = "private, no-store"
    if include_evaluation:
        require_admin(user)
    return transactions.listing(db, limit, offset, q, source, amount_min, amount_max, since, until,
                                status, decision, evaluated, include_evaluation, user)


@router.get("/datasets")
def datasets(db: DB, user: CurrentUser, limit: int = Query(50, ge=1, le=100), offset: int = Query(0, ge=0)):
    require_admin(user)
    return transactions.datasets(db, limit, offset)


@router.post("/csv", openapi_extra={"requestBody": {"required": True, "content": {
    "text/csv": {"schema": {"type": "string", "format": "binary"}}
}}})
async def upload_csv(
    request: Request, db: DB, user: CurrentUser,
    name: Annotated[str, Query(min_length=1, max_length=120, pattern=r"^[^\x00]+$")],
    model_version_id: Annotated[int | None, Query(ge=1, le=2_147_483_647)] = None,
    evaluation_only: bool = True, validate_only: bool = False,
):
    require_admin(user)
    if request.headers.get("content-type", "").partition(";")[0].strip().lower() != "text/csv":
        raise AppError(415, "csv_type", "Gửi tệp với Content-Type: text/csv.")
    if not name.strip():
        raise AppError(422, "csv_name", "Tên nguồn dữ liệu trống.")
    size = request.headers.get("content-length", "")
    if size.isascii() and size.isdigit() and (len(size) > 20 or int(size) > MAX_BYTES):
        raise AppError(413, "csv_size", "Kích thước CSV tối đa là 256 MiB.")
    total = 0
    digest = sha256()
    with SpooledTemporaryFile(max_size=1024 * 1024) as spool:
        async for chunk in request.stream():
            total += len(chunk)
            if total > MAX_BYTES:
                raise AppError(413, "csv_size", "Kích thước CSV tối đa là 256 MiB.")
            digest.update(chunk)
            spool.write(chunk)
        spool.seek(0)
        return await run_in_threadpool(
            import_csv, db, spool, name.strip(), digest.hexdigest(), model_version_id, evaluation_only, validate_only
        )


@router.get("/{transaction_id}/evaluation", response_model=AdminTransactionOut)
def evaluation(transaction_id: TxId, response: Response, db: DB, user: CurrentUser):
    require_admin(user)
    response.headers["Cache-Control"] = "private, no-store"
    return transactions.evaluation(db, transaction_id)


@router.get("/{transaction_id}/predictions", response_model=list[PredictionOut | AnalystPredictionOut])
def history(transaction_id: TxId, db: DB, user: CurrentUser,
            limit: int = Query(50, ge=1, le=100), offset: int = Query(0, ge=0)):
    return transactions.history(db, transaction_id, user, limit, offset)


@router.get("/{transaction_id}", response_model=TransactionOut)
def detail(transaction_id: TxId, response: Response, db: DB, user: CurrentUser):
    response.headers["Cache-Control"] = "private, no-store"
    return transactions.detail(db, transaction_id, user)
