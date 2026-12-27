import pandas as pd
import numpy as np

from sklearn.preprocessing import StandardScaler
from sklearn.cluster import KMeans
from sklearn.metrics import (
    silhouette_score,
    davies_bouldin_score,
    calinski_harabasz_score,
)

from config import (
    CLEAN_DEMOGRAPHY_PATH,
    CLEAN_EMPLOYMENT_PATH,
    MUN_CLUSTERS_PATH,
    CLUSTER_PROFILES_PATH,
)


TARGET_FEATURES = [
    "natural_growth_rate",
    "migration_rate",
]


def load_data():
    """Загрузка демографических данных и данных о занятости."""

    df_dem = pd.read_parquet(CLEAN_DEMOGRAPHY_PATH)
    df_emp = pd.read_parquet(CLEAN_EMPLOYMENT_PATH)

    return df_dem, df_emp


def prepare_demography(df_dem):
    """Расчёт средних демографических показателей за полный период."""

    # Общее количество муниципалитетов
    n_mun = df_dem[
        ["region_name", "mun_name"]
    ].drop_duplicates().shape[0]

    # Годы, в которых представлены все муниципалитеты
    valid_years = (
        df_dem
        .groupby("year")[["region_name", "mun_name"]]
        .apply(lambda x: x.drop_duplicates().shape[0])
        .loc[lambda x: x == n_mun]
        .index
    )

    if len(valid_years) == 0:
        raise ValueError(
            "Не найдено лет с полным набором муниципалитетов."
        )

    print(f"Годы для анализа: {list(valid_years)}")

    df_dem = df_dem[
        df_dem["year"].isin(valid_years)
    ].copy()

    # Средние показатели за полный период
    df_dem_stats = (
        df_dem
        .groupby(["region_name", "mun_name"])[TARGET_FEATURES]
        .mean()
    )

    return df_dem_stats


def prepare_employment(df_emp):
    """Расчёт средних долей занятости по отраслям."""

    df_emp_stats = (
        df_emp
        .groupby(
            ["region_name", "mun_name", "group"]
        )["share_percent"]
        .mean()
        .unstack("group")
    )

    # Отсутствие отрасли в муниципалитете трактуем как нулевую долю
    df_emp_stats = df_emp_stats.fillna(0)

    return df_emp_stats


def combine_features(df_dem_stats, df_emp_stats):
    """Объединение демографических показателей и занятости."""

    print("Демография:", df_dem_stats.shape)
    print("Занятость:", df_emp_stats.shape)

    dem_index = df_dem_stats.index
    emp_index = df_emp_stats.index

    only_dem = dem_index.difference(emp_index)
    only_emp = emp_index.difference(dem_index)
    common = dem_index.intersection(emp_index)

    print(f"\nМуниципалитетов только в демографии: {len(only_dem)}")
    print(f"Муниципалитетов только в занятости: {len(only_emp)}")
    print(f"Совпадающих муниципалитетов: {len(common)}")

    if len(only_dem):
        print("\nЕсть в демографии, но нет в занятости:")
        print(only_dem.tolist()[:30])

    if len(only_emp):
        print("\nЕсть в занятости, но нет в демографии:")
        print(only_emp.tolist()[:30])

    # Объединяем только общие муниципалитеты
    df_combined = df_dem_stats.join(
        df_emp_stats,
        how="inner",
    )

    # Проверка пропусков
    if df_combined.isna().any().any():
        missing = df_combined.isna().sum()
        missing = missing[missing > 0]

        raise ValueError(
            f"В объединённых данных обнаружены пропуски:\n{missing}"
        )

    # Проверка бесконечных значений
    if not np.isfinite(df_combined.select_dtypes(include="number")).all().all():
        raise ValueError(
            "В объединённых данных обнаружены бесконечные значения."
        )

    if df_combined.empty:
        raise ValueError(
            "После объединения демографии и занятости "
            "не осталось муниципалитетов."
        )

    return df_combined


