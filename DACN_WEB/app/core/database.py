from functools import lru_cache
from typing import Annotated

from fastapi import Depends
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session

from app.core.config import settings


@lru_cache
def engine():
    return create_engine(
        settings().database_url, pool_pre_ping=True, hide_parameters=True, connect_args={"connect_timeout": 5}
    )


def get_session():
    with Session(engine(), expire_on_commit=False) as session:
        yield session


DB = Annotated[Session, Depends(get_session)]


def check_connection():
    with engine().connect() as connection:
        connection.execute(text("SELECT 1"))
