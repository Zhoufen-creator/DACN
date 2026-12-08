from datetime import datetime

from pydantic import Field

from app.models.predictions import Decision, ReviewStatus
from app.schemas.base import Input, Output


class Predict(Input):
    transaction_id: int = Field(gt=0, le=2_147_483_647, strict=True)
    model_version_id: int | None = Field(default=None, gt=0, le=2_147_483_647, strict=True)
    policy_id: int | None = Field(default=None, gt=0, le=2_147_483_647, strict=True)


class PredictionOut(Output):
    id: int
    transaction_id: int
    model_version_id: int
    policy_id: int
    test_run_id: int | None
    raw_score: float | None
    predicted_prob: float | None
    calibrated_prob: float | None
    expected_costs_json: dict[str, float] | None
    review_benefit: float | None
    system_decision: Decision | None
    review_status: ReviewStatus
    assigned_to: int | None = None
    predicted_at: datetime


class AnalystPredictionOut(Output):
    id: int
    transaction_id: int
    fraud_probability: float | None
    expected_cost: float | None
    review_benefit: float | None
    system_decision: Decision | None
    review_status: ReviewStatus
    assigned_to: int | None
    predicted_at: datetime


def analyst_prediction(row):
    return AnalystPredictionOut(
        id=row.id, transaction_id=row.transaction_id,
        fraud_probability=row.calibrated_prob if row.calibrated_prob is not None else row.predicted_prob,
        expected_cost=(row.expected_costs_json or {}).get(row.system_decision),
        review_benefit=row.review_benefit, system_decision=row.system_decision, review_status=row.review_status,
        assigned_to=row.assigned_to, predicted_at=row.predicted_at,
    )
