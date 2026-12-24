from .demography_cleaning import process_demography
from .employment_cleaning import process_employment
from .geo_cleaning import process_geo
from .clustering import process_clustering


def run_pipeline():
    print("1. Обработка демографии")
    process_demography()

    print("2. Обработка занятости")
    process_employment()

    print("3. Обработка геоданных")
    process_geo()

    print("4. Кластеризация муниципалитетов")
    process_clustering()

    print("PIPELINE УСПЕШНО ЗАВЕРШЁН")


if __name__ == "__main__":
    run_pipeline()