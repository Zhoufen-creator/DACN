from enum import StrEnum

from sqlalchemy import CheckConstraint, Enum, Float, ForeignKey, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, Timestamped


class PolicyMethod(StrEnum):
    ARTIFACT_THRESHOLD = "ARTIFACT_THRESHOLD"
    EXPECTED_COST = "EXPECTED_COST"


class PolicyConfig(Timestamped, Base):
    __tablename__ = "policy_configs"
    __table_args__ = (
        UniqueConstraint("name", "version"),
        CheckConstraint("version > 0", name="policy_version_positive"),
        CheckConstraint("review_cost >= 0 AND review_cost < 'Infinity'::float8", name="policy_review_cost"),
        CheckConstraint("false_block_cost >= 0 AND false_block_cost < 'Infinity'::float8", name="policy_block_cost"),
        CheckConstraint("detect_rate BETWEEN 0 AND 1", name="policy_detect_rate"),
        CheckConstraint("max_review_limit >= 0", name="policy_review_limit"),
        CheckConstraint(
            "(decision_method = 'ARTIFACT_THRESHOLD' AND review_cost IS NULL AND "
            "false_block_cost IS NULL AND detect_rate IS NULL AND max_review_limit IS NULL) OR "
            "(decision_method = 'EXPECTED_COST' AND review_cost IS NOT NULL AND "
            "false_block_cost IS NOT NULL AND detect_rate IS NOT NULL)",
            name="policy_method_parameters",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100))
    version: Mapped[int]
    decision_method: Mapped[PolicyMethod] = mapped_column(
        Enum(PolicyMethod, name="policy_method", native_enum=False, create_constraint=True)
    )
    is_simulation_assumption: Mapped[bool]
    review_cost: Mapped[float | None] = mapped_column(Float)
    false_block_cost: Mapped[float | None] = mapped_column(Float)
    detect_rate: Mapped[float | None] = mapped_column(Float)
    max_review_limit: Mapped[int | None]
    is_active: Mapped[bool]
    updated_by: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
