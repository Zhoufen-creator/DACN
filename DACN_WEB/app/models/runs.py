from enum import StrEnum

from datetime import datetime
from typing import Any

from sqlalchemy import CheckConstraint, DateTime, Enum, ForeignKey, String, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class TestType(StrEnum):
    REPLAY = "REPLAY"
    BATCH = "BATCH"
    MODEL_COMPARISON = "MODEL_COMPARISON"


class TestStatus(StrEnum):
    PENDING = "PENDING"
    RUNNING = "RUNNING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    CANCELLED = "CANCELLED"


class TestRun(Base):
    __tablename__ = "test_runs"
    __table_args__ = (
        CheckConstraint("completed_at >= started_at", name="test_run_time_order"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100))
    test_type: Mapped[TestType] = mapped_column(Enum(TestType, name="test_type", native_enum=False, create_constraint=True))
    dataset_reference: Mapped[str] = mapped_column(Text)
    model_version_id: Mapped[int] = mapped_column(ForeignKey("model_versions.id"), index=True)
    policy_id: Mapped[int] = mapped_column(ForeignKey("policy_configs.id"), index=True)
    configuration_json: Mapped[dict[str, Any]] = mapped_column(JSONB)
    metrics_json: Mapped[dict[str, Any] | None] = mapped_column(JSONB(none_as_null=True))
    status: Mapped[TestStatus] = mapped_column(Enum(TestStatus, name="test_status", native_enum=False, create_constraint=True))
    created_by: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    next_step_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), index=True)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
