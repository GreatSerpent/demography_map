import os
from pathlib import Path
from dotenv import load_dotenv

# Корневая директория проекта
BASE_DIR = Path(__file__).resolve().parent

# Загрузка переменных окружения
load_dotenv(BASE_DIR / ".env")


def get_env_path(name: str) -> Path:
    """Получить путь из переменной окружения."""
    return BASE_DIR / os.getenv(name)


# Регионы анализа
REGIONS_NAMES = os.getenv("REGIONS_NAMES").split(",")

# Директории данных
RAW_DATA_DIR = get_env_path("RAW_DATA_DIR")
INTERIM_DATA_DIR = get_env_path("INTERIM_DATA_DIR")
PROCESSED_DATA_DIR = get_env_path("PROCESSED_DATA_DIR")

# Исходные данные
RAW_DEMOGRAPHY_PATH = RAW_DATA_DIR / os.getenv("RAW_DEMOGRAPHY_FILE")
RAW_BOUNDARIES_PATH = RAW_DATA_DIR / os.getenv("RAW_BOUNDARIES_FILE")

# Промежуточные вспомогательные данные
ALL_MUN_NAMES_PATH = INTERIM_DATA_DIR / os.getenv("ALL_MUN_NAMES_FILE")

# Обработанные данные
CLEAN_BOUNDARIES_PATH = PROCESSED_DATA_DIR / os.getenv("CLEAN_BOUNDARIES_FILE")
CLEAN_DEMOGRAPHY_PATH = PROCESSED_DATA_DIR / os.getenv("CLEAN_DEMOGRAPHY_FILE")
CLEAN_EMPLOYMENT_PATH = PROCESSED_DATA_DIR / os.getenv("CLEAN_EMPLOYMENT_FILE")
MUN_CLUSTERS_PATH = PROCESSED_DATA_DIR / os.getenv("MUN_CLUSTERS_FILE")
CLUSTER_PROFILES_PATH = PROCESSED_DATA_DIR / os.getenv("CLUSTER_PROFILES_FILE")