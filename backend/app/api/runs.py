"""Маршруты запуска задач, просмотра статусов и получения результатов."""

import json

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.core.security import get_current_user
from app.db.database import get_db
from app.db.models import TaskRun, User
from app.repositories.runs import RunRepository
from app.schemas.tasks import RunCreate, RunDetail, RunResponse
from app.services.run_executor import submit_run
from app.services.task_registry import TASKS

router = APIRouter(prefix="/runs", tags=["Запуски задач"])


def _as_response(run: TaskRun, detailed: bool = False) -> dict:
    """Преобразовать ORM-запуск в структуру API."""
    data = {
        "id": run.id,
        "task_type": run.task_type,
        "status": run.status,
        "params": json.loads(run.params_json),
        "created_at": run.created_at,
        "started_at": run.started_at,
        "finished_at": run.finished_at,
    }
    if detailed:
        data.update(
            result=json.loads(run.result_json) if run.result_json else None,
            error=run.error_text,
            result_file=run.result_file,
        )
    return data


@router.post("", response_model=RunResponse, status_code=202, summary="Запустить задачу")
def create_run(
    payload: RunCreate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> RunResponse:
    """Проверить параметры, зарегистрировать запуск и немедленно вернуть его ID."""
    if payload.task_type not in TASKS:
        raise HTTPException(status_code=404, detail="Неизвестный тип задачи")
    try:
        validated = TASKS[payload.task_type]["input_model"].model_validate(payload.params)
    except Exception as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    params = validated.model_dump()
    run = RunRepository(db).create(
        TaskRun(user_id=user.id, task_type=payload.task_type, params_json=json.dumps(params))
    )
    submit_run(run.id, payload.task_type, params)
    return RunResponse.model_validate(_as_response(run))


@router.get("", response_model=list[RunResponse], summary="Мои запуски")
def list_runs(
    db: Session = Depends(get_db), user: User = Depends(get_current_user)
) -> list[RunResponse]:
    """Вернуть историю запусков только текущего пользователя."""
    runs = RunRepository(db).list_for_user(user.id)
    return [RunResponse.model_validate(_as_response(run)) for run in runs]


@router.get("/{run_id}", response_model=RunDetail, summary="Статус и результат запуска")
def get_run(
    run_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)
) -> RunDetail:
    """Вернуть статус, результат или описание ошибки собственного запуска."""
    run = RunRepository(db).get_for_user(run_id, user.id)
    if run is None:
        raise HTTPException(status_code=404, detail="Запуск не найден")
    return RunDetail.model_validate(_as_response(run, detailed=True))


@router.get("/{run_id}/file", summary="Скачать файл результата")
def download_result(
    run_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)
) -> FileResponse:
    """Скачать JSON-файл результата завершённого собственного запуска."""
    run = RunRepository(db).get_for_user(run_id, user.id)
    if run is None:
        raise HTTPException(status_code=404, detail="Запуск не найден")
    if run.status != "completed" or not run.result_file:
        raise HTTPException(status_code=409, detail="Файл результата пока недоступен")
    from pathlib import Path

    path = Path(run.result_file)
    if not path.is_file():
        raise HTTPException(status_code=404, detail="Файл результата отсутствует на диске")
    return FileResponse(path, media_type="application/json", filename=path.name)
