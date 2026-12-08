from pydantic import Field

from app.models.reviews import AnalystDecision
from app.schemas.base import Input


class ReviewInput(Input):
    decision: AnalystDecision
    note: str = Field(min_length=1, max_length=2000, pattern=r"^[^\x00]*$")