def find_optimal_clusters(X_scaled):
    """Подбор количества кластеров по трём метрикам."""

    results = []

    n_samples = len(X_scaled)
    n_unique = np.unique(X_scaled, axis=0).shape[0]

    max_k = min(5, n_samples - 1, n_unique - 1)

    if max_k < 2:
        raise ValueError(
            "Недостаточно уникальных наблюдений для кластеризации."
        )

    for k in range(2, max_k + 1):

        model = KMeans(
            n_clusters=k,
            random_state=42,
            n_init=20,
        )

        labels = model.fit_predict(X_scaled)

        results.append({
            "k": k,
            "silhouette": silhouette_score(X_scaled, labels),
            "davies_bouldin": davies_bouldin_score(X_scaled, labels),
            "calinski_harabasz": calinski_harabasz_score(
                X_scaled,
                labels,
            ),
        })

    results_df = pd.DataFrame(results)

    # Ранжирование по трём метрикам
    results_df["mean_rank"] = pd.concat(
        [
            results_df["silhouette"].rank(ascending=False),
            results_df["davies_bouldin"].rank(ascending=True),
            results_df["calinski_harabasz"].rank(ascending=False),
        ],
        axis=1,
    ).mean(axis=1)

    optimal_k = int(
        results_df.sort_values("mean_rank").iloc[0]["k"]
    )

    print("\nРезультаты подбора количества кластеров:")
    print(results_df.round(3).to_string(index=False))

    print(f"\nОптимальное количество кластеров: {optimal_k}")

    return optimal_k


def save_results(df_combined):
    """Сохранение номеров кластеров и профилей кластеров."""

    MUN_CLUSTERS_PATH.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    CLUSTER_PROFILES_PATH.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    # Номера кластеров муниципалитетов
    result_df = (
        df_combined
        .reset_index()[
            ["region_name", "mun_name", "cluster_num"]
        ]
    )

    result_df.to_parquet(
        MUN_CLUSTERS_PATH,
        engine="pyarrow",
        compression="zstd",
        index=False,
    )

    # Средние значения признаков по кластерам
    feature_cols = df_combined.select_dtypes(
        include="number"
    ).columns.drop("cluster_num")

    cluster_profiles = (
        df_combined
        .groupby("cluster_num")[feature_cols]
        .mean()
        .round(3)
        .reset_index()
    )

    cluster_profiles.to_parquet(
        CLUSTER_PROFILES_PATH,
        engine="pyarrow",
        compression="zstd",
        index=False,
    )

    print("\nПрофили кластеров:")
    print(cluster_profiles.set_index("cluster_num").T)

    print(f"\nКластеры сохранены: {MUN_CLUSTERS_PATH}")
    print(f"Профили сохранены: {CLUSTER_PROFILES_PATH}")


def process_clustering():
    """Полный процесс кластеризации муниципалитетов."""

    print("Загрузка данных...")
    df_dem, df_emp = load_data()

    print("Подготовка демографических показателей...")
    df_dem_stats = prepare_demography(df_dem)

    print("Подготовка показателей занятости...")
    df_emp_stats = prepare_employment(df_emp)

    print("Объединение признаков...")
    df_combined = combine_features(
        df_dem_stats,
        df_emp_stats,
    )

    print(
        f"\nКоличество муниципалитетов для кластеризации: "
        f"{len(df_combined)}"
    )

    print("Стандартизация признаков...")
    scaler = StandardScaler()

    X_scaled = scaler.fit_transform(df_combined)

    print("Подбор количества кластеров...")
    optimal_k = find_optimal_clusters(X_scaled)

    print("Финальная кластеризация...")

    final_model = KMeans(
        n_clusters=optimal_k,
        random_state=42,
        n_init=20,
    )

    df_combined["cluster_num"] = final_model.fit_predict(X_scaled)

    print("Сохранение результатов...")
    save_results(df_combined)

    print("Кластеризация завершена.")


if __name__ == "__main__":
    process_clustering()