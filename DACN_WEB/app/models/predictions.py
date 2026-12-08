from enum import StrEnum

from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, Enum, Float, ForeignKey, Index, UniqueConstraint, func, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class Decision(StrEnum):
    APPROVE = "APPROVE"
    REVIEW = "REVIEW"
    RECOMMEND_BLOCK = "RECOMMEND_BLOCK"


class ReviewStatus(StrEnum):
    NOT_REQUIRED = "NOT_REQUIRED"
    PENDING_REVIEW = "PENDING_REVIEW"
    IN_PROGRESS = "IN_PROGRESS"
    RESOLVED = "RESOLVED"
    ESCALATED = "ESCALATED"


class Prediction(Base):
    __tablename__ = "predictions"
    __table_args__ = (
        CheckConstraint("predicted_prob BETWEEN 0 AND 1", name="prediction_probability"),
        CheckConstraint("calibrated_prob BETWEEN 0 AND 1", name="prediction_calibrated_probability"),
        Index("ix_predictions_transaction_history", "transaction_id", "predicted_at"),
        Index(
            "ix_predictions_operational_latest", "transaction_id", text("predicted_at DESC"), text("id DESC"),
            postgresql_include=["system_decision", "review_status"],
            postgresql_where=text("test_run_id IS NULL"),
        ),
        Index(
            "ix_predictions_review_priority", "review_status", text("review_benefit DESC NULLS LAST"),
            "predicted_at", "id", postgresql_where=text("test_run_id IS NULL AND system_decision = 'REVIEW'"),
        ),
        UniqueConstraint("test_run_id", "transaction_id"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    transaction_id: Mapped[int] = mapped_column(ForeignKey("transactions.id"))
    model_version_id: Mapped[int] = mapped_column(ForeignKey("model_versions.id"), index=True)
    policy_id: Mapped[int] = mapped_column(ForeignKey("policy_configs.id"), index=True)
    test_run_id: Mapped[int | None] = mapped_column(ForeignKey("test_runs.id"), index=True)
    raw_score: Mapped[float | None] = mapped_column(Float)
    predicted_prob: Mapped[float | None] = mapped_column(Float)
    calibrated_prob: Mapped[float | None] = mapped_column(Float)
    expected_costs_json: Mapped[dict[str, float] | None] = mapped_column(JSONB(none_as_null=True))
    review_benefit: Mapped[float | None] = mapped_column(Float)
    system_decision: Mapped[Decision | None] = mapped_column(
        Enum(Decision, name="system_decision", native_enum=False, create_constraint=True)
    )
    review_status: Mapped[ReviewStatus] = mapped_column(
        Enum(ReviewStatus, name="review_status", native_enum=False, create_constraint=True)
    )
    assigned_to: Mapped[int | None] = mapped_column(ForeignKey("users.id"), index=True)
    predicted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
