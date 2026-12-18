from typing import Literal

from pydantic import Field, FiniteFloat

from app.schemas.base import Input


Scenario = Literal["Thấp", "Vừa", "Cao"]


class QuickConfig(Input):
    primary_model_id: int | None = Field(default=None, ge=1, le=2_147_483_647)
    scenario: Scenario
    review_limit: int | None = Field(default=None, ge=0, le=1_000_000)


class DemoRun(Input):
    test_type: Literal["REPLAY", "BATCH"]
    dataset_key: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")
    model_ids: list[int] | None = Field(default=None, min_length=1, max_length=20)
    limit: int | None = Field(default=None, ge=1, le=1_000_000)
    rate: FiniteFloat = Field(default=5, ge=0.1, le=10)


class ReplayControl(Input):
    action: Literal["pause", "resume", "stop", "speed"]
    rate: FiniteFloat | None = Field(default=None, ge=0.1, le=10)


class WhatIf(Input):
    test_row: int = Field(ge=1, le=1_000_000)
    amount: FiniteFloat | None = Field(default=None, ge=0)
    scenario: Scenario
