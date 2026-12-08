from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import URL


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore", env_ignore_empty=True, hide_input_in_errors=True)

    postgres_host: str = "127.0.0.1"
    postgres_port: int = 5432
    postgres_db: str = "dacn_web"
    postgres_user: str = "dacn_web"
    postgres_password: SecretStr = Field(min_length=16)
    jwt_secret: SecretStr = Field(min_length=32)
    jwt_minutes: int = Field(default=30, ge=5, le=120)
    bootstrap_admin_username: str | None = Field(
        default=None, pattern=r"^[a-zA-Z0-9_.-]{3,64}$"
    )
    bootstrap_admin_password: SecretStr | None = Field(default=None, min_length=12)
    app_env: Literal["production", "development", "demo"] = "production"
    demo_admin_password: SecretStr | None = Field(default=None, min_length=8, max_length=256)
    demo_analyst_password: SecretStr | None = Field(default=None, min_length=8, max_length=256)
    dacn_root: Path = Path("../DACN")
    dacn_dataset_path: Path | None = None
    dacn_dataset_sha256: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")
    ml_artifact_root: Path | None = None
    ml_manifest_path: Path | None = None

    @model_validator(mode="after")
    def check_bootstrap(self):
        if bool(self.bootstrap_admin_username) != bool(self.bootstrap_admin_password):
            raise ValueError("Cần cấu hình cả tên và mật khẩu quản trị khởi tạo.")
        demo_passwords = (self.demo_admin_password, self.demo_analyst_password)
        if self.demo_enabled:
            if not all(demo_passwords) or self.bootstrap_admin_username:
                raise ValueError("Chế độ demo cần hai mật khẩu demo và để trống cấu hình BOOTSTRAP_ADMIN_*.")
        elif any(demo_passwords):
            raise ValueError("Chỉ cấu hình DEMO_*_PASSWORD khi APP_ENV=demo.")
        return self

    @property
    def demo_enabled(self) -> bool:
        return self.app_env == "demo"

    @property
    def artifact_root(self) -> Path:
        return self.ml_artifact_root or self.dacn_root

    @property
    def database_url(self) -> URL:
        return URL.create(
            "postgresql+psycopg",
            username=self.postgres_user,
            password=self.postgres_password.get_secret_value(),
            host=self.postgres_host,
            port=self.postgres_port,
            database=self.postgres_db,
        )


@lru_cache
def settings() -> Settings:
    return Settings()
