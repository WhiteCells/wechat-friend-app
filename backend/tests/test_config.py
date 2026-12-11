from __future__ import annotations

import pytest
from pydantic import ValidationError

from app.core.config import Settings


def test_production_rejects_default_secrets() -> None:
    with pytest.raises(ValidationError):
        Settings(environment="production", _env_file=None)


def test_production_accepts_explicit_secrets() -> None:
    settings = Settings(
        environment="production",
        admin_password="A-very-long-production-password",
        jwt_secret="production-admin-jwt-secret-with-enough-entropy",
        license_token_secret="production-license-secret-with-enough-entropy",
        cors_origins=["https://license.example.com"],
        _env_file=None,
    )

    assert settings.environment == "production"
