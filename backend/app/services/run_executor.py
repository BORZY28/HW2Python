"""Фоновое выполнение задач и сохранение результатов в БД и файлы."""

import json
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

from app.core.config import MAX_WORKERS, RESULTS_DIR
from app.db.database import SessionLocal
from app.db.models import TaskRun
from app.services.task_registry import TASKS

executor = ThreadPoolExecutor(max_workers=MAX_WORKERS, thread_name_prefix="homework-task")


def submit_run(run_id: int, task_type: str, params: dict) -> None:
    """Передать выполнение запуска в пул фоновых потоков."""
    executor.submit(_execute_run, run_id, task_type, params)


def _execute_run(run_id: int, task_type: str, params: dict) -> None:
    """Выполнить решатель, обновить статус и сохранить JSON-файл результата."""
    db = SessionLocal()
    run = db.get(TaskRun, run_id)
    if run is None:
        db.close()
        return
    try:
        run.status = "running"
        run.started_at = datetime.now(timezone.utc).replace(tzinfo=None)
        db.commit()
        result = TASKS[task_type]["solver"](params)
        file_path = RESULTS_DIR / f"run_{run_id}.json"
        file_path.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
        run.result_json = json.dumps(result, ensure_ascii=False)
        run.result_file = str(file_path)
        run.status = "completed"
    except Exception as error:  # noqa: BLE001 - ошибка должна попасть в запись запуска
        run.status = "failed"
        run.error_text = f"{type(error).__name__}: {error}"
    finally:
        run.finished_at = datetime.now(timezone.utc).replace(tzinfo=None)
        db.commit()
        db.close()
