from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.schemas.base import Output


class ModelOut(Output):
    id: int
    name: str
    version: str
    feature_schema_json: list[str]
    supports_shap: bool
    eval_metrics_json: dict[str, Any] | None
    is_active: bool
    created_at: datetime


class Evaluation(BaseModel):
    model_config = ConfigDict(extra="forbid")
    source: str = Field(min_length=1, max_length=250, pattern=r"^[^\x00]+$")
    metrics: dict[str, Any] = Field(min_length=1)


class Artifact(BaseModel):
    model_config = ConfigDict(extra="forbid")

    version: str = Field(min_length=1, max_length=100, pattern=r"^[^\x00]+$")
    sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    calibrator_sha256: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")
    platt_report_sha256: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")
    time_split_dataset_sha256: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")
    libraries: dict[str, str] = Field(default_factory=dict, max_length=4)
    evaluation: Evaluation | None = None

    @model_validator(mode="after")
    def one_calibration_source(self):
        if self.calibrator_sha256 and self.platt_report_sha256:
            raise ValueError("Chọn một nguồn Platt cho mỗi mô hình.")
        return self
