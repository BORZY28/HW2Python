"""Маршруты просмотра доступных типов задач."""

import json

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.security import get_current_user
from app.db.database import get_db
from app.db.models import TaskDefinition, User


router = APIRouter(prefix="/tasks", tags=["Типы задач"])


@router.get("", summary="Список типов задач")
def list_tasks(
    db: Session = Depends(get_db), user: User = Depends(get_current_user)
) -> list[dict]:
    """Вернуть зарегистрированные задачи и их схемы входных/выходных данных."""
    del user
    definitions = db.query(TaskDefinition).order_by(TaskDefinition.task_type).all()
    return [
        {
            "task_type": item.task_type,
            "title": item.title,
            "description": item.description,
            "input_schema": json.loads(item.input_schema),
            "output_schema": json.loads(item.output_schema),
        }
        for item in definitions
    ]


@router.get("/{task_type}", summary="Описание типа задачи")
def get_task(
    task_type: str, db: Session = Depends(get_db), user: User = Depends(get_current_user)
) -> dict:
    """Вернуть описание и JSON-схемы указанного типа задачи."""
    del user
    item = db.query(TaskDefinition).filter_by(task_type=task_type).first()
    if item is None:
        raise HTTPException(status_code=404, detail="Тип задачи не найден")
    return {
        "task_type": item.task_type,
        "title": item.title,
        "description": item.description,
        "input_schema": json.loads(item.input_schema),
        "output_schema": json.loads(item.output_schema),
    }
