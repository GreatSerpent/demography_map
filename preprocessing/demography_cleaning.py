import pandas as pd
import re

from config import (
    REGIONS_NAMES,
    RAW_DEMOGRAPHY_PATH,
    CLEAN_DEMOGRAPHY_PATH,
    ALL_MUN_NAMES_PATH,
)


def clean_name(text):
    """Очистка названий муниципалитетов."""

    if not isinstance(text, str):
        return ""

    text = text.replace("ё", "е")
    text = re.sub(r"\([^)]*\)", "", text)

    text = re.sub(
        r"\b(город|-герой|район|городской округ|муниципальный округ|"
        r"муниципальный|поселок городского типа|поселок|ЗАТО|"
        r"г. |о|п|пос|пгт|с|д)\b",
        "",
        text,
        flags=re.IGNORECASE
    )

    return " ".join(text.split())


def load_demography():
    """Загрузка исходных демографических данных."""

    return pd.read_csv(RAW_DEMOGRAPHY_PATH, sep=",")


def filter_regions(df):
    """Отбор регионов СЗФО."""

    return df[df["region_name"].isin(REGIONS_NAMES)].copy()


def prepare_municipality_reference(df):
    """Формирование справочника муниципалитетов."""

    all_mun = (
        df[["not_zato", "region_name", "mun_name"]]
        .drop_duplicates()
        .copy()
    )

    print(f"Кол-во муниципалитетов, включая ЗАТО: {len(all_mun)}")
    print(all_mun["region_name"].value_counts())

    return all_mun


def prepare_demography_data(df):
    """Подготовка демографических показателей."""

    # Исключаем строки без данных об общей численности населения
    df_clean = df.dropna(subset=["average_population"]).copy()

    # Исключаем закрытые территории
    df_clean = df_clean[df_clean["not_zato"] == 1].copy()

    df_dem = df_clean.drop(columns=["not_zato"])

    # Преобразование показателей в числовой формат
    for col in ["mortality_rate", "migration_rate"]:
        df_dem[col] = pd.to_numeric(
            df_dem[col].astype(str).str.replace(",", ".", regex=False),
            errors="coerce"
        )

    # Расчет естественного прироста
    df_dem["natural_growth_rate"] = (
        df_dem["birth_rate"] - df_dem["mortality_rate"]
    )

    # Расчет чистого прироста
    df_dem["net_growth_rate"] = (
        df_dem["natural_growth_rate"] + df_dem["migration_rate"]
    )

    return df_dem


def save_demography(all_mun, df_dem):
    """Сохранение результатов обработки."""

    # Создание директорий
    ALL_MUN_NAMES_PATH.parent.mkdir(parents=True, exist_ok=True)
    CLEAN_DEMOGRAPHY_PATH.parent.mkdir(parents=True, exist_ok=True)

    # Справочник муниципалитетов, включая ЗАТО
    all_mun.to_csv(
        ALL_MUN_NAMES_PATH,
        index=False,
        sep=";"
    )

    # Данные для анализа
    df_dem.to_parquet(
        CLEAN_DEMOGRAPHY_PATH,
        engine="pyarrow",
        compression="zstd",
        index=False
    )

    print(
        f"Количество муниципалитетов для кластеризации: "
        f"{df_dem['mun_name'].nunique()}"
    )
    print(f"Данные по демографии сохранены: {CLEAN_DEMOGRAPHY_PATH}")


def process_demography():
    """Полный процесс обработки демографических данных."""

    print("Загрузка демографических данных...")

    df = load_demography()

    # Переименование столбцов
    df = df.rename(
        columns={
            "region": "region_name",
            "municipality": "mun_name"
        }
    )

    print("Отбор регионов СЗФО...")
    df = filter_regions(df)

    df["mun_name"] = df["mun_name"].apply(clean_name)

    print("Формирование справочника муниципалитетов...")
    all_mun = prepare_municipality_reference(df)

    print("Подготовка демографических показателей...")
    df_dem = prepare_demography_data(df)

    print("Сохранение результатов...")
    save_demography(all_mun, df_dem)

    print("Обработка демографии завершена.")


if __name__ == "__main__":
    process_demography()