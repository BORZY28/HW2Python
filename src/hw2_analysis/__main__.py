"""Командный интерфейс для запуска анализа A, B или обеих задач."""

import argparse

from .task_a import run_task_a
from .task_b import run_task_b


def main() -> None:
    """Разобрать аргументы командной строки и запустить выбранные анализы."""
    parser = argparse.ArgumentParser(description="Аналитические задачи домашнего задания №2")
    parser.add_argument("task", choices=["a", "b", "all"], help="Какую задачу выполнить")
    args = parser.parse_args()
    if args.task in ("a", "all"):
        run_task_a()
    if args.task in ("b", "all"):
        run_task_b()


if __name__ == "__main__":
    main()
