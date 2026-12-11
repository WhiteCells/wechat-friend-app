from __future__ import annotations

from http import HTTPStatus


class DomainError(Exception):
    status_code: int = HTTPStatus.BAD_REQUEST
    default_message = "请求无法处理"

    def __init__(self, message: str | None = None) -> None:
        self.message = message or self.default_message
        super().__init__(self.message)


class ActivationNotFoundError(DomainError):
    status_code = HTTPStatus.NOT_FOUND
    default_message = "激活码不存在"


class ActivationConflictError(DomainError):
    status_code = HTTPStatus.CONFLICT
    default_message = "激活状态冲突"


class ActivationForbiddenError(DomainError):
    status_code = HTTPStatus.FORBIDDEN
    default_message = "激活状态已失效"
