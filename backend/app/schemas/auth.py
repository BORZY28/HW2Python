"""Pydantic-схемы аутентификации."""

from datetime import datetime
from pydantic import BaseModel, ConfigDict, Field


class LoginRequest(BaseModel):
    """Пара логин/пароль для получения токена."""

    username: str = Field(min_length=1, max_length=80)
    password: str = Field(min_length=1, max_length=200)


class TokenResponse(BaseModel):
    """Выданный токен и время его истечения."""

    access_token: str
    token_type: str = "bearer"
    expires_at: datetime


class UserResponse(BaseModel):
    """Публичные данные текущего пользователя."""

    model_config = ConfigDict(from_attributes=True)
    id: int
    username: str
