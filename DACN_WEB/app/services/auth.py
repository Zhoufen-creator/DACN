from app.core.errors import AppError
from app.core.security import can_authenticate, issue_token, passwords
from app.repositories import users
from app.schemas.auth import Token


dummy_hash = passwords.hash("unused-credential-for-timing")


def login(db, username: str, password: str) -> Token:
    user = users.by_username(db, username)
    valid = passwords.verify(password, user.password_hash if user else dummy_hash)
    if not valid or not can_authenticate(user):
        raise AppError(401, "invalid_credentials", "Thông tin đăng nhập không hợp lệ.")
    return Token(access_token=issue_token(user))
