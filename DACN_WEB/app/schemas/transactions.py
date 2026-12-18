from datetime import datetime

from pydantic import Field, FiniteFloat, field_validator

from app.models.predictions import Decision, ReviewStatus
from app.schemas.base import Input, Output


class TransactionIn(Input):
    source_type: str = Field(min_length=1, max_length=40, pattern=r"^[A-Za-z0-9_-]+$")
    source_reference: str | None = Field(default=None, max_length=250, pattern=r"^[^\x00]*$")
    amount: FiniteFloat = Field(strict=True, ge=0)
    features_json: dict[str, FiniteFloat | str] = Field(max_length=600)
    ground_truth_class: int | None = Field(default=None, strict=True, ge=0, le=1)
    source_transaction_time: FiniteFloat | None = Field(default=None, strict=True, ge=0)

    @field_validator("features_json", mode="before")
    @classmethod
    def validate_features(cls, features):
        if isinstance(features, dict):
            for key, value in features.items():
                if (not key or len(key) > 100 or chr(0) in key
                        or key.casefold() in {"isfraud", "transactionamt", "transactiondt", "transactionid"}):
                    raise ValueError("Tên cột không hợp lệ hoặc đã có trường riêng.")
                if isinstance(value, bool) or not isinstance(value, (float, int, str)) or (
                        isinstance(value, str) and (len(value) > 200 or chr(0) in value)):
                    raise ValueError("Giá trị phải là số hoặc chuỗi ngắn.")
        return features


class TransactionOut(Output):
    id: int
    source_type: str
    source_reference: str | None
    amount: float
    features_json: dict[str, float | str]
    source_transaction_time: float | None
    created_at: datetime
    dataset_key: str | None = None
    dataset_name: str | None = None
    source_row: int | None = None
    evaluation_only: bool = False
    latest_decision: Decision | None = None
    latest_review_status: ReviewStatus | None = None


class AdminTransactionOut(TransactionOut):
    ground_truth_class: int | None
