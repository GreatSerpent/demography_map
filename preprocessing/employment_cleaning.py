import pandas as pd
import re
from pathlib import Path

raw_folder = Path('data/raw/employment/')
interm_folder = Path('data/interm')
processed_folder = Path('data/processed')

mun_names = pd.read_parquet('data/processed/mun_for_analysis.parquet')

needed_cols = ['region_name', 'mun_district', 'indicator_period', 'year', 'okved', 'indicator_value']

group_mapping = {
    'A': 'Реальный сектор', 'B': 'Реальный сектор', 'C': 'Реальный сектор',
    'D': 'Реальный сектор', 'E': 'Реальный сектор',
    'F': 'Инфраструктура и строительство', 'I': 'Инфраструктура и строительство',
    'G': 'Торговля и услуги населению', 'H': 'Торговля и услуги населению',
    'J': 'Деловые и финансовые услуги', 'K': 'Деловые и финансовые услуги',
    'L': 'Социальная сфера и управление', 'M': 'Социальная сфера и управление',
    'N': 'Социальная сфера и управление', 'O': 'Социальная сфера и управление'
}

def get_group(text):
    letter = str(text).split('Раздел')[1].strip()[0].upper()
    return group_mapping.get(letter)

for file_path in raw_folder.glob('*.csv'):
    df = pd.read_csv(file_path, sep=';', usecols=needed_cols)

    df = df.rename(columns={'mun_district': 'mun_name'})

    for reg in mun_names['region_name'].dropna().unique():
        if df['region_name'].str.contains(reg, case=False, na=False).any():
            df['region_name'] = reg
            break

    region_name = df['region_name'].unique()[0]

    def clean_name(text):
        text = text.replace('ё', 'е')
        # Удаляем всё в круглых скобках вместе с самими скобками
        text = re.sub(r'\([^)]*\)', '', text)
        text = re.sub(r'\b(город|-герой|район|городской округ|муниципальный округ|муниципальный|поселок городского типа|поселок|ЗАТО|г. |о|п|пос|пгт|с|д)\b', '', text, flags=re.IGNORECASE)
        return ' '.join(text.split())

    df['mun_name'] = df['mun_name'].apply(clean_name)

    df_clean = df[(df['indicator_period'] == 'Январь-декабрь') & (df['okved'] != 'Всего')].drop_duplicates().copy()
    df_clean = df_clean.drop(columns=['indicator_period'])

    # Присваиваем группы для ОКВЭД
    df_clean['group'] = df_clean['okved'].apply(get_group)

    # Агрегация и расчёт долей
    result_df = (
        df_clean
        .groupby(['region_name', 'mun_name', 'year', 'group'], as_index=False)['indicator_value']
        .sum()
    )

    total_by_district = result_df.groupby(['mun_name', 'year'])['indicator_value'].transform('sum')
    result_df['share_percent'] = ((result_df['indicator_value'] / total_by_district) * 100).round(2)

    # Сохраняем данные по области во временный csv файл
    output_path = interm_folder / f"{region_name}.csv"
    result_df.to_csv(output_path, index=False, sep=';')


# Список csv файлов для объединения  
csv_files = list(interm_folder.glob('*.csv'))

# Соединяем данные по всем областям в одну таблицу
combined_df = pd.concat([pd.read_csv(f, sep=';') for f in csv_files], ignore_index=True)

# Сохраняем в итоговый файл parquet
parquet_path = processed_folder / 'employment_processed.parquet'
combined_df.to_parquet(
    parquet_path,
    engine='pyarrow',
    compression='zstd',    
    index=False
)

print(f'Данные по занятости сохранены в {parquet_path}')