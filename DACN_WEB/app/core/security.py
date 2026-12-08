from datetime import datetime, timedelta, timezone
from typing import Annotated

import jwt
from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pwdlib import PasswordHash

from app.core.config import settings
from app.core.database import DB
from app.core.errors import AppError
from app.models.users import Role, User
from app.repositories import users


passwords = PasswordHash.recommended()
bearer = HTTPBearer(auto_error=False)


def token_issuer() -> str:
    return "dacn-web-demo" if settings().demo_enabled else "dacn-web"


def can_authenticate(user: User | None) -> bool:
    return user is not None and user.is_active and (not user.is_demo or settings().demo_enabled)


def issue_token(user: User) -> str:
    now = datetime.now(timezone.utc)
    return jwt.encode(
        {"sub": str(user.id), "iss": token_issuer(), "iat": now, "ver": user.token_version,
         "exp": now + timedelta(minutes=settings().jwt_minutes)},
        settings().jwt_secret.get_secret_value(), algorithm="HS256",
    )


def current_user(
    db: DB, credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
) -> User:
    error = AppError(401, "invalid_token", "Cần token đăng nhập hợp lệ.")
    if credentials is None:
        raise error
    try:
        claims = jwt.decode(
            credentials.credentials, settings().jwt_secret.get_secret_value(),
            algorithms=["HS256"], issuer=token_issuer(),
            options={"require": ["sub", "iat", "exp", "iss"]},
        )
        user_id = int(claims["sub"])
        if not 1 <= user_id <= 2_147_483_647:
            raise ValueError("ID ngoài phạm vi.")
    except (jwt.InvalidTokenError, ValueError) as exc:
        raise error from exc
    user = users.by_id(db, user_id)
    if not can_authenticate(user) or claims.get("ver", 0) != user.token_version:
        raise error
    return user


CurrentUser = Annotated[User, Depends(current_user)]


def require_admin(user: User):
    if user.role != Role.ADMIN:
        raise AppError(403, "admin_required", "Thao tác yêu cầu quyền ADMIN.")
