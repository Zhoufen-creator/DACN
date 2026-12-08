import argparse
import warnings
from getpass import GetPassWarning, getpass

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.database import engine
from app.core.errors import AppError
from app.services.accounts import active_admin, create_analyst
from app.services.policies import add_from_cli
from app.services.registry import manifest, register


def add_user(db: Session, args):
    with warnings.catch_warnings():
        # Fail if getpass would fall back to reading an echoed password.
        warnings.simplefilter("error", GetPassWarning)
        password = getpass("Mật khẩu (ít nhất 12 ký tự): ")
        if not 12 <= len(password) <= 256 or password != getpass("Nhập lại mật khẩu: "):
            raise ValueError("Mật khẩu không hợp lệ hoặc không khớp.")
    create_analyst(db, args.username, args.full_name, password, actor=active_admin(db, args.admin))


def add_policy(db: Session, args):
    add_from_cli(db, active_admin(db, args.admin), args)


def register_models(db: Session, args):
    entries = manifest()
    if not entries:
        raise ValueError("Cần cấu hình ML_MANIFEST_PATH và artifact được xác nhận.")
    admin = active_admin(db, args.admin)
    for kind, spec in entries.items():
        register(db, kind, spec, actor=admin, activate=True)


def username(value: str):
    import re

    if not re.fullmatch(r"[a-zA-Z0-9_.-]{3,64}", value):
        raise argparse.ArgumentTypeError("Tên tài khoản cần có 3–64 ký tự hợp lệ.")
    return value


def label(value: str):
    value = value.strip()
    if not 1 <= len(value) <= 100:
        raise argparse.ArgumentTypeError("Tên cần có 1–100 ký tự.")
    return value


def main():
    parser = argparse.ArgumentParser(prog="python -m app.cli")
    commands = parser.add_subparsers(required=True)

    analyst = commands.add_parser("add-analyst")
    analyst.add_argument("username", type=username)
    analyst.add_argument("--full-name", type=label, required=True)
    analyst.add_argument("--admin", type=username)
    analyst.set_defaults(run=add_user)

    policy = commands.add_parser("add-cost-policy")
    policy.add_argument("name", type=label)
    policy.add_argument("--admin", type=username, required=True)
    policy.add_argument("--version", type=int, required=True)
    policy.add_argument("--review-cost", type=float, required=True)
    policy.add_argument("--block-cost", type=float, required=True)
    policy.add_argument("--detect-rate", type=float, required=True)
    policy.set_defaults(run=add_policy)

    registry = commands.add_parser("register-models")
    registry.add_argument("--admin", type=username)
    registry.set_defaults(run=register_models)
    args = parser.parse_args()
    try:
        with Session(engine()) as db:
            args.run(db, args)
            db.commit()
    except AppError as exc:
        parser.exit(1, exc.detail["message"] + "\n")
    except IntegrityError:
        parser.exit(1, "Bản ghi trùng hoặc vi phạm ràng buộc cơ sở dữ liệu.\n")
    except (ValueError, OSError, ImportError, GetPassWarning, EOFError) as exc:
        parser.exit(1, f"{exc}\n")
    print("Hoàn thành.")


if __name__ == "__main__":
    main()
