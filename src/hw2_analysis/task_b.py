"""Задача B: очистка транзакций, анализ расходов и прогноз баланса."""

from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from .common import DATA_DIR, RESULTS_DIR, ensure_dir, save_figure

DAYS = ["Понедельник", "Вторник", "Среда", "Четверг", "Пятница", "Суббота", "Воскресенье"]


def load_and_clean_transactions(source: Path) -> tuple[pd.DataFrame, dict]:
    """Загрузить транзакции, удалить неполные строки, некорректные записи и IQR-выбросы."""
    raw = pd.read_csv(source)
    required = {"ВРЕМЯ", "СУММА", "КАТЕГОРИЯ"}
    if not required.issubset(raw.columns):
        raise ValueError(f"В файле должны быть столбцы: {', '.join(sorted(required))}")
    frame = raw.copy()
    frame["ВРЕМЯ"] = pd.to_datetime(frame["ВРЕМЯ"], errors="coerce")
    frame["СУММА"] = pd.to_numeric(frame["СУММА"], errors="coerce")
    initial_count = len(frame)
    date_min, date_max = frame["ВРЕМЯ"].min(), frame["ВРЕМЯ"].max()
    missing = frame.isna().sum().to_dict()
    frame = frame.dropna(subset=["ВРЕМЯ", "СУММА", "КАТЕГОРИЯ"]).copy()
    frame["КАТЕГОРИЯ"] = frame["КАТЕГОРИЯ"].astype(str).str.strip()
    frame = frame[(frame["КАТЕГОРИЯ"] != "") & np.isfinite(frame["СУММА"]) & (frame["СУММА"] != 0)]
    valid_count = len(frame)
    q1, q3 = frame["СУММА"].quantile([0.25, 0.75])
    iqr = q3 - q1
    lower, upper = q1 - 1.5 * iqr, q3 + 1.5 * iqr
    outlier_mask = ~frame["СУММА"].between(lower, upper)
    outlier_count = int(outlier_mask.sum())
    frame = frame.loc[~outlier_mask].copy()
    report = {
        "source_rows": initial_count,
        "date_from": str(date_min),
        "date_to": str(date_max),
        "missing_values": missing,
        "removed_invalid_rows": initial_count - valid_count,
        "iqr_lower_bound": float(lower),
        "iqr_upper_bound": float(upper),
        "removed_outliers": outlier_count,
        "clean_rows": len(frame),
        "clean_date_from": str(frame["ВРЕМЯ"].min()),
        "clean_date_to": str(frame["ВРЕМЯ"].max()),
        "cleaning_explanation": (
            "Строки без даты, суммы или категории, с пустой категорией, нулевой/нечисловой "
            "суммой исключены как непригодные для временного анализа. Выбросы суммы удалены "
            "по правилу 1.5 IQR, как прямо требуется заданием."
        ),
    }
    frame = frame.sort_values("ВРЕМЯ").reset_index(drop=True)
    return frame, report


def _save_daily_balance(
    frame: pd.DataFrame, output: Path
) -> tuple[pd.DataFrame, np.ndarray, np.ndarray, int, np.ndarray, float, float]:
    """Рассчитать дневной баланс, подобрать прямую и полином по методу локтя."""
    daily = frame.set_index("ВРЕМЯ")["СУММА"].resample("D").sum().to_frame("net_change")
    daily["balance"] = daily["net_change"].cumsum()
    daily = daily.reset_index()
    daily["t"] = (daily["ВРЕМЯ"] - daily["ВРЕМЯ"].min()).dt.days.astype(float)
    x = daily["t"].to_numpy()
    y = daily["balance"].to_numpy()
    x_center = float(x.mean())
    x_scale = float(x.std()) or 1.0
    z = (x - x_center) / x_scale
    linear = np.polyfit(z, y, 1)
    degrees = list(range(1, min(8, max(2, len(z) - 1)) + 1))
    polynomial_models = {degree: np.polyfit(z, y, degree) for degree in degrees}
    errors = [float(np.mean((y - np.polyval(polynomial_models[d], z)) ** 2)) for d in degrees]
    if len(degrees) >= 3 and max(errors) > min(errors):
        normalized_degrees = np.asarray(degrees, dtype=float)
        normalized_degrees = (normalized_degrees - normalized_degrees.min()) / (
            normalized_degrees.max() - normalized_degrees.min()
        )
        normalized_errors = (np.asarray(errors) - min(errors)) / (max(errors) - min(errors))
        elbow_distances = np.abs(normalized_errors - (1 - normalized_degrees)) / np.sqrt(2)
        selected_degree = int(degrees[int(np.argmax(elbow_distances))])
    else:
        selected_degree = degrees[0]
    polynomial = polynomial_models[selected_degree]
    elbow = pd.DataFrame({"degree": degrees, "mse": errors})
    elbow.to_csv(output / "polynomial_elbow.csv", index=False)
    fig, ax = plt.subplots(figsize=(7, 4))
    ax.plot(degrees, errors, marker="o")
    ax.set(
        xticks=degrees, xlabel="Степень полинома", ylabel="MSE",
        title="Метод локтя для выбора степени полинома"
    )
    save_figure(fig, output / "polynomial_elbow.png")
    return daily, linear, polynomial, selected_degree, x, x_center, x_scale


