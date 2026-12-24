import pandas as pd
import geopandas as gpd
import streamlit as st
import plotly.express as px

# 1. Настройка страницы и CSS для фиксации 
st.set_page_config(page_title="Панель района", layout="wide")

st.markdown(
    """
    <style>
        #MainMenu {visibility: hidden;}
        header {visibility: hidden;}
        footer {visibility: hidden;}
        html, body, [class*="css"] {
            height: 100vh;
            overflow: hidden;
        }
        .block-container {
            padding-top: 1rem !important;
            padding-bottom: 0rem !important;
            padding-left: 2rem !important;
            padding-right: 2rem !important;
            max-width: 100% !important;
        }
        /* Закругляем карту */
        [data-testid="stPlotlyChart"], 
        [data-testid="stPlotlyChart"] > div,
        .js-plotly-plot .plot-container .maplibregl-map {
            border-radius: 16px !important;
            overflow: hidden !important;
        }
        /* Закругляем рамку легенды */
        .js-plotly-plot .legend rect.bg {
            rx: 10px !important;
            ry: 10px !important;
        }
    </style>
    """,
    unsafe_allow_html=True,
)

# 2. Загрузка данных
@st.cache_data
def load_table(file_path):
    return pd.read_parquet(file_path)

@st.cache_data
def load_geo(file_path):
    return gpd.read_parquet(file_path)

boundaries = load_geo("data/processed/szfo_municipalities.parquet")
df_dem = load_table("data/processed/mun_for_analysis.parquet")
df_emp = load_table("data/processed/employment_processed.parquet")
df_clusters = load_table("data/processed/mun_clusters.parquet")
cluster_profiles = load_table("data/processed/cluster_profiles.parquet")

PALETTE = [
    '#e67e22',
    '#3498db',
    '#2ecc71',
    '#f1c40f',
    '#e74c3c',
    '#9b59b6',
]
DEFAULT_COLOR = '#bdc3c7'  

clusters = sorted(df_clusters['cluster_num'].dropna().unique())
CLUSTER_COLORS = {cls: PALETTE[i % len(PALETTE)] for i, cls in enumerate(clusters)}

