from typing import Annotated

from fastapi import APIRouter, Query

from app.core.database import DB
from app.services import policies as policy_service
from app.services import registry
from app.schemas.registry import ModelOut
from app.schemas.policies import PolicyOut
from app.core.security import CurrentUser, require_admin

router = APIRouter(tags=["Mô hình và chính sách"])
PageSize = Annotated[int, Query(ge=1, le=100)]
Offset = Annotated[int, Query(ge=0, le=2_147_483_647)]


@router.get("/models", response_model=list[ModelOut])
def models(db: DB, user: CurrentUser, limit: PageSize = 50, offset: Offset = 0):
    require_admin(user)
    return registry.listing(db, limit, offset)


@router.get("/policies", response_model=list[PolicyOut])
def policies(db: DB, user: CurrentUser, limit: PageSize = 50, offset: Offset = 0):
    require_admin(user)
    return policy_service.listing(db, limit, offset)