def run_task_b(data_path: Path | None = None, output_dir: Path | None = None) -> None:
    """Выполнить все пункты задачи B и сохранить таблицы, графики и прогнозы."""
    source = data_path or DATA_DIR / "transactions.csv"
    output = ensure_dir(output_dir or RESULTS_DIR / "task_b")
    transactions, cleaning_report = load_and_clean_transactions(source)
    (output / "cleaning_report.json").write_text(
        pd.Series(cleaning_report).to_json(force_ascii=False, indent=2), encoding="utf-8"
    )
    transactions.to_csv(output / "transactions_clean.csv", index=False)
    transactions["СУММА"].describe().to_frame("СУММА").to_csv(output / "amount_statistics.csv")

    tx = transactions.copy()
    monthly = tx.set_index("ВРЕМЯ").assign(
        income=lambda data: data["СУММА"].clip(lower=0),
        expense=lambda data: (-data["СУММА"]).clip(lower=0),
    )[["income", "expense"]].resample("MS").sum()
    monthly["year"] = monthly.index.year
    yearly = monthly.groupby("year")[["income", "expense"]].mean()
    monthly.to_csv(output / "monthly_income_expense.csv")
    yearly.to_csv(output / "monthly_income_expense_by_year.csv")
    fig, ax = plt.subplots(figsize=(10, 5))
    yearly.plot(kind="bar", ax=ax)
    ax.set(title="Среднемесячные доходы и расходы по годам", xlabel="Год", ylabel="Рубли в месяц")
    ax.tick_params(axis="x", rotation=0)
    save_figure(fig, output / "monthly_income_expense_by_year.png")

    tx["weekday"] = tx["ВРЕМЯ"].dt.dayofweek.map(dict(enumerate(DAYS)))
    tx["hour"] = tx["ВРЕМЯ"].dt.hour
    expenses = tx[tx["СУММА"] < 0].assign(expense=lambda data: -data["СУММА"])
    hourly = expenses.pivot_table(
        index="hour", columns="weekday", values="expense", aggfunc="mean"
    ).reindex(
        index=range(24), columns=DAYS
    )
    hourly.to_csv(output / "hourly_expenses_by_weekday.csv")
    fig, ax = plt.subplots(figsize=(12, 6))
    hourly.plot(marker="o", ax=ax)
    ax.set(
        title="Средние расходы по часам и дням недели", xlabel="Час",
        ylabel="Средний расход, руб.", xticks=range(24)
    )
    save_figure(fig, output / "hourly_expenses_by_weekday.png")

    income = tx[tx["СУММА"] > 0].pivot_table(
        index="weekday", columns="КАТЕГОРИЯ", values="СУММА", aggfunc="mean"
    ).reindex(DAYS)
    expense = expenses.assign(expense=lambda data: -data["СУММА"]).pivot_table(
        index="weekday", columns="КАТЕГОРИЯ", values="expense", aggfunc="mean"
    ).reindex(DAYS)
    income.to_csv(output / "income_heatmap_data.csv")
    expense.to_csv(output / "expense_heatmap_data.csv")
    for name, matrix, cmap, title in [
        ("income_heatmap", income, "Greens", "Средний доход по категориям и дням недели"),
        ("expense_heatmap", expense, "Reds", "Средний расход по категориям и дням недели"),
    ]:
        fig, ax = plt.subplots(figsize=(max(10, len(matrix.columns) * 0.65), 5))
        image = ax.imshow(matrix.to_numpy(), cmap=cmap, aspect="auto", interpolation="nearest")
        ax.set_xticks(range(len(matrix.columns)), labels=matrix.columns, rotation=45, ha="right")
        ax.set_yticks(range(len(matrix.index)), labels=matrix.index)
        ax.set(title=title, xlabel="Категория", ylabel="День недели")
        fig.colorbar(image, ax=ax, label="Средняя сумма, руб.")
        save_figure(fig, output / f"{name}.png")

    daily, linear, polynomial, degree, x, x_center, x_scale = _save_daily_balance(tx, output)
    y = daily["balance"].to_numpy()
    z = (x - x_center) / x_scale
    linear_y = np.polyval(linear, z)
    polynomial_y = np.polyval(polynomial, z)
    last_date = daily["ВРЕМЯ"].max()
    future_dates = [last_date + pd.DateOffset(years=year) for year in (1, 2, 3, 4)]
    future_t = np.array([(date - daily["ВРЕМЯ"].min()).days for date in future_dates], dtype=float)
    future_z = (future_t - x_center) / x_scale
    forecast = pd.DataFrame({
        "horizon": ["1 год", "2 года", "3 года", "4 года"],
        "date": future_dates,
        "linear_forecast": np.polyval(linear, future_z),
        f"polynomial_degree_{degree}_forecast": np.polyval(polynomial, future_z),
    })
    forecast.to_csv(output / "balance_forecast.csv", index=False)
    daily.to_csv(output / "daily_balance.csv", index=False)
    equation = (
        f"Линейная модель: balance(z) = {linear[0]:.10g} * z + {linear[1]:.10g}\n"
        f"Полином степени {degree} от z:\n{np.poly1d(polynomial)}\n"
        f"z = (t - {x_center:.6g}) / {x_scale:.6g}; t — число дней от первой даты ряда.\n"
        "Баланс — накопленная сумма транзакций. Для численной устойчивости время стандартизировано."
    )
    (output / "model_equations.txt").write_text(equation, encoding="utf-8")

    fig, ax = plt.subplots(figsize=(13, 6))
    ax.plot(daily["ВРЕМЯ"], y, label="Фактический баланс")
    ax.plot(daily["ВРЕМЯ"], linear_y, label="Линейная аппроксимация")
    ax.plot(daily["ВРЕМЯ"], polynomial_y, label=f"Полином степени {degree}")
    ax.set(title="Динамика баланса счёта", xlabel="Дата", ylabel="Баланс, руб.")
    ax.legend()
    save_figure(fig, output / "daily_balance_models.png")

    fig, ax = plt.subplots(figsize=(13, 6))
    ax.plot(daily["ВРЕМЯ"], y, label="Исторический баланс")
    ax.plot(daily["ВРЕМЯ"], linear_y, label="Линейная модель")
    ax.plot(daily["ВРЕМЯ"], polynomial_y, label=f"Полином степени {degree}")
    ax.plot(future_dates, forecast["linear_forecast"], "o--", label="Линейный прогноз")
    ax.plot(
        future_dates, forecast[f"polynomial_degree_{degree}_forecast"],
        "o--", label="Полиномиальный прогноз"
    )
    ax.axvline(last_date, color="gray", linestyle=":")
    ax.set(title="Прогноз баланса на 1–4 года", xlabel="Дата", ylabel="Баланс, руб.")
    ax.legend()
    save_figure(fig, output / "balance_forecast.png")

    hypotheses = (
        "Гипотезы по почасовым расходам:\n"
        "1. Расходы на питание могут быть выше в дневные и вечерние часы, "
        "совпадающие с основными приёмами пищи.\n"
        "2. Почасовой профиль выходных может отличаться от будней из-за изменения "
        "распорядка и досуговых расходов.\n\n"
        "Гипотезы по тепловым картам:\n"
        "1. Доходы могут концентрироваться в отдельных днях недели из-за регулярного "
        "графика поступлений.\n"
        "2. Средние расходы по категориям могут быть распределены неравномерно: "
        "регулярные покупки ожидаются в будни, досуг — ближе к выходным.\n\n"
        "Это проверяемые гипотезы, а не причинно-следственные выводы."
    )
    (output / "hypotheses.txt").write_text(hypotheses, encoding="utf-8")
    print(
        f"Задача B завершена. Диапазон: {cleaning_report['date_from']} — "
        f"{cleaning_report['date_to']}"
    )
    print(
        f"Оставлено транзакций: {len(tx)} из {cleaning_report['source_rows']} "
        "исходных строк (см. cleaning_report.json)"
    )
    print(f"Прогнозы и графики сохранены: {output}")
