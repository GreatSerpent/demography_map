from pyrosm import OSM
import re
import pandas as pd

from .config import OSM_FILE, PROCESSED_DATA_DIR


def clean_name(text):
    """Очистка названий муниципалитетов."""
    if not isinstance(text, str):
        return ""
    
    text = text.replace('ё', 'е')
    text = re.sub(
        r'\b(город|район|городской округ|муниципальный округ|поселок|поселок городского типа|ЗАТО|г|п|пос|пгт|с|д)\b', 
        '', 
        text
    )
    
    return ' '.join(text.split())


def load_boundaries():
    """Загрузка административных границ из OSM."""
    osm = OSM(str(OSM_FILE))
    
    boundaries = osm.get_boundaries(boundary_type="administrative")
    
    boundaries = boundaries[boundaries['admin_level'].astype(str).isin(['4','6'])
]
    boundaries = boundaries.rename(columns={'name':'mun_name'})
    
    boundaries = boundaries[['mun_name', 'geometry']]

    boundaries['mun_name'] = boundaries['mun_name'].apply(clean_name)

    return boundaries

def match_municipalities(boundaries):
    """Сопоставление геоданных со справочником муниципалитетов."""
    name_data = pd.read_csv(
        PROCESSED_DATA_DIR / "all_mun_names.csv", 
        sep=';'
    )

    result = boundaries.merge(
        name_data,
        on='mun_name', 
        how='inner'
    )[['not_zato', 'region_name', 'mun_name', 'geometry']]

    not_found = name_data[~name_data['mun_name'].isin(boundaries['mun_name'])]

    print(f"Не найдено муниципалитетов: {len(not_found)}")

    return result

def save_boundaries(boundaries):
    """Упрощение геометрии и сохранение результатов."""
    boundaries = boundaries.to_crs(32636)         
    
    boundaries['geometry'] = boundaries['geometry'].simplify(
        tolerance=50, 
        preserve_topology=True
    )
    
    boundaries = boundaries.to_crs(4326)     

    output_path = (
        PROCESSED_DATA_DIR / "szfo_municipalities.parquet"
    )

    boundaries.to_parquet(
        output_path,
        compression="zstd",
        write_covering_bbox=True,
        index=False
    )
    print(f"Геоданные сохранены: {output_path}")


def process_geo():
    """Полный процесс обработки геоданных."""

    print("Загрузка административных границ...")
    boundaries = load_boundaries()

    print("Сопоставление муниципалитетов...")
    result = match_municipalities(boundaries)

    print("Сохранение геоданных...")
    save_boundaries(result)

    print("Обработка геоданных завершена.")


if __name__ == "__main__":
    process_geo()