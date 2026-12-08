from fastapi import APIRouter, Response

from app.core.database import DB
from app.schemas.auth import Login, Token
from app.schemas.users import UserOut
from app.core.security import CurrentUser
from app.services import auth

router = APIRouter(prefix="/auth", tags=["Tài khoản"])


@router.post("/login", response_model=Token)
def login(data: Login, response: Response, db: DB):
    token = auth.login(db, data.username, data.password)
    response.headers["Cache-Control"] = "no-store"
    return token


@router.get("/me", response_model=UserOut)
def me(user: CurrentUser):
    return user
