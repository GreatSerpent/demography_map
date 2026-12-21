import pandas as pd
import re


REGIONS_NAMES = [
    'Архангельская область', 
    'Вологодская область',
    'Калининградская область', 
    'Ленинградская область', 
    'Мурманская область', 
    'Новгородская область', 
    'Псковская область', 
    'Республика Карелия', 
    'Республика Коми',
    # 'Санкт-Петербург'
]

data = pd.read_csv('data/raw/demographics/demography.csv', sep=',')
df = data.copy()

df = df.rename(columns={'region':'region_name', 'municipality': 'mun_name'})

# Выбор регионов только из сзфо 
df = df[df['region_name'].isin(REGIONS_NAMES)]  

# Очистка названий мун 
def clean_name(text):
    text = text.replace('ё', 'е')
    text = re.sub(r'\b(город|поселок|ЗАТО)\b', '', text)
    return ' '.join(text.split())

df['mun_name'] = df['mun_name'].apply(clean_name)

# Выбор необходимых столбцов
all_mun = df[['not_zato', 'region_name', 'mun_name']].drop_duplicates()
print(f'Кол-во муниципалитетов, включая ЗАТО: {len(all_mun)}') 
print(all_mun['region_name'].value_counts())

# Запись в файл csv
all_mun.to_csv('data/processed/all_mun_names.csv', index=False, sep=';')

# удаление строк где нет данных кроме общего населения, такие данные отсутствуют для ЗАТО 
df_clean = df.dropna(subset=['average_population'])
# удаляем строки с данными по закрытым территориям
df_clean = df_clean[df_clean['not_zato'] == 1] 
df_dem = df_clean.drop(columns=['not_zato'])


df_dem['mortality_rate'] = df_dem['mortality_rate'].str.replace(',', '.').astype('float64')
df_dem['migration_rate'] = df_dem['migration_rate'].str.replace(',', '.').astype('float64')

# Расчет естественного прироста
df_dem['natural_growth_rate'] = df_dem['birth_rate'] - df_dem['mortality_rate']
# Расчет чистого прироста
df_dem['net_growth_rate'] = df_dem['natural_growth_rate'] + df_dem['migration_rate']

# Запись в файл parquet
df_dem.to_parquet(
    'data/processed/mun_for_analysis.parquet',
    engine='pyarrow',
    compression='zstd',    
    index=False
)

print(f'Кол-во муниципалитетов для кластеризации: {df_dem['mun_name'].nunique()}')
print('Данные по демографии сохранены в data/processed/mun_for_analysis.parquet')