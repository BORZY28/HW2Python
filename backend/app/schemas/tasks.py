"""Pydantic-схемы постановки задач и представления запусков."""

from datetime import datetime
from typing import Any
from pydantic import BaseModel, Field


class RunCreate(BaseModel):
    """Запрос на запуск задачи заданного типа с параметрами."""

    task_type: str = Field(min_length=1, max_length=80)
    params: dict[str, Any] = Field(default_factory=dict)


class RunResponse(BaseModel):
    """Краткая информация о запуске задачи."""

    id: int
    task_type: str
    status: str
    params: dict[str, Any]
    created_at: datetime
    started_at: datetime | None = None
    finished_at: datetime | None = None


class RunDetail(RunResponse):
    """Полная информация о запуске, включая результат и ошибку."""

    result: dict[str, Any] | None = None
    error: str | None = None
    result_file: str | None = None
