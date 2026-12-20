"""Маршруты аутентификации."""

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import issue_token, verify_password
from app.db.database import get_db
from app.db.models import User
from app.schemas.auth import LoginRequest, TokenResponse, UserResponse
from app.core.security import get_current_user

router = APIRouter(prefix="/auth", tags=["Аутентификация"])


@router.post("/token", response_model=TokenResponse, summary="Получить токен")
def login(payload: LoginRequest, db: Session = Depends(get_db)) -> TokenResponse:
    """Проверить учётные данные и выдать временный Bearer-токен."""
    user = db.scalar(select(User).where(User.username == payload.username))
    if user is None or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Неверный логин или пароль")
    token, expires_at = issue_token(db, user)
    return TokenResponse(access_token=token, expires_at=expires_at)


@router.get("/me", response_model=UserResponse, summary="Текущий пользователь")
def me(user: User = Depends(get_current_user)) -> UserResponse:
    """Вернуть идентификатор и логин текущего пользователя."""
    return UserResponse.model_validate(user)
