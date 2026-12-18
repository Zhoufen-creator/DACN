import logging

from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.errors import AppError
from app.models.policies import PolicyMethod
from app.models.users import Role, User
from app.core.security import can_authenticate, passwords
from app.integrations.decision import ANALYST_RECALL, SCENARIOS
from app.repositories import policies, users
from app.services.audit import record
from app.repositories.records import lock_scope


logger = logging.getLogger(__name__)


def bootstrap_user(
    db: Session, *, username: str, full_name: str, role: Role, password: str, is_demo: bool,
) -> User:
    user = users.by_username(db, username)
    if user is None:
        users.insert_user(db,
            username=username, full_name=full_name, role=role, is_demo=is_demo,
            password_hash=passwords.hash(password),
        )
        user = users.by_username(db, username)
    if user.role != role or user.is_demo != is_demo:
        raise RuntimeError(f"Tài khoản {username} đã được dùng cho vai trò hoặc môi trường khác.")
    return user


def create_analyst(db: Session, username: str, full_name: str, password: str, *, role=Role.ANALYST, actor=None) -> User:
    user = users.insert_user(
        db, returning=True, username=username, full_name=full_name, role=role,
        is_demo=settings().demo_enabled, password_hash=passwords.hash(password),
    )
    if user is None:
        raise AppError(409, "username_taken", "Tên đăng nhập đã được sử dụng.")
    if actor is not None:
        record(db, actor, "USER_CREATE", "user", user.id, role=user.role)
    db.commit()
    return user


def bootstrap(db: Session):
    config = settings()
    if config.demo_enabled:
        admin = bootstrap_user(
            db, username="admin", full_name="Quản trị hệ thống", role=Role.ADMIN,
            password=config.demo_admin_password.get_secret_value(), is_demo=True,
        )
        bootstrap_user(
            db, username="analyst", full_name="Chuyên viên phân tích", role=Role.ANALYST,
            password=config.demo_analyst_password.get_secret_value(), is_demo=True,
        )
    elif config.bootstrap_admin_username:
        admin = bootstrap_user(
            db, username=config.bootstrap_admin_username, full_name="Quản trị hệ thống",
            role=Role.ADMIN, password=config.bootstrap_admin_password.get_secret_value(), is_demo=False,
        )
        if not admin.is_active:
            raise RuntimeError("Tài khoản quản trị khởi tạo phải đang hoạt động.")
    else:
        admins = users.active_admins(db, config.demo_enabled, None)
        if not admins:
            return
        admin = admins[0]

    for values in (
        dict(name="Ngưỡng từ artifact", version=1, decision_method=PolicyMethod.ARTIFACT_THRESHOLD),
        *(dict(name=f"Chi phí {scenario}", version=1, decision_method=PolicyMethod.EXPECTED_COST,
               review_cost=costs["review"], block_margin=costs["margin"], block_churn=costs["churn"],
               block_s_bar=costs["s_bar"], detect_rate=ANALYST_RECALL)
          for scenario, costs in SCENARIOS.items()),
    ):
        policies.insert_default(db, **values, is_simulation_assumption=True, is_active=True, updated_by=admin.id)
    db.commit()
    logger.info("Đã kiểm tra tài khoản quản trị và chính sách mặc định.")


def managed_user(db, user_id):
    user = users.lock_user(db, user_id, settings().demo_enabled)
    if user is None:
        raise AppError(404, "not_found", "Không tìm thấy tài khoản.")
    return user


def update(db, user_id, data, actor):
    lock_scope(db, 301)
    user = managed_user(db, user_id)
    values = data.model_dump(exclude_none=True)
    role = values.get("role", user.role)
    active = values.get("is_active", user.is_active)
    privileges_changed = role != user.role or active != user.is_active
    if user.role == Role.ADMIN and user.is_active and (role != Role.ADMIN or not active):
        admins = users.active_admin_count(db, settings().demo_enabled)
        if admins <= 1:
            raise AppError(409, "last_admin", "Cần giữ ít nhất một quản trị viên đang hoạt động.")
    previous = {"role": user.role, "is_active": user.is_active}
    for key, value in values.items():
        setattr(user, key, value)
    if privileges_changed:
        user.token_version += 1
    if values:
        record(db, actor, "USER_EDIT", "user", user.id, previous=previous,
               role=user.role, is_active=user.is_active, updated_fields=list(values))
    db.commit()
    return user


def reset_password(db, user_id, data, actor):
    lock_scope(db, 301)
    user = managed_user(db, user_id)
    user.password_hash = passwords.hash(data.password)
    user.token_version += 1
    record(db, actor, "USER_PASSWORD_RESET", "user", user.id)
    db.commit()


def active_admin(db: Session, username: str | None):
    matches = users.active_admins(db, settings().demo_enabled, username)
    if len(matches) != 1:
        raise ValueError("Chỉ định một quản trị viên đang hoạt động bằng --admin.")
    admin = matches[0]
    if not can_authenticate(admin):
        raise ValueError("Cần chỉ định một tài khoản ADMIN đang hoạt động.")
    return admin


def listing(db, q, role, active, limit, offset):
    return users.listing(db, settings().demo_enabled, q, role, active, limit, offset)
