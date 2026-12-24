import os 
from pathlib import Path
from dotenv import load_dotenv


# Корень проекта
ROOT_DIR = Path(__file__).resolve().parent.parent

# Загрузка .env
load_dotenv(ROOT_DIR / '.env')


# Регионы
REGIONS_NAMES = [
    region.strip()
    for region in os.getenv("REGIONS_NAMES", "").split(",")
    if region.strip()
]

if not REGIONS_NAMES:
    raise ValueError("REGIONS_NAMES не задан в .env")


# Директории
DATA_DIR = ROOT_DIR / "data"

RAW_DATA_DIR = ROOT_DIR / os.getenv(
    "RAW_DATA_DIR", "data/raw"
)

INTERIM_DATA_DIR = ROOT_DIR / os.getenv(
    "INTERIM_DATA_DIR", "data/interm"
)

PROCESSED_DATA_DIR = ROOT_DIR / os.getenv(
    "PROCESSED_DATA_DIR", "data/processed"
)


# Геоданные
OSM_FILE = RAW_DATA_DIR / "geo" / os.getenv(
    "OSM_FILE",
    "northwestern-fed-district-261108.osm.pbf"
)