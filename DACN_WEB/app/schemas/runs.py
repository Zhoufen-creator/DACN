from datetime import datetime
from typing import Any, Literal

from pydantic import Field, FiniteFloat

from app.schemas.base import Input, Output


class RunInput(Input):
    name: str = Field(min_length=1, max_length=100, pattern=r"^[^\x00]+$")
    test_type: Literal["BATCH", "REPLAY"]
    dataset_key: str = Field(pattern=r"^[0-9a-f]{64}$")
    model_version_id: int = Field(ge=1, le=2_147_483_647)
    policy_id: int = Field(ge=1, le=2_147_483_647)
    limit: int = Field(default=100, ge=1, le=1_000_000)
    rate: FiniteFloat = Field(default=1, ge=0.1, le=10)
    review_limit: int | None = Field(default=None, ge=0, le=1_000_000)


class RunOut(Output):
    id: int
    name: str
    test_type: str
    dataset_reference: str
    model_version_id: int
    policy_id: int
    configuration_json: dict[str, Any]
    metrics_json: dict[str, Any] | None
    status: str
    started_at: datetime | None
    completed_at: datetime | None
