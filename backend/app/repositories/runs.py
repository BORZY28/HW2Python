"""Репозиторий для операций с запусками задач."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import TaskRun


class RunRepository:
    """Инкапсулирует запросы к таблице запусков."""

    def __init__(self, db: Session):
        """Сохранить сессию базы данных."""
        self.db = db

    def create(self, run: TaskRun) -> TaskRun:
        """Добавить запуск и получить присвоенный идентификатор."""
        self.db.add(run)
        self.db.commit()
        self.db.refresh(run)
        return run

    def get_for_user(self, run_id: int, user_id: int) -> TaskRun | None:
        """Найти запуск только среди запусков указанного пользователя."""
        return self.db.scalar(
            select(TaskRun).where(TaskRun.id == run_id, TaskRun.user_id == user_id)
        )

    def list_for_user(self, user_id: int) -> list[TaskRun]:
        """Вернуть запуски пользователя от новых к старым."""
        return list(
            self.db.scalars(
                select(TaskRun)
                .where(TaskRun.user_id == user_id)
                .order_by(TaskRun.created_at.desc())
            )
        )
