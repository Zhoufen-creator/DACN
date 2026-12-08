from pydantic import BaseModel, ConfigDict, Field

from app.schemas.base import Input


class Login(Input):
    username: str = Field(pattern=r"^[a-zA-Z0-9_.-]{3,64}$")
    password: str = Field(min_length=1, max_length=256, json_schema_extra={"format": "password"})
    model_config = ConfigDict(extra="forbid")


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"
