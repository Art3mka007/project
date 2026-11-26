"""Анализ датасета мероприятий афиши (Pandas, NumPy, Matplotlib).

Этапы исследования:
1. Загрузка и первичное изучение датасета (пропуски, дубликаты, выбросы).
2. Очистка и подготовка данных (нормализация категорий, фильтрация выбросов,
   импутация пропусков медианой по группе, генерация признаков).
3. Визуализация 4 графиков с помощью Matplotlib.
4. Проверка двух статистических гипотез средствами Pandas и NumPy.
"""

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import matplotlib
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

matplotlib.use("Agg")

BASE_DIR = Path(__file__).resolve().parent.parent
DEFAULT_DATASET_PATH = BASE_DIR / "data" / "events_afisha_dataset.csv"
DEFAULT_OUTPUT_DIR = BASE_DIR / "analysis" / "output"


@dataclass(frozen=True)
class CleaningReport:
    """Отчёт об очистке и подготовке набора данных."""

    raw_rows: int
    duplicates_removed: int
    outliers_removed: int
    imputed_prices: int
    imputed_ratings: int
    clean_rows: int


@dataclass(frozen=True)
class HypothesisResult:
    """Результат проверки статистической гипотезы."""

    name: str
    statistic_name: str
    statistic_value: float
    p_value_approx: float
    confirmed: bool
    summary: str


def _normal_cdf_two_tailed(z_score: float) -> float:
    """Вычисляет приближённое двустороннее p-value через нормальное распр."""
    abs_z = abs(float(z_score))
    # Аппроксимация Абрамовица–Стегуна для нормальной CDF.
    t = 1.0 / (1.0 + 0.2316419 * abs_z)
    poly = t * (
        0.319381530
        + t * (
            -0.356563782
            + t * (1.781477937 + t * (-1.821255978 + t * 1.330274429))
        )
    )
    tail = (1.0 / np.sqrt(2.0 * np.pi)) * np.exp(-0.5 * abs_z * abs_z) * poly
    return float(min(1.0, max(0.0, 2.0 * tail)))


def load_and_clean_dataset(
    csv_path: Path = DEFAULT_DATASET_PATH,
) -> tuple[pd.DataFrame, CleaningReport]:
    """Загружает CSV-датасет, очищает от дубликатов, шума и пропусков."""
    df_raw = pd.read_csv(csv_path, encoding="utf-8")
    raw_rows = len(df_raw)

    df = df_raw.copy()
    # 1. Нормализация строковых столбцов (удаление пробелов и единый регистр).
    for col in ("city", "category", "age_limit"):
        df[col] = df[col].astype(str).str.strip()
    df["category"] = df["category"].str.capitalize()
    df["city"] = df["city"].str.title()
    df["city"] = df["city"].replace({"Санкт-петербург": "Санкт-Петербург"})

    # 2. Удаление дубликатов по уникальному event_id / полному совпадению.
    before_dedup = len(df)
    df = df.drop_duplicates(subset=["event_id", "event_date", "title"])
    duplicates_removed = before_dedup - len(df)

    # 3. Преобразование типов и удаление невозможных выбросов.
    df["event_date"] = pd.to_datetime(df["event_date"], errors="coerce")
    for num_col in (
        "price_rub",
        "duration_min",
        "rating",
        "occupancy_pct",
        "reviews_count",
    ):
        df[num_col] = pd.to_numeric(df[num_col], errors="coerce")

    valid_mask = (
        df["event_date"].notna()
        & (df["duration_min"].between(30, 360))
        & (df["occupancy_pct"].between(5, 100))
        & (df["price_rub"].isna() | df["price_rub"].between(0, 15000))
        & (df["rating"].isna() | df["rating"].between(1.0, 10.0))
    )
    outliers_removed = int((~valid_mask).sum())
    df = df.loc[valid_mask].copy()

    # 4. Заполнение пропусков медианой внутри категории.
    imputed_prices = int(df["price_rub"].isna().sum())
    imputed_ratings = int(df["rating"].isna().sum())
    df["price_rub"] = df["price_rub"].fillna(
        df.groupby("category")["price_rub"].transform("median")
    )
    df["rating"] = df["rating"].fillna(
        df.groupby("category")["rating"].transform("median")
    )
    df["price_rub"] = df["price_rub"].fillna(df["price_rub"].median())
    df["rating"] = df["rating"].fillna(df["rating"].median())

    # 5. Новые аналитические признаки.
    df["day_of_week"] = df["event_date"].dt.day_name()
    df["is_weekend"] = df["event_date"].dt.dayofweek >= 5
    df["price_per_hour"] = np.round(
        df["price_rub"] / (df["duration_min"] / 60.0), 2
    )

    report = CleaningReport(
        raw_rows=raw_rows,
        duplicates_removed=duplicates_removed,
        outliers_removed=outliers_removed,
        imputed_prices=imputed_prices,
        imputed_ratings=imputed_ratings,
        clean_rows=len(df),
    )
    return df.reset_index(drop=True), report


