from sqlalchemy import Boolean, CheckConstraint, Float, String, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, CreatedAt


class Transaction(CreatedAt, Base):
    __tablename__ = "transactions"
    __table_args__ = (
        CheckConstraint("amount >= 0 AND amount < 'Infinity'::float8", name="transaction_amount"),
        CheckConstraint("ground_truth_class IN (0, 1)", name="transaction_ground_truth"),
        UniqueConstraint("dataset_key", "source_row"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    source_type: Mapped[str] = mapped_column(String(40), index=True)
    source_reference: Mapped[str | None] = mapped_column(String(250))
    amount: Mapped[float] = mapped_column(Float)
    features_json: Mapped[dict[str, float]] = mapped_column(JSONB)
    ground_truth_class: Mapped[int | None]
    source_transaction_time: Mapped[float | None] = mapped_column(Float)
    dataset_key: Mapped[str | None] = mapped_column(String(64), index=True)
    dataset_name: Mapped[str | None] = mapped_column(String(120))
    source_row: Mapped[int | None]
    evaluation_only: Mapped[bool] = mapped_column(Boolean, server_default="false")
