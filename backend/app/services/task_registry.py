"""Реестр алгоритмов задач и их публичных JSON-схем."""

import math
import random
import time
from typing import Any

from pydantic import BaseModel, Field


class BusyWaitInput(BaseModel):
    """Входные параметры тестовой задачи бесполезных вычислений."""

    seconds: int = Field(default=5, ge=1, le=3600)


class BusyWaitOutput(BaseModel):
    """Результат тестовой задачи."""

    requested_seconds: int
    elapsed_seconds: float
    checksum: float


class MonteCarloInput(BaseModel):
    """Параметры длительной оценки числа π методом Монте-Карло."""

    samples: int = Field(default=2_000_000, ge=100_000, le=20_000_000)
    min_duration_seconds: int = Field(default=5, ge=5, le=120)


class MonteCarloOutput(BaseModel):
    """Результат оценки числа π."""

    samples: int
    points_inside: int
    pi_estimate: float
    elapsed_seconds: float


def busy_wait(params: dict[str, Any]) -> dict[str, Any]:
    """Выполнять бесполезные численные вычисления заданное число секунд."""
    values = BusyWaitInput.model_validate(params)
    started = time.perf_counter()
    deadline = started + values.seconds
    checksum = 0.0
    while time.perf_counter() < deadline:
        checksum += math.sin(random.random()) ** 2
    return BusyWaitOutput(
        requested_seconds=values.seconds,
        elapsed_seconds=round(time.perf_counter() - started, 3),
        checksum=checksum,
    ).model_dump()


def monte_carlo_pi(params: dict[str, Any]) -> dict[str, Any]:
    """Оценить π методом Монте-Карло, работая не менее пяти секунд."""
    values = MonteCarloInput.model_validate(params)
    started = time.perf_counter()
    generator = random.Random()
    inside = 0
    samples_done = 0
    while (
        samples_done < values.samples
        or time.perf_counter() - started < values.min_duration_seconds
    ):
        batch_size = min(100_000, max(values.samples - samples_done, 0))
        if batch_size == 0:
            batch_size = 100_000
        for _ in range(batch_size):
            x_coord, y_coord = generator.random(), generator.random()
            inside += x_coord * x_coord + y_coord * y_coord <= 1
        samples_done += batch_size
    elapsed = time.perf_counter() - started
    return MonteCarloOutput(
        samples=samples_done,
        points_inside=inside,
        pi_estimate=4 * inside / samples_done,
        elapsed_seconds=round(elapsed, 3),
    ).model_dump()


TASKS: dict[str, dict[str, Any]] = {
    "busy_wait": {
        "title": "Бесполезные вычисления",
        "description": "Выполняет численные вычисления в течение заданного числа секунд.",
        "input_model": BusyWaitInput,
        "output_model": BusyWaitOutput,
        "solver": busy_wait,
    },
    "monte_carlo_pi": {
        "title": "Оценка числа π методом Монте-Карло",
        "description": "Длительный численный эксперимент; минимальное время выполнения — 5 секунд.",
        "input_model": MonteCarloInput,
        "output_model": MonteCarloOutput,
        "solver": monte_carlo_pi,
    },
}


def public_task_definition(task_type: str) -> dict[str, Any]:
    """Сформировать публичное описание задачи с JSON Schema параметров и результата."""
    definition = TASKS[task_type]
    return {
        "task_type": task_type,
        "title": definition["title"],
        "description": definition["description"],
        "input_schema": definition["input_model"].model_json_schema(),
        "output_schema": definition["output_model"].model_json_schema(),
    }