def compute_summary_stats(df: pd.DataFrame) -> dict[str, Any]:
    """Вычисляет описательную статистику по категориям и городам в Pandas."""
    by_category = (
        df.groupby("category")[["price_rub", "rating", "occupancy_pct"]]
        .agg(["count", "mean", "median", "std"])
        .round(2)
    )
    by_city = (
        df.groupby("city")[["price_rub", "rating", "occupancy_pct"]]
        .agg(["count", "mean", "median"])
        .round(2)
    )
    return {
        "describe": df[
            ["price_rub", "duration_min", "rating", "occupancy_pct"]
        ].describe().round(2),
        "by_category": by_category,
        "by_city": by_city,
    }


def test_hypotheses(df: pd.DataFrame) -> list[HypothesisResult]:
    """Проверяет две статистические гипотезы средствами Pandas и NumPy."""
    results: list[HypothesisResult] = []

    # Гипотеза 1: корреляция между рейтингом мероприятия и заполняемостью зала.
    corr_pearson = float(
        df["rating"].corr(df["occupancy_pct"], method="pearson")
    )
    corr_spearman = float(
        df["rating"].corr(df["occupancy_pct"], method="spearman")
    )
    n_obs = len(df)
    denom = max(1e-12, 1.0 - corr_pearson**2)
    t_stat = corr_pearson * np.sqrt((n_obs - 2) / denom)
    p_val_corr = _normal_cdf_two_tailed(float(t_stat))
    confirmed_h1 = p_val_corr < 0.05 and corr_pearson > 0
    results.append(
        HypothesisResult(
            name=(
                "H1: Чем выше рейтинг мероприятия, тем выше "
                "заполняемость зала"
            ),
            statistic_name="Коэффициент Пирсона r (и Спирмена)",
            statistic_value=round(corr_pearson, 4),
            p_value_approx=round(p_val_corr, 6),
            confirmed=confirmed_h1,
            summary=(
                f"Пирсон r = {corr_pearson:.4f}, Спирмен rho = "
                f"{corr_spearman:.4f}, t = {t_stat:.2f}, "
                f"p ≈ {p_val_corr:.6f}. "
                + (
                    "Гипотеза подтверждена (p < 0.05)."
                    if confirmed_h1
                    else "Статистически значимая связь не выявлена."
                )
            ),
        )
    )

    # Гипотеза 2: в выходные дни средняя цена билета выше, чем в будни.
    weekend_prices = df.loc[df["is_weekend"], "price_rub"].to_numpy()
    weekday_prices = df.loc[~df["is_weekend"], "price_rub"].to_numpy()
    mean_we = float(np.mean(weekend_prices))
    mean_wd = float(np.mean(weekday_prices))
    se_diff = float(
        np.sqrt(
            np.var(weekend_prices, ddof=1) / len(weekend_prices)
            + np.var(weekday_prices, ddof=1) / len(weekday_prices)
        )
    )
    z_stat = (mean_we - mean_wd) / max(1e-12, se_diff)
    p_val_mean = _normal_cdf_two_tailed(z_stat)
    confirmed_h2 = p_val_mean < 0.05 and mean_we > mean_wd
    results.append(
        HypothesisResult(
            name=(
                "H2: Средняя стоимость билетов на выходные дни "
                "выше, чем в будни"
            ),
            statistic_name="Z-статистика Уэлча (разность средних)",
            statistic_value=round(float(z_stat), 4),
            p_value_approx=round(p_val_mean, 6),
            confirmed=confirmed_h2,
            summary=(
                f"Средняя цена (выходные) = {mean_we:.1f} руб., "
                f"(будни) = {mean_wd:.1f} руб., z = {z_stat:.2f}, "
                f"p ≈ {p_val_mean:.6f}. "
                + (
                    "Гипотеза подтверждена (p < 0.05)."
                    if confirmed_h2
                    else "Различие статистически незначимо."
                )
            ),
        )
    )

    return results


