from sqlalchemy import func, or_, select
from sqlalchemy.dialects.postgresql import insert

from app.models.users import Role, User


def by_id(db, user_id):
    return db.get(User, user_id)


def by_username(db, username):
    return db.scalar(select(User).where(User.username == username))


def insert_user(db, *, returning=False, **values):
    statement = insert(User).values(**values).on_conflict_do_nothing(index_elements=["username"])
    if returning:
        return db.scalars(statement.returning(User)).one_or_none()
    db.execute(statement)


def lock_user(db, user_id, demo):
    return db.scalar(select(User).where(User.id == user_id, User.is_demo.is_(demo)).with_for_update())


def active_admin_count(db, demo):
    return db.scalar(select(func.count()).select_from(User).where(
        User.is_demo.is_(demo), User.role == Role.ADMIN, User.is_active.is_(True)
    ))


def active_admins(db, demo, username):
    query = select(User).where(User.role == Role.ADMIN, User.is_active.is_(True), User.is_demo.is_(demo))
    if username:
        query = query.where(User.username == username)
    return db.scalars(query.limit(2)).all()


def listing(db, demo, q, role, active, limit, offset):
    query = select(User).where(User.is_demo.is_(demo))
    if q:
        query = query.where(or_(User.username.icontains(q, autoescape=True), User.full_name.icontains(q, autoescape=True)))
    if role is not None:
        query = query.where(User.role == role)
    if active is not None:
        query = query.where(User.is_active == active)
    return db.scalars(query.order_by(User.id.desc()).limit(limit).offset(offset)).all()
