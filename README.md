# 🗺️ Interactive Map

Интерактивная карта муниципальных образований Северо-Западного федерального округа (СЗФО) для анализа демографических показателей и структуры занятости населения.

## 📸 Демонстрация

<img width="1910" height="890" alt="image" src="https://github.com/user-attachments/assets/222953e3-5c1c-420a-803a-2908ed296e7e" />

## ✨ Возможности

- **Интерактивная карта** — визуализация муниципальных образований СЗФО.
- **Демография** — анализ численности населения, естественного и миграционного прироста.
- **Занятость** — анализ отраслевой структуры и динамики занятости.
- **Кластеризация** — группировка муниципальных образований по демографическим и экономическим характеристикам.

## 🛠️ Технологический стек

Python · Streamlit · Pandas · GeoPandas · Plotly · Scikit-learn · NumPy

## 🚀 Установка и запуск

### 1. Клонирование репозитория

```bash
git clone https://github.com/GreatSerpent/interactive-map.git
cd interactive-map
```

### 2. Подготовка данных

Скачайте [исходные данные](https://drive.google.com/drive/folders/1OWplGrkraVbhW6auZnrISDtawJnWYnt6) и поместите их в `data/raw/`.

### 3. Настройка окружения

**Windows:**
```bat
.\setup.bat
```

**Linux/macOS:**
```bash
bash setup.sh
```

### 4. Обработка данных

```bash
python run_pipeline.py
```

### 5. Запуск приложения

```bash
streamlit run app.py
```

Приложение будет доступно по адресу `http://localhost:8501`.

## 📂 Структура проекта

```text
interactive-map/
├── data/
│   ├── raw/
│   ├── interim/
│   └── processed/
├── preprocessing/
├── run_pipeline.py
├── app.py
├── config.py
├── requirements.txt
├── setup.bat
└── setup.sh
```

## 👨‍💻 Автор

**[Савельев Е.А.](https://github.com/GreatSerpent)**
