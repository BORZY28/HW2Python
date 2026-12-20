"""Задача A: описательная статистика, визуализация и кластеризация студентов."""

from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.decomposition import PCA
from sklearn.metrics import silhouette_score
from sklearn.preprocessing import StandardScaler

from .common import RESULTS_DIR, ensure_dir, load_course_data, save_figure



def _prepare_tables(tables: dict[str, pd.DataFrame]) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Подготовить даты, возраст студентов и объединённую таблицу оценок."""
    students = tables["students"].copy()
    assignments = tables["assignments"].copy()
    grades = tables["grades"].copy()
    courses = tables["courses"].copy()
    enrollments = tables["enrollments"].copy()

    date_columns = {
        "students": ["birth_date", "enrollment_date"],
        "assignments": ["due_date", "created_date"],
        "grades": ["submission_date", "graded_date"],
        "enrollments": ["enrollment_date"],
    }
    for table_name, columns in date_columns.items():
        for column in columns:
            tables[table_name][column] = pd.to_datetime(tables[table_name][column], errors="coerce")
    students = tables["students"].copy()
    assignments = tables["assignments"].copy()
    grades = tables["grades"].copy()
    enrollments = tables["enrollments"].copy()

    event_dates = pd.concat(
        [enrollments["enrollment_date"], assignments["due_date"], grades["graded_date"]]
    ).dropna()
    reference_date = event_dates.max()
    students["age"] = (reference_date - students["birth_date"]).dt.days / 365.25

    grade_data = grades.merge(
        assignments[["id", "course_id", "title"]].rename(columns={"id": "assignment_id"}),
        on="assignment_id",
        how="left",
    ).merge(
        students[["id", "gpa", "age"]].rename(columns={"id": "student_id"}),
        on="student_id",
        how="left",
    )
    grade_data = grade_data.merge(
        courses[["id", "title"]].rename(columns={"id": "course_id", "title": "course_title"}),
        on="course_id",
        how="left",
    )
    return students, grade_data


def _descriptive_statistics(tables: dict[str, pd.DataFrame], output: Path) -> None:
    """Сохранить описательные статистики и отчёт о пропусках по всем таблицам."""
    stats_frames = []
    missing_frames = []
    for name, frame in tables.items():
        stats = frame.describe(include="all").T
        stats.insert(0, "table", name)
        stats.insert(1, "column", stats.index)
        stats_frames.append(stats.reset_index(drop=True))
        missing = frame.isna().sum().rename("missing_count").to_frame()
        missing.insert(0, "table", name)
        missing.insert(1, "column", missing.index)
        missing["missing_percent"] = missing["missing_count"] / max(len(frame), 1) * 100
        missing_frames.append(missing.reset_index(drop=True))
    descriptive = pd.concat(stats_frames, ignore_index=True)
    descriptive.to_csv(output / "descriptive_statistics.csv", index=False)
    pd.concat(missing_frames, ignore_index=True).to_csv(output / "missing_values.csv", index=False)


def _distribution_plots(data: pd.DataFrame, label: str, output: Path) -> None:
    """Построить гистограммы и boxplot для оценок, GPA и возраста."""
    columns = ["grade_percentage", "gpa", "age"]
    fig, axes = plt.subplots(2, 3, figsize=(15, 8))
    for index, column in enumerate(columns):
        values = data[column].dropna()
        axes[0, index].hist(values, bins="auto", color="steelblue", edgecolor="white")
        axes[0, index].set_title(f"{label}: {column}")
        axes[1, index].boxplot(values, vert=False)
        axes[1, index].set_title(f"{label}: boxplot {column}")
    fig.subplots_adjust(wspace=0.3, hspace=0.35)
    save_figure(fig, output / f"distributions_{_safe_name(label)}.png")


def _safe_name(value: str) -> str:
    """Преобразовать название в безопасную часть имени файла."""
    return "".join(char if char.isalnum() else "_" for char in value).strip("_").lower()


def _correlation_plots(data: pd.DataFrame, courses: pd.DataFrame, output: Path) -> None:
    """Построить матрицы корреляций оценки, GPA и возраста по курсам и в целом."""
    columns = ["grade_percentage", "gpa", "age"]
    groups = [(str(row.title), data[data["course_id"] == row.id]) for row in courses.itertuples()]
    groups.append(("Все курсы", data))
    for title, subset in groups:
        corr = subset[columns].corr()
        fig, ax = plt.subplots(figsize=(5.5, 4.5))
        image = ax.imshow(corr.to_numpy(), cmap="coolwarm", vmin=-1, vmax=1)
        ax.set_xticks(range(len(columns)), labels=columns, rotation=25, ha="right")
        ax.set_yticks(range(len(columns)), labels=columns)
        for row in range(len(columns)):
            for column in range(len(columns)):
                ax.text(column, row, f"{corr.iloc[row, column]:.2f}", ha="center", va="center")
        fig.colorbar(image, ax=ax, label="Корреляция")
        ax.set_title(f"Корреляции: {title}")
        save_figure(fig, output / f"correlation_{_safe_name(title)}.png")


def _cluster_course(
    course_id: int, course_title: str, assignments: pd.DataFrame, grades: pd.DataFrame, output: Path
) -> dict | None:
    """Кластеризовать студентов курса по векторам оценок и сохранить графики/сводки."""
    course_assignments = assignments[assignments["course_id"] == course_id].sort_values("id")
    if course_assignments.empty:
        return None
    course_grades = grades[grades["assignment_id"].isin(course_assignments["id"])]
    matrix = course_grades.pivot_table(
        index="student_id", columns="assignment_id", values="grade_percentage", aggfunc="mean"
    ).reindex(columns=course_assignments["id"])
    matrix = matrix.dropna(how="all").apply(lambda column: column.fillna(column.mean()), axis=0)
    if len(matrix) < 3 or matrix.shape[1] < 2:
        return None

    course_dir = ensure_dir(output / _safe_name(course_title))
    similarity = matrix.T.corr().fillna(0)
    similarity = similarity.copy()
    similarity_array = similarity.to_numpy(copy=True)
    np.fill_diagonal(similarity_array, 1)

    similarity = pd.DataFrame(
        similarity_array,
        index=similarity.index,
        columns=similarity.columns,
    )
    fig, ax = plt.subplots(figsize=(8, 7))
    image = ax.imshow(
        similarity.to_numpy(), cmap="coolwarm", vmin=-1, vmax=1,
        interpolation="nearest", aspect="auto"
    )
    ax.set(
        title=f"Корреляционная схожесть студентов: {course_title}",
        xlabel="Студент", ylabel="Студент"
    )
    ax.set_xticks([])
    ax.set_yticks([])
    fig.colorbar(image, ax=ax, label="Коэффициент корреляции")
    save_figure(fig, course_dir / "similarity_matrix.png")
    similarity.to_csv(course_dir / "similarity_matrix.csv")

    scaled = StandardScaler().fit_transform(matrix)
    max_k = min(8, len(matrix) - 1)
    k_values = list(range(1, max_k + 1))
    inertias = [
        KMeans(n_clusters=k, random_state=42, n_init=20).fit(scaled).inertia_
        for k in k_values
    ]
    fig, ax = plt.subplots(figsize=(6, 4))
    ax.plot(k_values, inertias, marker="o")
    ax.set(
        xticks=k_values, xlabel="Количество кластеров k", ylabel="Inertia",
        title=f"Метод локтя: {course_title}"
    )
    save_figure(fig, course_dir / "elbow_method.png")

    candidate_scores = {}
    for k in range(2, min(max_k, len(matrix) - 1) + 1):
        labels = KMeans(n_clusters=k, random_state=42, n_init=20).fit_predict(scaled)
        if len(set(labels)) > 1:
            candidate_scores[k] = silhouette_score(scaled, labels)
    if len(k_values) >= 3 and max(inertias) > min(inertias):
        normalized_x = np.asarray(k_values, dtype=float)
        normalized_x = (normalized_x - normalized_x.min()) / (
            normalized_x.max() - normalized_x.min()
        )
        normalized_y = (np.asarray(inertias) - min(inertias)) / (max(inertias) - min(inertias))
        elbow_distances = np.abs(normalized_y - (1 - normalized_x)) / np.sqrt(2)
        elbow_k = int(k_values[int(np.argmax(elbow_distances))])
    else:
        elbow_k = 1
    best_k = elbow_k
    if best_k < 2:
        best_k = max(candidate_scores, key=candidate_scores.get) if candidate_scores else 1
    model = KMeans(n_clusters=best_k, random_state=42, n_init=20)
    labels = model.fit_predict(scaled)
    clustered = matrix.copy()
    clustered["cluster"] = labels
    profile_rows = []
    for cluster_id, cluster_frame in clustered.groupby("cluster"):
        grade_values = cluster_frame.drop(columns="cluster").to_numpy().ravel()
        profile_rows.append({
            "cluster": int(cluster_id),
            "student_count": len(cluster_frame),
            "mean_grade": float(np.mean(grade_values)),
            "std_grade": float(np.std(grade_values, ddof=1)) if len(grade_values) > 1 else 0.0,
        })
    profile = pd.DataFrame(profile_rows).set_index("cluster")
    all_grade_stats = clustered.drop(columns="cluster").agg(["mean", "std"]).T
    all_grade_stats.to_csv(course_dir / "assignment_grade_statistics.csv")
    profile.to_csv(course_dir / "cluster_summary.csv")
    clustered.to_csv(course_dir / "student_clusters.csv")
    silhouette_value = candidate_scores.get(best_k)
    conclusion = (
        f"Метод локтя указывает на k={elbow_k}. "
        f"Для итоговой кластеризации использовано k={best_k}. "
        "Silhouette score для выбранного решения: "
        f"{silhouette_value if silhouette_value is not None else 'не рассчитывался'}."
    )
    (course_dir / "clustering_conclusion.txt").write_text(conclusion, encoding="utf-8")

    pca = PCA(n_components=2)
    coordinates = pca.fit_transform(scaled)
    pca_data = pd.DataFrame(coordinates, columns=["PC1", "PC2"], index=matrix.index)
    pca_data["cluster"] = labels
    fig, ax = plt.subplots(figsize=(8, 6))
    for cluster_id in sorted(pca_data["cluster"].unique()):
        selected = pca_data[pca_data["cluster"] == cluster_id]
        ax.scatter(selected["PC1"], selected["PC2"], s=35, label=f"Кластер {cluster_id}")
    ax.set_title(f"PCA-проекция кластеров: {course_title}")
    ax.set_xlabel("PC1")
    ax.set_ylabel("PC2")
    ax.legend()
    save_figure(fig, course_dir / "pca_clusters.png")

    mean_by_cluster = clustered.groupby("cluster")[list(matrix.columns)].mean().T
    assignment_titles = course_assignments.set_index("id")["title"]
    mean_by_cluster.index = [str(assignment_titles.loc[idx]) for idx in mean_by_cluster.index]
    fig, ax = plt.subplots(figsize=(11, 5))
    for cluster_id in mean_by_cluster.columns:
        ax.plot(
            mean_by_cluster.index, mean_by_cluster[cluster_id], marker="o",
            label=f"Кластер {cluster_id}"
        )
    ax.set(
        title=f"Средняя оценка по заданиям и кластерам: {course_title}",
        xlabel="Задание", ylabel="Средняя оценка, %"
    )
    ax.tick_params(axis="x", rotation=35)
    ax.legend()
    save_figure(fig, course_dir / "cluster_assignment_profiles.png")
    return {
        "course": course_title,
        "students": len(matrix),
        "elbow_k": elbow_k,
        "clusters": best_k,
        "silhouette": silhouette_value,
    }


def run_task_a(data_path: Path | None = None, output_dir: Path | None = None) -> None:
    """Выполнить все пункты задачи A и сохранить результаты в каталог results/task_a."""
    output = ensure_dir(output_dir or RESULTS_DIR / "task_a")
    tables = load_course_data(data_path)
    _descriptive_statistics(tables, output)
    students, grade_data = _prepare_tables(tables)
    for course in tables["courses"].itertuples():
        _distribution_plots(grade_data[grade_data["course_id"] == course.id], course.title, output)
    _distribution_plots(grade_data, "Все курсы", output)
    _correlation_plots(grade_data, tables["courses"], output)

    cluster_summaries = []
    for course in tables["courses"].itertuples():
        result = _cluster_course(
            course.id, course.title, tables["assignments"], tables["grades"], output
        )
        if result:
            cluster_summaries.append(result)
    pd.DataFrame(cluster_summaries).to_csv(output / "clustering_overview.csv", index=False)
    print(f"Задача A завершена. Результаты: {output}")
    print(f"Студентов: {len(students)}, оценок: {len(grade_data)}")
