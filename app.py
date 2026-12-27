import pandas as pd
import geopandas as gpd
import streamlit as st
import plotly.express as px

from config import (
    CLEAN_BOUNDARIES_PATH,
    CLEAN_DEMOGRAPHY_PATH,
    CLEAN_EMPLOYMENT_PATH,
    MUN_CLUSTERS_PATH,
    CLUSTER_PROFILES_PATH,
)

# 1. Настройка страницы и CSS для фиксации 
st.set_page_config(page_title="Панель района", layout="wide")

st.markdown("""
    <style>
        #MainMenu, header, footer {visibility: hidden;}

        html, body, [class*="css"] {
            height: 100vh;
            overflow: hidden;
        }

        .block-container {
            max-width: 100%;
            padding: 1rem 2rem 0;
        }

        [data-testid="stPlotlyChart"],
        [data-testid="stPlotlyChart"] > div,
        .maplibregl-map {
            border-radius: 16px;
            overflow: hidden;
        }

        .legend rect.bg {
            rx: 10px;
            ry: 10px;
        }
    </style>
""", unsafe_allow_html=True)

# 2. Загрузка данных
@st.cache_data
def load_table(file_path):
    return pd.read_parquet(file_path)

@st.cache_data
def load_geo(file_path):
    return gpd.read_parquet(file_path)

boundaries = load_geo(CLEAN_BOUNDARIES_PATH)
df_dem = load_table(CLEAN_DEMOGRAPHY_PATH)
df_emp = load_table(CLEAN_EMPLOYMENT_PATH)
df_clusters = load_table(MUN_CLUSTERS_PATH)
cluster_profiles = load_table(CLUSTER_PROFILES_PATH)

# Цвета кластеров
PALETTE = ['#e67e22', '#3498db', '#2ecc71',
           '#f1c40f', '#e74c3c', '#9b59b6']

DEFAULT_COLOR = '#bdc3c7'  

clusters = sorted(df_clusters['cluster_num'].dropna().unique())

CLUSTER_COLORS = {
    cluster: PALETTE[i % len(PALETTE)]
    for i, cluster in enumerate(clusters)
}

cluster_lookup = (
    df_clusters
    .set_index(['region_name', 'mun_name'])['cluster_num']
    .astype(int)
    .astype(str)
    .to_dict()
)

# Заголовок 
st.markdown("##### Демографическая карта районов СЗФО")

# 3. Макет: Карта слева, Графики справа 
col_left, col_right = st.columns([1, 1], gap="medium")

