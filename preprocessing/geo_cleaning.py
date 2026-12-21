from pyrosm import OSM
import re
import pandas as pd


osm = OSM("data/raw/geo/northwestern-fed-district-261108.osm.pbf")
boundaries = osm.get_boundaries(boundary_type="administrative")
boundaries = boundaries[boundaries['admin_level'].astype(str).isin(['4','6'])]

boundaries = boundaries.rename(columns={'name':'mun_name'})
boundaries = boundaries[['mun_name', 'geometry']]

def clean_name(text):
    if not isinstance(text, str):
        return ""
    text = text.replace('ё', 'е')
    text = re.sub(r'\b(город|район|городской округ|муниципальный округ|поселок|поселок городского типа|ЗАТО|г|п|пос|пгт|с|д)\b', '', text)
    return ' '.join(text.split())

boundaries['mun_name'] = boundaries['mun_name'].apply(clean_name)

name_data = pd.read_csv("data/processed/all_mun_names.csv", sep=';')
all_names = name_data.copy()

result = boundaries.merge(
    all_names,
    on='mun_name', 
    how='inner'
)[['not_zato', 'region_name', 'mun_name', 'geometry']]

not_found = all_names[~all_names['mun_name'].isin(boundaries['mun_name'])]
print(f"Не найдено названий: {len(not_found)}")
# print(not_found[['region_name', 'mun_name']])

result = result.to_crs(32636)         
result['geometry'] = result['geometry'].simplify(tolerance=50, preserve_topology=True)
all_boundaries = result.to_crs(4326)     


all_boundaries.to_parquet(
    "data/processed/szfo_municipalities.parquet",
    compression="zstd",
    write_covering_bbox=True,
    index=False
)

print(f'Границы муниципалитетов сохранены в data/processed/szfo_municipalities.parquet')