"""Точка входа FastAPI-приложения."""

from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI

from app.api import auth, runs, tasks
from app.core.security import get_current_user
from app.db.models import User
from app.db.database import Base, engine


@asynccontextmanager
async def lifespan(_: FastAPI):
    """Создать таблицы перед запуском приложения."""
    Base.metadata.create_all(bind=engine)
    yield


app = FastAPI(
    title="Homework 2 — Task Execution API",
    description="Backend для запуска длительных вычислительных задач и получения результатов.",
    version="1.0.0",
    lifespan=lifespan,
)
app.include_router(auth.router)
app.include_router(tasks.router)
app.include_router(runs.router)


@app.get("/health", tags=["Сервис"])
def health(user: User = Depends(get_current_user)) -> dict[str, str]:
    """Проверить доступность API для аутентифицированного пользователя."""
    del user
    return {"status": "ok"}
