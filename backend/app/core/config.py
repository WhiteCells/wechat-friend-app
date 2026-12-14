from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[2]

DEFAULT_ADMIN_PASSWORD = "Admin@12345"
DEFAULT_JWT_SECRET = "dev-only-admin-secret-change-before-production"
DEFAULT_LICENSE_SECRET = "dev-only-license-secret-change-before-production"


class Settings(BaseSettings):
    """Application settings, loaded from ``APP_*`` environment variables."""

    model_config = SettingsConfigDict(
        env_prefix="APP_",
        env_file=BACKEND_DIR / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    app_name: str = "机器授权控制台"
    environment: Literal["development", "test", "production"] = "development"
    api_prefix: str = "/api/v1"

    database_url: str = (
        "mysql+aiomysql://activation_app:activation_app_password"
        "@127.0.0.1:3306/activation_service?charset=utf8mb4"
    )

    admin_username: str = Field(default="admin", min_length=3, max_length=64)
    admin_password: SecretStr = SecretStr(DEFAULT_ADMIN_PASSWORD)
    jwt_secret: SecretStr = SecretStr(DEFAULT_JWT_SECRET)
    license_token_secret: SecretStr = SecretStr(DEFAULT_LICENSE_SECRET)
    admin_token_expire_minutes: int = Field(default=120, ge=5, le=1440)
    license_token_expire_minutes: int = Field(default=5, ge=1, le=60)

    # 客户端授权证明的 Ed25519 私钥（32 字节种子，base64url）。留空时由
    # license_token_secret 派生，仅适合开发；此时客户端内置的公钥必须与之一致。
    license_signing_private_key: SecretStr | None = None
    license_signing_key_id: str = Field(default="v1", min_length=1, max_length=32)
    license_proof_ttl_seconds: int = Field(default=120, ge=10, le=600)

    online_threshold_seconds: int = Field(default=300, ge=30)
    cors_origins: list[str] = [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ]

    @field_validator("admin_username")
    @classmethod
    def normalize_username(cls, value: str) -> str:
        return value.strip()

    @field_validator("cors_origins", mode="before")
    @classmethod
    def split_origins(cls, value: object) -> object:
        if isinstance(value, str):
            return [origin.strip() for origin in value.split(",") if origin.strip()]
        return value

    @model_validator(mode="after")
    def reject_production_defaults(self) -> Settings:
        if self.environment == "production":
            if self.admin_password.get_secret_value() == DEFAULT_ADMIN_PASSWORD:
                raise ValueError("生产环境必须修改 APP_ADMIN_PASSWORD")
            if self.jwt_secret.get_secret_value() == DEFAULT_JWT_SECRET:
                raise ValueError("生产环境必须修改 APP_JWT_SECRET")
            if self.license_token_secret.get_secret_value() == DEFAULT_LICENSE_SECRET:
                raise ValueError("生产环境必须修改 APP_LICENSE_TOKEN_SECRET")
            if not self.cors_origins:
                raise ValueError("生产环境必须配置 APP_CORS_ORIGINS")
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