# 4. Карта
with col_left:
    view_mode = st.radio(
        "Разделы:",
        ["Статистика", "Кластеризация"],
        horizontal=True,
        label_visibility="collapsed",
    )

    mun_list = (
        df_dem[['region_name', 'mun_name']]
        .drop_duplicates()
        .sort_values(['region_name', 'mun_name'])
    )

    mun_options = [
        (row.region_name, row.mun_name)
        for row in mun_list.itertuples(index=False)
    ]

    default_option = next(
        (i for i, (region, mun) in enumerate(mun_options) if mun == "Окуловский"),
        0
    )

    selected_region, selected_mun = mun_options[default_option]

    selected_option = st.selectbox(
        "Выберите муниципалитет:",
        mun_options,
        index=default_option,
        format_func=lambda x: f"{x[1]} — {x[0]}"
    )

    selected_region, selected_mun = selected_option

    # 1. Подготавливаем данные и палитру в зависимости от режима
    gdf_plot = boundaries.copy()

    if view_mode == "Статистика":
        gdf_plot["category"] = (
            gdf_plot["not_zato"]
            .map({1: "Обычный муниципалитет", 0: "ЗАТО"})
            .fillna("Нет данных")
        )
        color_map = {"Обычный муниципалитет": "#3388ff", "ЗАТО": "#ff5733"}
        legend_title = "Статус"

    elif view_mode == "Кластеризация":
        gdf_plot["category"] = [
            cluster_lookup.get((region, mun), "Нет данных")
            for region, mun in zip(
                gdf_plot["region_name"],
                gdf_plot["mun_name"]
            )
        ]

        color_map = {str(k): v for k, v in CLUSTER_COLORS.items()}

        color_map["Нет данных"] = DEFAULT_COLOR

        legend_title = "Кластер (демография и занятость)"

    # 2. Считаем центр и зум для выбранного муниципалитета
    selected_gdf = gdf_plot[
        (gdf_plot["region_name"] == selected_region) &
        (gdf_plot["mun_name"] == selected_mun)
    ]

    if not selected_gdf.empty:
        min_lon, min_lat, max_lon, max_lat = selected_gdf.total_bounds

        center_lat = (min_lat + max_lat) / 2
        center_lon = (min_lon + max_lon) / 2

        max_span = max(max_lon - min_lon, max_lat - min_lat)

        zoom_level = 7.5 if max_span < 1.5 else (6.5 if max_span < 3 else 5.5)
    else:
        center_lat, center_lon, zoom_level = 59.9, 30.3, 5.5

    # 3. Строим основную карту 
    fig = px.choropleth_map(
        gdf_plot,
        geojson=gdf_plot.__geo_interface__,
        locations="mun_name",
        featureidkey="properties.mun_name",
        color="category",
        color_discrete_map=color_map,
        category_orders={
            "category": sorted(color_map.keys(), key=lambda x: int(x) if x.isdigit() else float("inf"))
        },
        map_style="open-street-map",  
        center={"lat": center_lat, "lon": center_lon},
        zoom=zoom_level,
        opacity=0.55,
        hover_name="mun_name",
        hover_data={
            "mun_name": False,  
            "category": True,   
        },
        labels={"category": 'кластер'},
    )

    # 4. Добавляем красную обводку для выбранного муниципалитета отдельным слоем
    if not selected_gdf.empty:
        fig_selected = px.choropleth_map(
            selected_gdf,
            geojson=selected_gdf.__geo_interface__,
            locations="mun_name",
            featureidkey="properties.mun_name",
            color_discrete_sequence=["rgba(0,0,0,0)"],  
        )
        fig_selected.update_traces(
            marker_line_width=3,
            marker_line_color="#ff0000",
            showlegend=False,  
            hoverinfo="skip",
        )
        fig.add_trace(fig_selected.data[0])

    # 5. Настраиваем границы слоев и внешний вид легенды
    fig.update_traces(
        marker_line_width=1, 
        marker_line_color="#34495e", 
        selector=dict(type="choroplethmap")
    )
    
    if not selected_gdf.empty:
        fig.data[-1].marker.line.width = 2
        fig.data[-1].marker.line.color = "#C71919"

    fig.update_layout(
        height=650,
        margin=dict(r=0, t=0, l=0, b=0),
        legend=dict(
            title=legend_title,
            yanchor="bottom",
            y=0.02,
            xanchor="left",
            x=0.02,
            bordercolor="#34495e",
            borderwidth=1,
        ),
    )

    st.plotly_chart(fig, width="stretch")


