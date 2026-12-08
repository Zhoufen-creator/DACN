from enum import StrEnum

from datetime import datetime

from sqlalchemy import DateTime, Enum, ForeignKey, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class AnalystDecision(StrEnum):
    CONFIRM_FRAUD = "CONFIRM_FRAUD"
    APPROVE_LEGIT = "APPROVE_LEGIT"
    ESCALATE = "ESCALATE"


class ReviewLog(Base):
    __tablename__ = "review_logs"

    id: Mapped[int] = mapped_column(primary_key=True)
    prediction_id: Mapped[int] = mapped_column(ForeignKey("predictions.id"), index=True)
    analyst_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    event: Mapped[str] = mapped_column(String(20), server_default="DECISION")
    from_status: Mapped[str | None] = mapped_column(String(24))
    to_status: Mapped[str | None] = mapped_column(String(24))
    analyst_decision: Mapped[AnalystDecision | None] = mapped_column(
        Enum(AnalystDecision, name="analyst_decision", native_enum=False, create_constraint=True)
    )
    note: Mapped[str | None] = mapped_column(Text)
    reviewed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
