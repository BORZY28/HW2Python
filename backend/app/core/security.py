"""Хеширование паролей и выпуск/проверка токенов доступа."""

import hashlib
import secrets
from datetime import datetime, timedelta, timezone

from fastapi import Depends, Header, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import TOKEN_TTL_HOURS
from app.db.database import get_db
from app.db.models import AuthToken, User


def hash_password(password: str) -> str:
    """Хешировать пароль алгоритмом PBKDF2-HMAC-SHA256 с уникальной солью."""
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, 310_000)
    return f"{salt.hex()}${digest.hex()}"


def verify_password(password: str, stored_hash: str) -> bool:
    """Безопасно сравнить пароль с сохранённым PBKDF2-хешем."""
    try:
        salt_hex, digest_hex = stored_hash.split("$", maxsplit=1)
        digest = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt_hex), 310_000)
        return secrets.compare_digest(digest.hex(), digest_hex)
    except (ValueError, TypeError):
        return False


def issue_token(db: Session, user: User) -> tuple[str, datetime]:
    """Создать случайный токен, сохранить его хеш и вернуть открытое значение один раз."""
    token = secrets.token_urlsafe(36)
    expires = datetime.now(timezone.utc).replace(tzinfo=None) + timedelta(hours=TOKEN_TTL_HOURS)
    token_hash = hashlib.sha256(token.encode()).hexdigest()
    db.add(AuthToken(token_hash=token_hash, user_id=user.id, expires_at=expires))
    db.commit()
    return token, expires


def get_current_user(
    authorization: str | None = Header(default=None), db: Session = Depends(get_db)
) -> User:
    """Проверить Bearer-токен и вернуть активного пользователя."""
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Требуется Bearer-токен")
    token = authorization.removeprefix("Bearer ").strip()
    token_hash = hashlib.sha256(token.encode()).hexdigest()
    record = db.scalar(select(AuthToken).where(AuthToken.token_hash == token_hash))
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    if record is None or record.expires_at <= now:
        raise HTTPException(status_code=401, detail="Токен недействителен или истёк")
    user = db.get(User, record.user_id)
    if user is None or not user.is_active:
        raise HTTPException(status_code=401, detail="Пользователь неактивен")
    return user
