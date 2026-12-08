from sqlalchemy import CheckConstraint, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class DemoConfig(Base):
    __tablename__ = "demo_config"
    __table_args__ = (
        CheckConstraint("id = 1", name="demo_singleton"),
        CheckConstraint("scenario IN ('A', 'B', 'C')", name="demo_cost_scenario"),
        CheckConstraint("review_limit >= 0", name="demo_review_limit"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=False)
    primary_model_id: Mapped[int | None] = mapped_column(ForeignKey("model_versions.id"))
    scenario: Mapped[str] = mapped_column(String(1), server_default="B")
    review_limit: Mapped[int | None] = mapped_column(server_default="100")
