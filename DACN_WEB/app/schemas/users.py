from pydantic import Field, field_validator

from app.models.users import Role
from app.schemas.auth import Login
from app.schemas.base import Input, Output


class AnalystIn(Login):
    full_name: str = Field(min_length=1, max_length=160, pattern=r"^[^\x00]*$")
    password: str = Field(min_length=12, max_length=256, json_schema_extra={"format": "password"})

    @field_validator("full_name", mode="before")
    @classmethod
    def strip_full_name(cls, value):
        return value.strip() if isinstance(value, str) else value


class UserOut(Output):
    id: int
    username: str
    full_name: str
    role: Role
    is_active: bool


class AccountCreate(AnalystIn):
    role: Role = Role.ANALYST


class AccountUpdate(Input):
    full_name: str | None = Field(default=None, min_length=1, max_length=160, pattern=r"^[^\x00]*$")
    role: Role | None = None
    is_active: bool | None = None


class ResetPassword(Input):
    password: str = Field(min_length=12, max_length=256, json_schema_extra={"format": "password"})
    model_config = {"extra": "forbid"}
