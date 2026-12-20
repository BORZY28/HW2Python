"""Первичное заполнение базы пользователями и описаниями задач."""

import json

from sqlalchemy import select

from app.db.database import Base, SessionLocal, engine
from app.db.models import TaskDefinition, User
from app.core.security import hash_password
from app.services.task_registry import TASKS

DEMO_USERS = {
    "student": "student123",
    "robot": "robot123",
}


def seed_database() -> None:
    """Создать таблицы, демо-пользователей и реестр поддерживаемых задач."""
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        for username, password in DEMO_USERS.items():
            user = db.scalar(select(User).where(User.username == username))
            if user is None:
                db.add(User(username=username, password_hash=hash_password(password)))
        for task_type, definition in TASKS.items():
            task = db.scalar(select(TaskDefinition).where(TaskDefinition.task_type == task_type))
            if task is None:
                db.add(
                    TaskDefinition(
                        task_type=task_type,
                        title=definition["title"],
                        description=definition["description"],
                        input_schema=json.dumps(
                            definition["input_model"].model_json_schema(), ensure_ascii=False
                        ),
                        output_schema=json.dumps(
                            definition["output_model"].model_json_schema(), ensure_ascii=False
                        ),
                    )
                )
        db.commit()
    finally:
        db.close()


if __name__ == "__main__":
    seed_database()
    print("База данных инициализирована.")
    print("Демо-пользователи: student / student123; robot / robot123")
