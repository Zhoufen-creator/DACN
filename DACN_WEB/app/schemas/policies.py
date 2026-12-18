from datetime import datetime

from pydantic import Field, FiniteFloat

from app.models.policies import PolicyMethod
from app.schemas.base import Input, Output


class PolicyOut(Output):
    id: int
    name: str
    version: int
    decision_method: PolicyMethod
    is_simulation_assumption: bool
    review_cost: float | None
    false_block_cost: float | None
    block_margin: float | None
    block_churn: float | None
    block_s_bar: float | None
    detect_rate: float | None
    max_review_limit: int | None
    is_active: bool
    updated_by: int
    created_at: datetime
    updated_at: datetime


class PolicyInput(Input):
    name: str = Field(min_length=1, max_length=100, pattern=r"^[^\x00]+$")
    review_cost: FiniteFloat = Field(ge=0)
    false_block_cost: FiniteFloat = Field(ge=0)
    detect_rate: FiniteFloat = Field(ge=0, le=1)
    max_review_limit: int | None = Field(default=None, ge=0, le=10000)


class PolicyActivation(Input):
    model_version_id: int = Field(ge=1, le=2_147_483_647)