with col_right:
    # ---------------- СТАТИСТИКА ----------------
    if view_mode == "Статистика":

        section_mode = st.radio(
            "Разделы",
            ["Демография", "Занятость"],
            horizontal=True,
            label_visibility="collapsed"
        )

        # Общие настройки графиков
        def chart_style(fig, y_title, legend=False, height=280):
            fig.update_layout(
                height=height,
                margin=dict(l=10, r=10, t=10, b=10),
                plot_bgcolor="rgba(0,0,0,0)",
                paper_bgcolor="rgba(0,0,0,0)",
                xaxis=dict(showgrid=False, dtick=1, title="Год"),
                yaxis=dict(
                    showgrid=True,
                    gridcolor="rgba(255,255,255,0.1)",
                    title=y_title
                )
            )

            if legend:
                fig.update_layout(
                    legend=dict(
                        orientation="h",
                        y=1.02,
                        x=1,
                        xanchor="right",
                        yanchor="bottom"
                    )
                )

            return fig

        # ---------------- ДЕМОГРАФИЯ ----------------
        if section_mode == "Демография":

            df = df_dem[
                (df_dem["region_name"] == selected_region) &
                (df_dem["mun_name"] == selected_mun)
            ].sort_values("year")

            # Средняя численность населения
            st.markdown("##### Средняя численность населения")

            fig = px.line(
                df,
                x="year",
                y="average_population",
                markers=True,
                color_discrete_sequence=["#3b82f6"]
            )

            fig.update_traces(line=dict(width=2), marker=dict(size=5))
            chart_style(fig, "Чел.")

            st.plotly_chart(fig, width="stretch", config={"displayModeBar": False})

            # Демографические коэффициенты
            st.markdown("##### Демографические коэффициенты")

            dem_data = df.melt(
                id_vars="year",
                value_vars=[
                    "natural_growth_rate",
                    "migration_rate",
                    "net_growth_rate"
                ],
                var_name="Показатель",
                value_name="‰"
            )

            dem_data["Показатель"] = dem_data["Показатель"].replace({
                "natural_growth_rate": "Естественный прирост",
                "migration_rate": "Сальдо миграции",
                "net_growth_rate": "Общий прирост (убыль)"
            })

            fig = px.line(
                dem_data,
                x="year",
                y="‰",
                color="Показатель",
                markers=True,
                color_discrete_map={
                    "Естественный прирост": "#e74c3c",
                    "Сальдо миграции": "#2ecc71",
                    "Общий прирост (убыль)": "#f1c40f"
                },
                line_dash="Показатель",
                line_dash_map={
                    "Естественный прирост": "dash",
                    "Сальдо миграции": "dash",
                    "Общий прирост (убыль)": "solid"
                }
            )

            fig.update_traces(line=dict(width=2), marker=dict(size=5))
            chart_style(fig, "‰", legend=True)
            fig.add_hline(y=0, line_dash="dash", line_color="rgba(255,255,255,0.4)")

            st.plotly_chart(fig, width="stretch", config={"displayModeBar": False})

        # ---------------- ЗАНЯТОСТЬ ----------------
        elif section_mode == "Занятость":

            df = df_emp[df_emp["mun_name"] == selected_mun].sort_values("year")

            if df.empty:
                st.warning(f"Для '{selected_mun}' нет данных о занятости.")

            else:
                colors = {
                    "Деловые и финансовые услуги": "#1E5CBE",
                    "Инфраструктура и строительство": "#FDBB07",
                    "Реальный сектор": "#189245",
                    "Социальная сфера и управление": "#D33E19",
                    "Торговля и услуги населению": "#8E1199"
                }

                categories = list(colors.keys())

                # Структура занятости
                st.markdown("##### Структура занятости (%)")

                fig = px.bar(
                    df,
                    x="year",
                    y="share_percent",
                    color="group",
                    barmode="stack",
                    text_auto=".1f",
                    color_discrete_map=colors,
                    category_orders={"group": categories}
                )

                fig.update_traces(
                    textposition="inside",
                    textfont_size=10,
                    marker_line=dict(width=0.7, color="#171717")
                )

                chart_style(fig, "Доля, %", legend=True)

                st.plotly_chart(fig, width="stretch", config={"displayModeBar": False})

                # Абсолютные показатели занятости
                st.markdown("##### Абсолютные показатели занятости")

                fig = px.bar(
                    df.sort_values(
                        ["year", "indicator_value"],
                        ascending=[True, False]
                    ),
                    x="year",
                    y="indicator_value",
                    color="group",
                    barmode="group",
                    text_auto=True,
                    color_discrete_map=colors,
                    category_orders={"group": categories}
                )

                fig.update_traces(
                    textposition="outside",
                    textfont_size=9,
                    marker_line=dict(width=0.7, color="#171717")
                )

                chart_style(fig, "Значение", legend=True)

                st.plotly_chart(fig, width="stretch", config={"displayModeBar": False})


    # ---------------- КЛАСТЕРИЗАЦИЯ ----------------
    elif view_mode == "Кластеризация":

        def plot_cluster(data, x, y, color, title, y_title):
            fig = px.bar(
                data,
                x=x,
                y=y,
                color=color,
                barmode="group",
                title=title
            )

            fig.update_layout(
                height=400,
                xaxis_title="Кластер",
                yaxis_title=y_title,
                template="plotly_white"
            )

            st.plotly_chart(fig, width="stretch")

        # ---------------- ДЕМОГРАФИЯ ----------------
        dem_data = cluster_profiles[
            ["cluster_num", "natural_growth_rate", "migration_rate"]
        ].melt(
            id_vars="cluster_num",
            var_name="Показатель",
            value_name="Значение"
        )

        dem_data["Показатель"] = dem_data["Показатель"].replace({
            "natural_growth_rate": "Естественный прирост",
            "migration_rate": "Миграционный прирост"
        })

        plot_cluster(
            dem_data,
            "cluster_num",
            "Значение",
            "Показатель",
            "Демографические характеристики кластеров",
            "Значение"
        )

        # ---------------- ЗАНЯТОСТЬ ----------------
        emp_cols = [
            "Деловые и финансовые услуги",
            "Инфраструктура и строительство",
            "Реальный сектор",
            "Социальная сфера и управление",
            "Торговля и услуги населению"
        ]

        emp_data = cluster_profiles[
            ["cluster_num"] + emp_cols
        ].melt(
            id_vars="cluster_num",
            var_name="Отрасль",
            value_name="Доля занятых"
        )

        plot_cluster(
            emp_data,
            "cluster_num",
            "Доля занятых",
            "Отрасль",
            "Структура занятости по кластерам",
            "Доля занятых, %"
        )