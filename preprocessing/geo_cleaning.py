
from pyrosm import OSM
import re
import pandas as pd

from config import (
    RAW_OSM_PATH,
    ALL_MUN_NAMES_PATH,
    BOUNDARIES_PATH,
)


def clean_name(text):
    """Очистка названий муниципалитетов."""

    if not isinstance(text, str):
        return ""

    text = text.replace("ё", "е")
    text = re.sub(r"\([^)]*\)", "", text)

    text = re.sub(
        r"\b(город|район|городской округ|муниципальный округ|"
        r"муниципальный|поселок городского типа|поселок|ЗАТО|"
        r"г\.?|о|п|пос|пгт|с|д)\b",
        "",
        text,
        flags=re.IGNORECASE
    )

    return " ".join(text.split())


def load_boundaries():
    """Загрузка административных границ из OSM."""

    osm = OSM(str(RAW_OSM_PATH))

    boundaries = osm.get_boundaries(
        boundary_type="administrative"
    )

    # Оставляем административные уровни 4 и 6
    boundaries = boundaries[
        boundaries["admin_level"].astype(str).isin(["4", "6"])
    ].copy()

    boundaries = boundaries.rename(
        columns={"name": "mun_name"}
    )

    boundaries = boundaries[["mun_name", "geometry"]].copy()

    boundaries["mun_name"] = boundaries["mun_name"].apply(clean_name)

    return boundaries


def match_municipalities(boundaries):
    """Сопоставление геоданных со справочником муниципалитетов."""

    name_data = pd.read_csv(
        ALL_MUN_NAMES_PATH,
        sep=";"
    )

    result = boundaries.merge(
        name_data,
        on="mun_name",
        how="inner"
    )

    result = result[
        ["not_zato", "region_name", "mun_name", "geometry"]
    ].copy()

    # Муниципалитеты, для которых не найдены границы
    not_found = name_data[
        ~name_data["mun_name"].isin(boundaries["mun_name"])
    ]

    print(f"Найдено муниципалитетов: {len(result)}")
    print(f"Не найдено муниципалитетов: {len(not_found)}")

    return result


def save_boundaries(boundaries):
    """Упрощение геометрии и сохранение результатов."""

    # Перевод в метрическую систему координат
    boundaries = boundaries.to_crs(32636)

    # Упрощение геометрии
    boundaries["geometry"] = boundaries.geometry.simplify(
        tolerance=50,
        preserve_topology=True
    )

    # Возвращаем WGS84
    boundaries = boundaries.to_crs(4326)

    # Создание директории
    BOUNDARIES_PATH.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    # Сохранение
    boundaries.to_parquet(
        BOUNDARIES_PATH,
        compression="zstd",
        write_covering_bbox=True,
        index=False
    )

    print(f"Геоданные сохранены: {BOUNDARIES_PATH}")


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
