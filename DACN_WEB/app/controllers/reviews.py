from fastapi import APIRouter, Query

from app.core.database import DB
from app.core.security import CurrentUser
from app.models.predictions import ReviewStatus
from app.models.reviews import AnalystDecision
from app.models.users import Role
from app.schemas.predictions import AnalystPredictionOut, PredictionOut, analyst_prediction
from app.schemas.reviews import ReviewInput
from app.services import reviews


router = APIRouter(prefix="/reviews", tags=["Kiểm tra giao dịch"])


@router.get("")
def listing(db: DB, user: CurrentUser, status: ReviewStatus | None = None,
            limit: int = Query(50, ge=1, le=100), offset: int = Query(0, ge=0)):
    return reviews.listing(db, user, status, limit, offset)


@router.get("/feed")
def feed(db: DB, user: CurrentUser, limit: int = Query(25, ge=1, le=100), offset: int = Query(0, ge=0)):
    return reviews.feed(db, limit, offset)


@router.get("/history")
def history(db: DB, user: CurrentUser, transaction_id: int | None = None,
            prediction_id: int | None = None, decision: AnalystDecision | None = None,
            limit: int = Query(50, ge=1, le=100), offset: int = Query(0, ge=0), completed_only: bool = False):
    return reviews.history(db, user, transaction_id, prediction_id, decision, limit, offset, completed_only)


@router.post("/{prediction_id}/claim", response_model=PredictionOut | AnalystPredictionOut)
def claim(prediction_id: int, db: DB, user: CurrentUser):
    row = reviews.change(db, prediction_id, user)
    return analyst_prediction(row) if user.role == Role.ANALYST else row


@router.post("/{prediction_id}/decision", response_model=PredictionOut | AnalystPredictionOut)
def decision(prediction_id: int, data: ReviewInput, db: DB, user: CurrentUser):
    row = reviews.change(db, prediction_id, user, data.decision, data.note)
    return analyst_prediction(row) if user.role == Role.ANALYST else row
