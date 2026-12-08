from typing import Annotated

from fastapi import APIRouter, Path

from app.core.database import DB
from app.models.users import Role
from app.schemas.predictions import AnalystPredictionOut, Predict, PredictionOut, analyst_prediction
from app.core.security import CurrentUser
from app.services import predictions

router = APIRouter(tags=["Đánh giá rủi ro"])


@router.post("/predict", status_code=201, response_model=PredictionOut | AnalystPredictionOut)
def create(data: Predict, db: DB, user: CurrentUser):
    row = predictions.predict(db, data, user)
    return analyst_prediction(row) if user.role == Role.ANALYST else row


@router.get("/predictions/{prediction_id}", response_model=PredictionOut | AnalystPredictionOut)
def detail(
    prediction_id: Annotated[int, Path(ge=1, le=2_147_483_647)], db: DB, user: CurrentUser,
):
    row = predictions.detail(db, prediction_id, user)
    return analyst_prediction(row) if user.role == Role.ANALYST else row
