from fastapi import APIRouter, Query

from app.core.database import DB
from app.core.security import CurrentUser, require_admin
from app.models.users import Role
from app.schemas.users import AccountCreate, AccountUpdate, ResetPassword, UserOut
from app.services import accounts


router = APIRouter(prefix="/users", tags=["Tài khoản"])


@router.get("", response_model=list[UserOut])
def listing(db: DB, actor: CurrentUser, q: str = Query("", max_length=100), role: Role | None = None,
            active: bool | None = None, limit: int = Query(50, ge=1, le=100), offset: int = Query(0, ge=0)):
    require_admin(actor)
    return accounts.listing(db, q, role, active, limit, offset)


@router.post("", status_code=201, response_model=UserOut)
def create(data: AccountCreate, db: DB, user: CurrentUser):
    require_admin(user)
    return accounts.create_analyst(db, data.username, data.full_name, data.password, role=data.role, actor=user)


@router.patch("/{user_id}", response_model=UserOut)
def update(user_id: int, data: AccountUpdate, db: DB, actor: CurrentUser):
    require_admin(actor)
    return accounts.update(db, user_id, data, actor)


@router.post("/{user_id}/password", status_code=204)
def reset_password(user_id: int, data: ResetPassword, db: DB, actor: CurrentUser):
    require_admin(actor)
    accounts.reset_password(db, user_id, data, actor)
