import pandas as pd
import numpy as np
from sklearn.preprocessing import StandardScaler
from sklearn.cluster import KMeans
from sklearn.metrics import (
    silhouette_score,
    davies_bouldin_score,
    calinski_harabasz_score
)


# 1. Демографические данные
df_dem = pd.read_parquet('data/processed/mun_for_analysis.parquet')

target_features = ['natural_growth_rate', 'migration_rate']

n_mun = df_dem[['region_name', 'mun_name']].drop_duplicates().shape[0]

valid_years = (
    df_dem.groupby('year')[['region_name', 'mun_name']]
    .apply(lambda x: x.drop_duplicates().shape[0])
    .loc[lambda x: x == n_mun]
    .index
)

df_dem = df_dem[df_dem['year'].isin(valid_years)]

# Средние демографические показатели за период
df_dem_stats = (
    df_dem
    .groupby(['region_name', 'mun_name'])[target_features]
    .mean()
)

# 2. Данные о занятости
df_emp = pd.read_parquet('data/processed/employment_processed.parquet')

# Средние значения занятости по муниципалитетам и отраслям
df_emp_stats = (
    df_emp
    .groupby(['region_name', 'mun_name', 'group'])['share_percent']
    .mean()
    .unstack('group')
)

# 3. Объединение данных
df_combined = (
    df_dem_stats
    .join(df_emp_stats, how='inner')
    .replace([np.inf, -np.inf], np.nan)
    .fillna(0)
)

# 4. Стандартизация
X_scaled = StandardScaler().fit_transform(df_combined)

# 5. Подбор количества кластеров
results = []

for k in range(2, 6):
    labels = KMeans(
        n_clusters=k,
        random_state=42,
        n_init=20
    ).fit_predict(X_scaled)

    results.append({
        'k': k,
        'silhouette': silhouette_score(X_scaled, labels),
        'davies_bouldin': davies_bouldin_score(X_scaled, labels),
        'calinski_harabasz': calinski_harabasz_score(X_scaled, labels)
    })

results_df = pd.DataFrame(results)

# Определение оптимального количества кластеров
results_df['mean_rank'] = pd.concat([
    results_df['silhouette'].rank(ascending=False),
    results_df['davies_bouldin'].rank(ascending=True),
    results_df['calinski_harabasz'].rank(ascending=False)
], axis=1).mean(axis=1)

optimal_k = int(results_df.sort_values('mean_rank').iloc[0]['k'])

# 6. Финальная кластеризация
final_model = KMeans(
    n_clusters=optimal_k,
    random_state=42,
    n_init=20
)

df_combined['cluster_num'] = final_model.fit_predict(X_scaled)

# 7. Сохранение результатов
result_df = df_combined.reset_index()[['region_name', 'mun_name', 'cluster_num']]

result_df.to_parquet('data/processed/mun_clusters.parquet', index=False)

# 8. Средние значения признаков по кластерам
cluster_profiles = (
    df_combined
    .groupby('cluster_num')
    .mean()
    .round(3)
    .reset_index()
)

cluster_profiles.to_parquet('data/processed/cluster_profiles.parquet',index=False)

print(cluster_profiles.T)