cluster_lookup = (
    df_clusters
    .set_index(['region_name', 'mun_name'])['cluster_num']
    .astype(int)
    .astype(str)
    .to_dict()
)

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
        (
            i for i, (region, mun) in enumerate(mun_options)
            if mun == "Окуловский"
        ),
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
    # Общий стиль для графиков
    layout_style = dict(
        height=280, margin=dict(l=10, r=10, t=10, b=10),
        plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)",
        xaxis=dict(showgrid=False, dtick=1, title="Год"),
        yaxis=dict(showgrid=True, gridcolor="rgba(255,255,255,0.1)")
    )

    # Раздел 1 - Статистика
    if view_mode == "Статистика":
        section_mode = st.radio(
            "Разделы",
            ["Демография", "Занятость"],
            horizontal=True,
            label_visibility="collapsed"
        )

        if section_mode == 'Демография':
            # фильтруем и сортируем демографические данные для выбранного района  
            df_filtered_dem = df_dem[
                (df_dem["region_name"] == selected_region) &
                (df_dem["mun_name"] == selected_mun)
            ].sort_values("year")

            layout_style["yaxis"]["title"] = "‰"

            # График 1: Средняя численность населения
            st.markdown("##### Средняя численность населения")
            fig1 = px.line(df_filtered_dem, x="year", y="average_population", markers=True, 
                        color_discrete_sequence=["#3b82f6"]) 
            fig1.update_traces(line=dict(width=2), marker=dict(size=5))
            fig1.update_layout(**layout_style, yaxis_title="Чел.")
            st.plotly_chart(fig1, width="stretch", config={"displayModeBar": False})

            # График 2: Демографические коэффициенты  
            st.markdown("##### Демографические коэффициенты")
            df_melted = df_filtered_dem.melt(
                id_vars=["year"], value_vars=["natural_growth_rate", "migration_rate", "net_growth_rate"], 
                var_name="Показатель", value_name="‰"
            ).replace({
                "natural_growth_rate": "Естественный прирост", "migration_rate": "Сальдо миграции", 
                "net_growth_rate": "Общий прирост(убыль)"
            })

            colors = {"Естественный прирост": "#e74c3c", "Сальдо миграции": "#2ecc71", "Общий прирост(убыль)": "#f1c40f"}
            dashes = {"Естественный прирост":  "dash", "Сальдо миграции": "dash", "Общий прирост(убыль)": "solid"}

            fig2 = px.line(df_melted, x="year", y="‰", color="Показатель", 
                        markers=True, color_discrete_map=colors)

            for trace in fig2.data:
                trace.line.update(width=2, dash=dashes[trace.name])
                trace.marker.update(size=5, line=dict(width=1, color='#111111'))

            fig2.update_layout(
                **layout_style, 
                legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1, title=None)
            )
            fig2.add_hline(y=0, line_dash="dash", line_color="rgba(255,255,255,0.4)", line_width=1)
            
            st.plotly_chart(fig2, width="stretch", config={"displayModeBar": False})

        elif section_mode == 'Занятость':
            # фильтруем и сортируем данные по занятости для выбранного района 
            df_filtered_emp = df_emp[df_emp["mun_name"] == selected_mun].sort_values("year")

            if df_filtered_emp.empty:
                st.warning(f"Для '{selected_mun}' нет данных о занятости в файле.")

            employment_colors = {
                "Деловые и финансовые услуги": "#1E5CBE",
                "Инфраструктура и строительство": "#FDBB07",
                "Реальный сектор": "#189245",
                "Социальная сфера и управление": "#D33E19",
                "Торговля и услуги населению": "#8E1199"
            }

            # График 3: Структура занятости 
            st.markdown("##### Структура занятости (%)")

            fig_norm = px.bar(
                df_filtered_emp,
                x="year",
                y="share_percent",
                color="group",
                barmode="stack",
                text_auto=".1f",
                color_discrete_map=employment_colors,
                category_orders={"group": list(employment_colors.keys())}
            )

            fig_norm.update_layout(
                **layout_style,
                yaxis_title="Доля, %",
                legend=dict(
                    orientation="h",
                    yanchor="bottom",
                    y=1.02,
                    xanchor="right",
                    x=1,
                    title=None
                )
            )

            fig_norm.update_traces(
                textposition="inside",
                textfont_size=10,
                marker_line_width=0.7,
                marker_line_color="#171717"
            )

            st.plotly_chart(
                fig_norm,
                width="stretch",
                config={"displayModeBar": False}
            )

            # График 4: Абсолютные показатели занятости
            st.markdown("##### Абсолютные показатели занятости")

            # Сортировка данных
            df_bar_sorted = df_filtered_emp.sort_values(
                by=["year", "indicator_value"],
                ascending=[True, False]
            )

            fig_bar = px.bar(
                df_bar_sorted,
                x="year",
                y="indicator_value",
                color="group",
                barmode="group",
                text_auto=True,
                color_discrete_map=employment_colors,
                category_orders={"group": list(employment_colors.keys())}
            )

            fig_bar.update_layout(
                **layout_style,
                yaxis_title="Значение",
                legend=dict(
                    orientation="h",
                    yanchor="bottom",
                    y=1.02,
                    xanchor="right",
                    x=1,
                    title=None
                )
            )

            fig_bar.update_traces(
                textposition="outside",
                textfont_size=9,
                textangle=0,
                marker_line_width=0.7,
                marker_line_color="#171717"
            )

            st.plotly_chart(
                fig_bar,
                width="stretch",
                config={"displayModeBar": False}
            )
    
    # Раздел 2 - Кластеризация
    elif view_mode == "Кластеризация":

        emp_cols = [
            'Деловые и финансовые услуги',
            'Инфраструктура и строительство',
            'Реальный сектор',
            'Социальная сфера и управление',
            'Торговля и услуги населению'
        ]

        emp_data = cluster_profiles[
            ['cluster_num'] + emp_cols
        ].melt(
            id_vars='cluster_num',
            var_name='Отрасль',
            value_name='Доля занятых'
        )

        fig = px.bar(
            emp_data,
            x='cluster_num',
            y='Доля занятых',
            color='Отрасль',
            barmode='group',
            title='Структура занятости по кластерам'
        )

        fig.update_layout(
            height=400,
            xaxis_title='Кластер',
            yaxis_title='Доля занятых, %',
            template='plotly_white'
        )

        st.plotly_chart(fig, width="stretch")


        # 3. График демографических характеристик
        dem_cols = [
            'natural_growth_rate',
            'migration_rate'
        ]

        dem_data = cluster_profiles[
            ['cluster_num'] + dem_cols
        ].melt(
            id_vars='cluster_num',
            var_name='Показатель',
            value_name='Значение'
        )

        dem_data['Показатель'] = dem_data['Показатель'].replace({
            'natural_growth_rate': 'Естественный прирост',
            'migration_rate': 'Миграционный прирост'
        })

        fig = px.bar(
            dem_data,
            x='cluster_num',
            y='Значение',
            color='Показатель',
            barmode='group',
            title='Демографические характеристики кластеров'
        )

        fig.update_layout(
                height=400,
            xaxis_title='Кластер',
            yaxis_title='Значение',
            template='plotly_white'
        )

        st.plotly_chart(fig, width="stretch")