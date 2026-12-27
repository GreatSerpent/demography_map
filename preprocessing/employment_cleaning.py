import pandas as pd
import re

from config import (
    REGIONS_NAMES,
    RAW_DATA_DIR,
    INTERIM_DATA_DIR,
    CLEAN_EMPLOYMENT_PATH,
)


NEEDED_COLS = [
    "region_name",
    "mun_district",
    "indicator_period",
    "year",
    "okved",
    "indicator_value",
]


GROUP_MAPPING = {
    "A": "Реальный сектор",
    "B": "Реальный сектор",
    "C": "Реальный сектор",
    "D": "Реальный сектор",
    "E": "Реальный сектор",
    "F": "Инфраструктура и строительство",
    "I": "Инфраструктура и строительство",
    "G": "Торговля и услуги населению",
    "H": "Торговля и услуги населению",
    "J": "Деловые и финансовые услуги",
    "K": "Деловые и финансовые услуги",
    "L": "Социальная сфера и управление",
    "M": "Социальная сфера и управление",
    "N": "Социальная сфера и управление",
    "O": "Социальная сфера и управление",
}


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
        flags=re.IGNORECASE,
    )

    return " ".join(text.split())


def get_group(text):
    """Определение группы по разделу ОКВЭД."""

    match = re.search(r"Раздел\s+([A-O])\b", str(text), re.IGNORECASE)

    if not match:
        return None

    letter = match.group(1).upper()

    return GROUP_MAPPING.get(letter)


def process_region(file_path):
    """Обработка данных занятости одного региона."""

    df = pd.read_csv(
        file_path,
        sep=";",
        usecols=NEEDED_COLS,
    )

    df = df.rename(
        columns={"mun_district": "mun_name"}
    )

    # Определение региона
    matched_region = None

    for region in REGIONS_NAMES:
        if df["region_name"].str.contains(
            region,
            case=False,
            na=False,
            regex=False,
        ).any():
            matched_region = region
            break

    if matched_region is None:
        raise ValueError(
            f"Не удалось определить регион для файла {file_path.name}"
        )

    df["region_name"] = matched_region

    # Очистка названий муниципалитетов
    df["mun_name"] = df["mun_name"].apply(clean_name)

    # Отбор необходимых данных
    df_clean = df[
        (df["indicator_period"] == "Январь-декабрь")
        & (df["okved"] != "Всего")
    ].drop_duplicates().copy()

    df_clean = df_clean.drop(
        columns=["indicator_period"]
    )

    # Группировка ОКВЭД
    df_clean["group"] = df_clean["okved"].apply(get_group)

    # Преобразование показателя в числовой формат
    df_clean["indicator_value"] = pd.to_numeric(
        df_clean["indicator_value"]
        .astype(str)
        .str.replace(" ", "", regex=False)
        .str.replace(",", ".", regex=False),
        errors="coerce",
    )

    # Агрегация данных
    result_df = (
        df_clean
        .dropna(subset=["group", "indicator_value"])
        .groupby(
            ["region_name", "mun_name", "year", "group"],
            as_index=False,
        )["indicator_value"]
        .sum()
    )

    # Расчет долей занятости
    total_by_district = (
        result_df
        .groupby(
            ["region_name", "mun_name", "year"]
        )["indicator_value"]
        .transform("sum")
    )

    result_df["share_percent"] = (
        result_df["indicator_value"]
        .div(total_by_district.where(total_by_district != 0))
        .mul(100)
        .round(2)
    )

    return matched_region, result_df


def save_employment(combined_df, regional_results):
    """Сохранение результатов обработки занятости."""

    INTERIM_DATA_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    CLEAN_EMPLOYMENT_PATH.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    # Промежуточные данные по регионам
    for region_name, result_df in regional_results:
        output_path = INTERIM_DATA_DIR / f"{region_name}.csv"

        result_df.to_csv(
            output_path,
            index=False,
            sep=";",
        )

    # Итоговые данные
    combined_df.to_parquet(
        CLEAN_EMPLOYMENT_PATH,
        engine="pyarrow",
        compression="zstd",
        index=False,
    )

    print(f"Данные по занятости сохранены: {CLEAN_EMPLOYMENT_PATH}")
    print(f"Количество записей: {len(combined_df)}")


def process_employment():
    """Полный процесс обработки занятости."""

    print("Поиск исходных файлов...")

    raw_folder = RAW_DATA_DIR / "employment"
    csv_files = sorted(raw_folder.glob("*.csv"))

    if not csv_files:
        raise FileNotFoundError(
            f"В папке {raw_folder} не найдены CSV-файлы"
        )

    regional_results = []

    for file_path in csv_files:
        print(f"Обработка файла: {file_path.name}")

        region_name, result_df = process_region(file_path)

        regional_results.append((region_name, result_df))

    # Объединение данных регионов
    combined_df = pd.concat(
        [result for _, result in regional_results],
        ignore_index=True,
    )

    print("Сохранение результатов...")

    save_employment(combined_df, regional_results)

    print("Обработка занятости завершена.")


if __name__ == "__main__":
    process_employment()