def build_visualizations(
    df: pd.DataFrame, output_dir: Path = DEFAULT_OUTPUT_DIR
) -> list[Path]:
    """Строит и сохраняет 4 графика Matplotlib для исследования данных."""
    output_dir.mkdir(parents=True, exist_ok=True)
    saved_paths: list[Path] = []

    # 1. Гистограмма распределения цен на билеты.
    fig, ax = plt.subplots(figsize=(8, 5))
    ax.hist(
        df["price_rub"],
        bins=24,
        color="#3b82f6",
        edgecolor="#1e3a8a",
        alpha=0.8,
    )
    ax.axvline(
        df["price_rub"].mean(),
        color="#dc2626",
        linestyle="--",
        linewidth=1.8,
        label=f"Среднее: {df['price_rub'].mean():.0f} руб.",
    )
    ax.axvline(
        df["price_rub"].median(),
        color="#16a34a",
        linestyle=":",
        linewidth=2.0,
        label=f"Медиана: {df['price_rub'].median():.0f} руб.",
    )
    ax.set_title("Распределение стоимости билетов на мероприятия")
    ax.set_xlabel("Цена билета, руб.")
    ax.set_ylabel("Количество мероприятий")
    ax.grid(axis="y", alpha=0.3)
    ax.legend()
    p1 = output_dir / "01_price_histogram.png"
    fig.tight_layout()
    fig.savefig(p1, dpi=150)
    plt.close(fig)
    saved_paths.append(p1)

    # 2. Диаграмма размаха (Boxplot): цена билета по категориям.
    fig, ax = plt.subplots(figsize=(8, 5))
    categories = sorted(df["category"].unique())
    grouped_prices = [
        df.loc[df["category"] == cat, "price_rub"].to_numpy()
        for cat in categories
    ]
    ax.boxplot(grouped_prices, labels=categories, patch_artist=True)
    ax.set_title("Сравнение стоимости билетов по категориям")
    ax.set_xlabel("Категория мероприятия")
    ax.set_ylabel("Цена билета, руб.")
    ax.grid(axis="y", alpha=0.3)
    p2 = output_dir / "02_price_by_category_boxplot.png"
    fig.tight_layout()
    fig.savefig(p2, dpi=150)
    plt.close(fig)
    saved_paths.append(p2)

    # 3. Столбчатая диаграмма: средняя заполняемость по городам и типу дня.
    pivot_occ = (
        df.groupby(["city", "is_weekend"])["occupancy_pct"]
        .mean()
        .unstack(fill_value=0)
    )
    fig, ax = plt.subplots(figsize=(9, 5))
    x = np.arange(len(pivot_occ.index))
    width = 0.36
    ax.bar(
        x - width / 2,
        pivot_occ.get(False, pd.Series(0, index=pivot_occ.index)),
        width,
        label="Будни",
        color="#64748b",
    )
    ax.bar(
        x + width / 2,
        pivot_occ.get(True, pd.Series(0, index=pivot_occ.index)),
        width,
        label="Выходные",
        color="#2563eb",
    )
    ax.set_title("Средняя заполняемость залов по городам")
    ax.set_xticks(x)
    ax.set_xticklabels(pivot_occ.index, rotation=15)
    ax.set_ylabel("Заполняемость, %")
    ax.set_ylim(0, 105)
    ax.grid(axis="y", alpha=0.3)
    ax.legend()
    p3 = output_dir / "03_city_occupancy_bar.png"
    fig.tight_layout()
    fig.savefig(p3, dpi=150)
    plt.close(fig)
    saved_paths.append(p3)

    # 4. Диаграмма рассеяния (Scatter) и тренд: рейтинг vs заполняемость.
    fig, ax = plt.subplots(figsize=(8, 5))
    x_vals = df["rating"].to_numpy()
    y_vals = df["occupancy_pct"].to_numpy()
    ax.scatter(x_vals, y_vals, alpha=0.65, color="#0284c7", label="События")
    slope, intercept = np.polyfit(x_vals, y_vals, 1)
    x_line = np.linspace(x_vals.min(), x_vals.max(), 100)
    ax.plot(
        x_line,
        slope * x_line + intercept,
        color="#dc2626",
        linewidth=2.0,
        label=f"Тренд: y = {slope:.2f}x + {intercept:.2f}",
    )
    ax.set_title("Зависимость заполняемости зала от рейтинга мероприятия")
    ax.set_xlabel("Рейтинг (1–10)")
    ax.set_ylabel("Заполняемость зала, %")
    ax.grid(alpha=0.3)
    ax.legend()
    p4 = output_dir / "04_rating_vs_occupancy_scatter.png"
    fig.tight_layout()
    fig.savefig(p4, dpi=150)
    plt.close(fig)
    saved_paths.append(p4)

    return saved_paths


def run_full_analysis(
    csv_path: Path = DEFAULT_DATASET_PATH,
    output_dir: Path = DEFAULT_OUTPUT_DIR,
) -> None:
    """Выполняет полный цикл анализа данных и печатает отчёт в консоль."""
    df, report = load_and_clean_dataset(csv_path)
    stats = compute_summary_stats(df)
    hypotheses = test_hypotheses(df)
    charts = build_visualizations(df, output_dir)

    print("=== Отчёт об очистке датасета ===")
    print(f"Исходных строк: {report.raw_rows}")
    print(f"Удалено дубликатов: {report.duplicates_removed}")
    print(f"Удалено выбросов: {report.outliers_removed}")
    print(f"Заполнено пропусков (цена): {report.imputed_prices}")
    print(f"Заполнено пропусков (рейтинг): {report.imputed_ratings}")
    print(f"Итоговых строк: {report.clean_rows}\n")

    print("=== Описательная статистика ===")
    print(stats["describe"], "\n")

    print("=== Проверка статистических гипотез ===")
    for hyp in hypotheses:
        print(f"- {hyp.name}")
        print(f"  {hyp.summary}")

    print("\n=== Сохранённые графики ===")
    for path in charts:
        print(f"- {path}")


if __name__ == "__main__":
    run_full_analysis()
