import pandas as pd
import numpy as np

from sklearn.preprocessing import StandardScaler
from sklearn.cluster import KMeans
from sklearn.metrics import (
    silhouette_score,
    davies_bouldin_score,
    calinski_harabasz_score
)

from .config import PROCESSED_DATA_DIR


TARGET_FEATURES = ['natural_growth_rate', 'migration_rate']


def load_data():
    """Загрузка демографических данных и данных о занятости."""

    df_dem = pd.read_parquet(
        PROCESSED_DATA_DIR / 'mun_for_analysis.parquet'
    )
    
    df_emp = pd.read_parquet(
        PROCESSED_DATA_DIR / 'employment_processed.parquet'
    )

    return df_dem, df_emp


def prepare_demography(df_dem):
    """Расчёт средних демографических показателей за полный период."""

    n_mun = df_dem[['region_name', 'mun_name']].drop_duplicates().shape[0]

    valid_years = (
        df_dem.groupby('year')[['region_name', 'mun_name']]
        .apply(lambda x: x.drop_duplicates().shape[0])
        .loc[lambda x: x == n_mun]
        .index
    )

    df_dem = df_dem[df_dem['year'].isin(valid_years)]

    df_dem_stats = (
        df_dem
        .groupby(['region_name', 'mun_name'])[TARGET_FEATURES]
        .mean()
    )

    return df_dem_stats


def prepare_employment(df_emp):
    """Расчёт средних долей занятости по отраслям."""

    df_emp_stats = (
        df_emp
        .groupby(['region_name', 'mun_name', 'group'])['share_percent']
        .mean()
        .unstack('group')
    )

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

    df_combined = (
        df_dem_stats
        .join(df_emp_stats, how='inner')
        .replace([np.inf, -np.inf], np.nan)
        .fillna(0)
    )

    if df_combined.empty:
        raise ValueError(
            "После объединения демографии и занятости не осталось муниципалитетов"
        )

    return df_combined


def find_optimal_clusters(X_scaled):
    """Подбор количества кластеров по трём метрикам."""
    results = []

    for k in range(2, 6):
        model = KMeans(
            n_clusters=k,
            random_state=42,
            n_init=20
        )
        labels = model.fit_predict(X_scaled)

        results.append({
            'k': k,
            'silhouette': silhouette_score(X_scaled, labels),
            'davies_bouldin': davies_bouldin_score(X_scaled, labels),
            'calinski_harabasz': calinski_harabasz_score(X_scaled, labels)
        })

    results_df = pd.DataFrame(results)

    results_df['mean_rank'] = pd.concat([
        results_df['silhouette'].rank(ascending=False),
        results_df['davies_bouldin'].rank(ascending=True),
        results_df['calinski_harabasz'].rank(ascending=False)
    ], axis=1).mean(axis=1)

    optimal_k = int(
        results_df.sort_values('mean_rank').iloc[0]['k']
    )

    print("Результаты подбора количества кластеров:")
    print(results_df.round(3))

    print(f"Оптимальное количество кластеров: {optimal_k}")

    return optimal_k


def save_results(df_combined):
    """Сохранение номеров кластеров и профилей кластеров."""
    result_df = (
        df_combined
        .reset_index()[['region_name', 'mun_name', 'cluster_num']]
    )

    result_df.to_parquet(
        PROCESSED_DATA_DIR / 'mun_clusters.parquet', 
        index=False
    )

    cluster_profiles = (
        df_combined
        .groupby('cluster_num')
        .mean()
        .round(3)
        .reset_index()
    )

    cluster_profiles.to_parquet(
        PROCESSED_DATA_DIR / 'cluster_profiles.parquet',
        index=False
    )

    print("Профили кластеров:")
    print(cluster_profiles.T)


def process_clustering():
    """Полный процесс кластеризации муниципалитетов."""
    print("Загрузка данных...")
    df_dem, df_emp = load_data()

    print("Подготовка демографических показателей...")
    df_dem_stats = prepare_demography(df_dem)

    print("Подготовка показателей занятости...")
    df_emp_stats = prepare_employment(df_emp)

    print("Объединение признаков...")
    df_combined = combine_features(df_dem_stats, df_emp_stats)

    if len(df_combined) < 6:
        raise ValueError(
            "Для подбора кластеров от 2 до 5 необходимо не менее 6 муниципалитетов."
        )

    print(f"Количество муниципалитетов для кластеризации: {len(df_combined)}")

    print("Стандартизация признаков...")
    X_scaled = StandardScaler().fit_transform(df_combined)

    print("Подбор количества кластеров...")
    optimal_k = find_optimal_clusters(X_scaled)

    print("Финальная кластеризация...")
    final_model = KMeans(
        n_clusters=optimal_k,
        random_state=42,
        n_init=20
    )

    df_combined['cluster_num'] = final_model.fit_predict(X_scaled)

    print("Сохранение результатов...")
    save_results(df_combined)

    print("Кластеризация завершена.")


if __name__ == "__main__":
    process_clustering()