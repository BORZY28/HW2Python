"""Общие функции загрузки и сохранения результатов анализа."""

from pathlib import Path
import zipfile

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = PROJECT_ROOT / "data"
RESULTS_DIR = PROJECT_ROOT / "results"


def load_course_data(archive_path: Path | None = None) -> dict[str, pd.DataFrame]:
    """Загрузить пять CSV-таблиц учебного датасета из ZIP-архива."""
    archive = archive_path or DATA_DIR / "dataset_1.zip"
    required = {"students", "courses", "enrollments", "assignments", "grades"}
    tables: dict[str, pd.DataFrame] = {}
    with zipfile.ZipFile(archive) as source:
        for name in required:
            matches = [item for item in source.namelist() if item.endswith(f"/{name}.csv")]
            if not matches:
                raise FileNotFoundError(f"В архиве отсутствует {name}.csv")
            with source.open(matches[0]) as stream:
                tables[name] = pd.read_csv(stream)
    return tables


def ensure_dir(path: Path) -> Path:
    """Создать каталог, если он ещё не существует, и вернуть его."""
    path.mkdir(parents=True, exist_ok=True)
    return path


def save_figure(fig, path: Path) -> None:
    """Сохранить график в PNG и закрыть фигуру matplotlib."""
    ensure_dir(path.parent)
    fig.savefig(path, dpi=140)
    import matplotlib.pyplot as plt

    plt.close(fig)
