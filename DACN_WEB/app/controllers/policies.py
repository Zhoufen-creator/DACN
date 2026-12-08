from fastapi import APIRouter

from app.core.database import DB
from app.core.security import CurrentUser, require_admin
from app.schemas.policies import PolicyActivation, PolicyInput, PolicyOut
from app.services import policies


router = APIRouter(prefix="/manage", tags=["Quản trị"])


@router.get("/policies/{policy_id}", response_model=PolicyOut)
def detail(policy_id: int, db: DB, user: CurrentUser):
    require_admin(user)
    return policies.detail(db, policy_id)


@router.post("/policies", status_code=201, response_model=PolicyOut)
def create(data: PolicyInput, db: DB, user: CurrentUser):
    require_admin(user)
    return policies.create(db, data, user)


@router.post("/policies/{policy_id}/activate", response_model=PolicyOut)
def activate_policy(policy_id: int, data: PolicyActivation, db: DB, user: CurrentUser):
    require_admin(user)
    return policies.activate(db, policy_id, data.model_version_id, user)
