"""Executive Streamlit dashboard for the Retail Intelligence Platform."""

import sys
from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))

from retail_intelligence.analytics import (
    FilterSelection,
    brand_product_share,
    calculate_kpis,
    category_average_prices,
    compare_model,
    filter_products,
    price_gaps,
    retailer_product_counts,
)
from retail_intelligence.config import settings
from retail_intelligence.database import create_db_engine
from retail_intelligence.export import to_excel_bytes
from retail_intelligence.history import historical_metrics, historical_rankings, period_variation
from retail_intelligence.quality import load_quality_report
from retail_intelligence.repositories import get_pipeline_runs, get_price_history, get_product_prices, get_system_status

st.set_page_config(page_title="Retail Intelligence Platform", page_icon=":material/analytics:", layout="wide")


english = st.toggle("English / Español", value=st.query_params.get("lang") == "en", key="english_view")
if english:
    st.caption("JULIÁN AROSTEGUICHAR    /    INTERACTIVE DEMO    /    SYNTHETIC DATA")
    st.title("Retail price intelligence")
    df = get_price_history(create_db_engine())
    if df.empty:
        st.info("No price history available.")
        st.stop()
    x,y = st.columns(2)
    currency = x.selectbox("Currency",sorted(df.currency.unique()))
    df = df[df.currency.eq(currency)]
    model = y.selectbox("Product model",sorted(df.model.unique()))
    data = df[df.model.eq(model)].sort_values("observed_at")
    series = data.pivot_table(index="observed_at",columns="retailer",values="price",aggfunc="mean")
    a,b,c = st.columns(3)
    a.metric("Observations",len(data))
    b.metric("Lowest price",f"{data.price.min():,.2f}")
    c.metric("Highest price",f"{data.price.max():,.2f}")
    trend,detail = st.tabs(["Price trend","Observations"])
    with trend:
        st.line_chart(series,x_label="Date",y_label=currency)
    with detail:
        out = data[["observed_at","model","retailer","price","currency"]]
        st.dataframe(out,hide_index=True)
        st.download_button("Download CSV",out.to_csv(index=False),"prices.csv")
    st.stop()

st.markdown(
    """
    <style>
    .stApp,
    [data-testid="stAppViewContainer"],
    [data-testid="stMain"] {
        background-color: #f7f8fa;
    }

    /* Main content always uses dark text, even when the browser prefers a dark theme. */
    [data-testid="stMain"] {
        color: #172033;
    }
    [data-testid="stMain"] h1,
    [data-testid="stMain"] h2,
    [data-testid="stMain"] h3,
    [data-testid="stMain"] h4,
    [data-testid="stMain"] p,
    [data-testid="stMain"] label,
    [data-testid="stMain"] [data-testid="stCaptionContainer"] {
        color: #172033 !important;
    }

    [data-testid="stMetric"] {
        background: #ffffff;
        border: 1px solid #e5e7eb;
        border-radius: 8px;
        padding: 14px;
    }
    [data-testid="stMetric"] * {
        color: #172033 !important;
    }

    /* Tabs must remain visible before hover. */
    button[data-baseweb="tab"] p {
        color: #526078 !important;
        font-weight: 500;
    }
    button[data-baseweb="tab"][aria-selected="true"] p {
        color: #e11d48 !important;
        font-weight: 650;
    }

    /* Dark sidebar with explicit light controls and labels. */
    [data-testid="stSidebar"] {
        background: #232630;
        border-right: 1px solid #353945;
    }
    [data-testid="stSidebar"] h1,
    [data-testid="stSidebar"] h2,
    [data-testid="stSidebar"] h3,
    [data-testid="stSidebar"] p,
    [data-testid="stSidebar"] label,
    [data-testid="stSidebar"] span {
        color: #f1f5f9 !important;
    }
    [data-testid="stSidebar"] [data-baseweb="select"] > div,
    [data-testid="stSidebar"] input {
        background-color: #151821 !important;
        color: #f8fafc !important;
        border-color: #4b5563 !important;
    }

    /* Streamlit renders select menus outside the sidebar DOM. */
    div[data-baseweb="popover"],
    div[data-baseweb="menu"],
    ul[role="listbox"] {
        background-color: #ffffff !important;
    }
    li[role="option"],
    li[role="option"] span,
    div[data-baseweb="popover"] {
        color: #172033 !important;
    }
    li[role="option"]:hover {
        background-color: #eef2f7 !important;
    }

    .section-copy {
        color: #586174 !important;
        margin-top: -0.5rem;
        margin-bottom: 1rem;
    }
    </style>
    """,
    unsafe_allow_html=True,
)


@st.cache_data(ttl=300)
def load_data() -> pd.DataFrame:
    return get_product_prices(create_db_engine())


@st.cache_data(ttl=300)
def load_history() -> pd.DataFrame:
    return get_price_history(create_db_engine())


@st.cache_data(ttl=60)
def load_operations() -> tuple[pd.DataFrame, dict[str, object]]:
    engine = create_db_engine()
    return get_pipeline_runs(engine), get_system_status(engine)


def money(value: float, currency: str | None = None) -> str:
    code = currency or globals().get("active_currency", settings.demo_currency)
    return f"{code} {value:,.2f}"


def clear_filters() -> None:
    for key in ("filter_brands", "filter_categories", "filter_retailers", "filter_sources"):
        st.session_state[key] = []
    st.session_state["filter_search"] = ""
    for key in list(st.session_state):
        if key.startswith("filter_prices_"):
            del st.session_state[key]


def display_table(frame: pd.DataFrame) -> None:
    columns = ["product", "model", "brand", "category", "retailer", "price", "currency", "observed_at",
               "source", "external_product_id", "url"]
    labels = {"product": "Producto", "model": "Modelo", "brand": "Marca", "category": "Categoría",
              "retailer": "Retailer", "price": "Precio", "currency": "Moneda", "observed_at": "Fecha",
              "source": "Fuente", "external_product_id": "ID externo", "url": "URL"}
    visible = [column for column in columns if column in frame]
    ordered = frame[visible].copy()
    ordered.columns = [labels[column] for column in visible]
    st.dataframe(
        ordered,
        width="stretch",
        hide_index=True,
        column_config={
            "Precio": st.column_config.NumberColumn(format="%.2f"),
            "Fecha": st.column_config.DateColumn(format="DD/MM/YYYY"),
            "URL": st.column_config.LinkColumn("URL del producto"),
        },
    )


st.title("Retail Intelligence Platform")
st.markdown('<p class="section-copy">Monitoreo ejecutivo de precios y surtido para decisiones comerciales.</p>', unsafe_allow_html=True)

try:
    data = load_data()
    history = load_history()
    pipeline_runs, system_status = load_operations()
except Exception:
    st.error("No fue posible abrir la base de datos. Generá los datos y ejecutá el proceso ETL antes de iniciar la aplicación.")
    st.code("python scripts/generate_dataset.py\npython scripts/run_etl.py")
    st.stop()

if data.empty:
    st.warning("La base de datos no contiene observaciones de productos.")
    st.stop()

data["price"] = pd.to_numeric(data["price"], errors="coerce")
data = data.dropna(subset=["price"]).copy()
quality = load_quality_report(settings.quality_report_path)

with st.sidebar:
    st.subheader("Filtros globales")
    st.caption("Los filtros se aplican a todas las secciones de análisis y exportación.")
    brands = st.multiselect("Marca", sorted(data["brand"].dropna().unique()), key="filter_brands")
    categories = st.multiselect("Categoría", sorted(data["category"].dropna().unique()), key="filter_categories")
    retailers = st.multiselect("Retailer", sorted(data["retailer"].dropna().unique()), key="filter_retailers")
    sources = st.multiselect("Fuente", sorted(data["source"].dropna().unique()), key="filter_sources")
    currency_options = sorted(data["currency"].dropna().unique())
    active_currency = st.selectbox("Moneda", currency_options, key="filter_currency")
    currency_prices = data.loc[data["currency"].eq(active_currency), "price"]
    price_bounds = (float(currency_prices.min()), float(currency_prices.max()))
    prices = st.slider("Rango de precios", min_value=price_bounds[0], max_value=price_bounds[1],
                       value=price_bounds, key=f"filter_prices_{active_currency}", format="%.2f")
    search = st.text_input("Buscar producto o modelo", key="filter_search", placeholder="Ej.: Auron o AU-AIR")
    st.button("Limpiar filtros", on_click=clear_filters, width="stretch")

selection = FilterSelection(tuple(brands), tuple(categories), tuple(retailers), prices[0], prices[1], search,
                            tuple(sources), (active_currency,))
filtered = filter_products(data, selection)

st.caption(f"Vista actual: {len(filtered):,} de {len(data):,} registros · Moneda activa: {active_currency}")
if filtered.empty:
    st.warning("No hay resultados para la combinación de filtros seleccionada. Ajustá los criterios o limpiá los filtros.")

tabs = st.tabs(["Resumen ejecutivo", "Análisis de productos", "Comparador", "Calidad de datos", "Exportación", "Histórico de precios", "Ejecuciones"])

with tabs[0]:
    st.header("Resumen ejecutivo")
    st.markdown('<p class="section-copy">Indicadores clave de cobertura, competencia y nivel de precios.</p>', unsafe_allow_html=True)
    kpis = calculate_kpis(filtered)
    validity_rate = float(quality["validity_rate"])
    first_row = st.columns(4)
    first_row[0].metric("Productos analizados", f"{kpis['records']:,}")
    first_row[1].metric("Modelos únicos", f"{kpis['models']:,}")
    first_row[2].metric("Marcas", f"{kpis['brands']:,}")
    first_row[3].metric("Retailers", f"{kpis['retailers']:,}")
    second_row = st.columns(4)
    second_row[0].metric("Precio promedio", money(kpis["average_price"]))
    second_row[1].metric("Precio mínimo", money(kpis["minimum_price"]))
    second_row[2].metric("Precio máximo", money(kpis["maximum_price"]))
    second_row[3].metric("Registros válidos", f"{validity_rate:.1f}%", help=f"Duplicados eliminados: {quality['removed_duplicates']}")
    st.caption(f"Duplicados eliminados durante la última ETL: {quality['removed_duplicates']:,}")

    if not filtered.empty:
        left, right = st.columns(2)
        category_prices = category_average_prices(filtered)
        left.plotly_chart(px.bar(category_prices, x="category", y="price", title="Precio promedio por categoría",
                                 labels={"category": "Categoría", "price": f"Precio promedio ({active_currency})"},
                                 color_discrete_sequence=["#2f5bea"]), width="stretch")
        retailer_counts = retailer_product_counts(filtered)
        right.plotly_chart(px.bar(retailer_counts, x="retailer", y="products", title="Modelos por retailer",
                                  labels={"retailer": "Retailer", "products": "Modelos únicos"},
                                  color_discrete_sequence=["#60708f"]), width="stretch")

with tabs[1]:
    st.header("Análisis de productos")
    st.markdown('<p class="section-copy">Distribución del surtido, extremos de precios y oportunidades de comparación.</p>', unsafe_allow_html=True)
    if filtered.empty:
        st.info("No hay productos disponibles para analizar con los filtros actuales.")
    else:
        left, right = st.columns(2)
        share = brand_product_share(filtered)
        left.plotly_chart(px.pie(share, names="brand", values="products", hole=0.48,
                                 title="Participación de modelos por marca",
                                 color_discrete_sequence=px.colors.qualitative.Safe), width="stretch")
        right.plotly_chart(px.histogram(filtered, x="price", nbins=30, title="Distribución de precios",
                                        labels={"price": f"Precio ({active_currency})", "count": "Registros"},
                                        color_discrete_sequence=["#2f5bea"]), width="stretch")

        expensive, affordable = st.columns(2)
        expensive_data = filtered.nlargest(10, "price")[["product", "model", "retailer", "price"]]
        affordable_data = filtered.nsmallest(10, "price")[["product", "model", "retailer", "price"]]
        expensive.subheader("Top 10 productos más caros")
        expensive.dataframe(expensive_data, hide_index=True, width="stretch",
                            column_config={"price": st.column_config.NumberColumn("Precio", format="%.2f")})
        affordable.subheader("Top 10 productos más baratos")
        affordable.dataframe(affordable_data, hide_index=True, width="stretch",
                             column_config={"price": st.column_config.NumberColumn("Precio", format="%.2f")})

        st.subheader("Mayores diferencias de precio entre retailers")
        gaps = price_gaps(filtered, 10)
        if gaps.empty:
            st.info("Se necesitan al menos dos retailers por modelo para calcular diferencias de precio.")
        else:
            st.plotly_chart(px.bar(gaps.sort_values("price_gap"), x="price_gap", y="model", orientation="h",
                                   labels={"price_gap": f"Diferencia ({active_currency})", "model": "Modelo"},
                                   color_discrete_sequence=["#2f5bea"]), width="stretch")
            st.dataframe(gaps, hide_index=True, width="stretch",
                         column_config={name: st.column_config.NumberColumn(format="%.2f")
                                        for name in ("min_price", "max_price", "average_price", "price_gap")})

with tabs[2]:
    st.header("Comparador")
    st.markdown('<p class="section-copy">Compará el precio de un mismo modelo entre los retailers disponibles.</p>', unsafe_allow_html=True)
    available_models = sorted(filtered["model"].dropna().unique())
    if not available_models:
        st.info("No hay modelos disponibles para comparar con los filtros actuales.")
    else:
        selected_model = st.selectbox("Producto o modelo", available_models, key="comparison_model")
        comparison, detail = compare_model(filtered, selected_model)
        comparison_columns = st.columns(5)
        comparison_columns[0].metric("Precio mínimo", money(comparison["minimum_price"]))
        comparison_columns[1].metric("Precio máximo", money(comparison["maximum_price"]))
        comparison_columns[2].metric("Precio promedio", money(comparison["average_price"]))
        comparison_columns[3].metric("Diferencia absoluta", money(comparison["absolute_difference"]))
        comparison_columns[4].metric("Diferencia porcentual", f"{comparison['percentage_difference']:.1f}%")
        if comparison["retailers"] < 2:
            st.info("Este modelo sólo tiene un retailer en la vista filtrada; no existe una diferencia competitiva.")
        else:
            st.plotly_chart(px.bar(detail, x="retailer", y="price", color="retailer",
                                   title=f"Precio por retailer · {selected_model}",
                                   labels={"retailer": "Retailer", "price": f"Precio ({active_currency})"}), width="stretch")
        display_table(detail)

with tabs[3]:
    st.header("Calidad de datos")
    st.markdown('<p class="section-copy">Trazabilidad de la última ejecución ETL y sus controles de validación.</p>', unsafe_allow_html=True)
    quality_columns = st.columns(5)
    quality_columns[0].metric("Registros procesados", f"{quality['input_rows']:,}")
    quality_columns[1].metric("Registros válidos", f"{quality['output_rows']:,}")
    quality_columns[2].metric("Registros rechazados", f"{quality['removed_invalid']:,}")
    quality_columns[3].metric("Duplicados eliminados", f"{quality['removed_duplicates']:,}")
    quality_columns[4].metric("Tasa de validez", f"{quality['validity_rate']:.1f}%")
    flow = pd.DataFrame({"Resultado": ["Válidos", "Rechazados", "Duplicados"],
                         "Registros": [quality["output_rows"], quality["removed_invalid"], quality["removed_duplicates"]]})
    st.plotly_chart(px.bar(flow, x="Resultado", y="Registros", title="Resultado del proceso ETL",
                           color="Resultado", color_discrete_map={"Válidos": "#2f5bea", "Rechazados": "#c65d4b", "Duplicados": "#8a94a6"}),
                    width="stretch")
    reasons = quality.get("rejection_reasons", {})
    st.subheader("Motivos de rechazo")
    if reasons:
        reason_frame = pd.DataFrame(reasons.items(), columns=["Motivo", "Registros"])
        st.dataframe(reason_frame, hide_index=True, width="stretch")
    else:
        st.info("El reporte ETL actual no contiene un desglose de motivos de rechazo.")

with tabs[4]:
    st.header("Exportación")
    st.markdown('<p class="section-copy">Revisá la vista activa y descargala en Excel para análisis operativo.</p>', unsafe_allow_html=True)
    if filtered.empty:
        st.info("No hay registros para exportar con los filtros actuales.")
    else:
        display_table(filtered.sort_values(["category", "brand", "model", "price"]))
        export_frame = filtered[["product", "model", "brand", "category", "retailer", "price", "currency",
                                 "observed_at", "source", "external_product_id", "url"]].copy()
        export_frame.columns = ["Producto", "Modelo", "Marca", "Categoría", "Retailer", "Precio", "Moneda",
                                "Fecha", "Fuente", "ID externo", "URL"]
        st.download_button("Descargar vista filtrada en Excel", data=to_excel_bytes(export_frame),
                           file_name="retail_intelligence_filtrado.xlsx",
                           mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                           width="stretch")

with tabs[5]:
    st.header("Histórico de precios")
    st.markdown('<p class="section-copy">Evolución temporal, cambios y volatilidad por modelo y retailer.</p>', unsafe_allow_html=True)
    filtered_models = set(filtered["model"].dropna())
    history_scope = history.loc[history["model"].isin(filtered_models)].copy()
    if brands:
        history_scope = history_scope.loc[history_scope["brand"].isin(brands)]
    if categories:
        history_scope = history_scope.loc[history_scope["category"].isin(categories)]
    if retailers:
        history_scope = history_scope.loc[history_scope["retailer"].isin(retailers)]
    if sources:
        history_scope = history_scope.loc[history_scope["source"].isin(sources)]
    history_scope = history_scope.loc[history_scope["currency"].eq(active_currency)]

    if history_scope.empty:
        st.info("No hay observaciones históricas para los filtros actuales. Ejecutá la carga histórica o ampliá los filtros.")
    else:
        history_scope["observed_at"] = pd.to_datetime(history_scope["observed_at"], errors="coerce")
        history_scope["price"] = pd.to_numeric(history_scope["price"], errors="coerce")
        history_scope = history_scope.dropna(subset=["observed_at", "price"])
        controls = st.columns(3)
        history_model = controls[0].selectbox("Modelo histórico", sorted(history_scope["model"].unique()), key="history_model")
        model_history = history_scope.loc[history_scope["model"].eq(history_model)]
        history_retailer = controls[1].selectbox("Retailer histórico", sorted(model_history["retailer"].unique()), key="history_retailer")
        period_label = controls[2].selectbox("Período", ["30 días", "90 días", "180 días", "Todo el histórico"], index=1, key="history_period")
        series = model_history.loc[model_history["retailer"].eq(history_retailer)].sort_values("observed_at")
        days_by_period = {"30 días": 30, "90 días": 90, "180 días": 180}
        if period_label in days_by_period and not series.empty:
            cutoff = series["observed_at"].max() - pd.DateOffset(days=int(days_by_period[period_label] - 1))
            series = series.loc[series["observed_at"].ge(cutoff)]

        if series.empty:
            st.info("No existen observaciones para el modelo, retailer y período seleccionados.")
        else:
            metrics = historical_metrics(series)
            variation = period_variation(series)
            metric_columns = st.columns(6)
            metric_columns[0].metric("Precio actual", money(metrics["current_price"]),
                                     delta=f"{metrics['absolute_change']:+,.2f}")
            metric_columns[1].metric("Mínimo histórico", money(metrics["minimum_price"]))
            metric_columns[2].metric("Máximo histórico", money(metrics["maximum_price"]))
            metric_columns[3].metric("Promedio histórico", money(metrics["average_price"]))
            metric_columns[4].metric("Variación del período", f"{variation['percentage']:+.1f}%",
                                     help=money(variation["absolute"]))
            change_date = metrics["last_change_at"]
            metric_columns[5].metric("Último cambio", change_date.strftime("%d/%m/%Y") if change_date is not None else "Sin cambios")
            st.caption(f"Cambios registrados: {metrics['change_count']:,} · Observaciones visibles: {len(series):,}")
            if len(series) == 1:
                st.info("Sólo existe una observación; todavía no es posible calcular una tendencia.")
            st.plotly_chart(px.line(series, x="observed_at", y="price", markers=True,
                                    title=f"Evolución de {history_model} en {history_retailer}",
                                    labels={"observed_at": "Fecha", "price": f"Precio ({active_currency})"},
                                    color_discrete_sequence=["#2f5bea"]), width="stretch")
            history_table = series[["observed_at", "price", "currency", "source", "external_product_id", "loaded_at"]].sort_values("observed_at", ascending=False)
            history_table.columns = ["Fecha de observación", "Precio", "Moneda", "Fuente", "ID externo", "Fecha de carga"]
            st.dataframe(history_table, hide_index=True, width="stretch",
                         column_config={"Precio": st.column_config.NumberColumn(format="%.2f")})
            st.download_button("Descargar histórico seleccionado", data=to_excel_bytes(history_table),
                               file_name=f"historico_{history_model}_{history_retailer}.xlsx",
                               mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")

        st.subheader("Rankings históricos")
        latest_date = history_scope["observed_at"].max()
        ranking_days = days_by_period.get(period_label)
        ranking_scope = history_scope
        if ranking_days:
            ranking_scope = ranking_scope.loc[
                ranking_scope["observed_at"].ge(latest_date - pd.DateOffset(days=int(ranking_days - 1)))
            ]
        rankings = historical_rankings(ranking_scope)
        ranking_tabs = st.tabs(["Mayores subas", "Mayores bajas", "Mayor volatilidad", "Sin cambios", "Variación por retailer"])
        ranking_tabs[0].dataframe(rankings["increases"], hide_index=True, width="stretch")
        ranking_tabs[1].dataframe(rankings["decreases"], hide_index=True, width="stretch")
        ranking_tabs[2].dataframe(rankings["volatile"], hide_index=True, width="stretch")
        if rankings["unchanged"].empty:
            ranking_tabs[3].info("No hay productos sin cambios en el período seleccionado.")
        else:
            ranking_tabs[3].dataframe(rankings["unchanged"], hide_index=True, width="stretch")
        ranking_tabs[4].plotly_chart(px.bar(rankings["retailers"], x="retailer", y="variation_pct",
                                             title="Variación promedio por retailer",
                                             labels={"retailer": "Retailer", "variation_pct": "Variación promedio (%)"},
                                             color_discrete_sequence=["#60708f"]), width="stretch")

with tabs[6]:
    st.header("Ejecuciones")
    st.markdown('<p class="section-copy">Supervisión del pipeline automatizado, sus métricas y estado operativo.</p>', unsafe_allow_html=True)
    system_columns = st.columns(5)
    last_update = system_status["last_data_update"]
    maximum_date = system_status["maximum_observation_date"]
    system_columns[0].metric("Última actualización", last_update.strftime("%d/%m/%Y %H:%M") if pd.notna(last_update) else "Sin datos")
    system_columns[1].metric("Última ejecución", str(system_status["last_run_status"]).replace("_", " ").title())
    system_columns[2].metric("Observaciones totales", f"{system_status['total_observations']:,}")
    system_columns[3].metric("Fecha máxima disponible", maximum_date.strftime("%d/%m/%Y") if pd.notna(maximum_date) else "Sin datos")
    system_columns[4].metric("Errores recientes", f"{system_status['recent_errors']:,}")

    st.subheader("Integración externa · Best Buy")
    bestbuy_runs = pipeline_runs.loc[pipeline_runs["source"].eq("bestbuy_products_api")]
    real_observations = history.loc[history["source"].eq("bestbuy_products_api")]
    integration_columns = st.columns(4)
    integration_columns[0].metric("Retailer externo", "Best Buy")
    integration_columns[1].metric("Observaciones reales", f"{len(real_observations):,}")
    if bestbuy_runs.empty:
        integration_columns[2].metric("Última integración", "Sin ejecuciones")
        integration_columns[3].metric("Errores de la fuente", "0")
        st.caption("El collector es opcional y permanece inactivo hasta configurar BESTBUY_ENABLED y una API key local.")
    else:
        latest_bestbuy = bestbuy_runs.iloc[0]
        integration_columns[2].metric("Última integración", str(latest_bestbuy["status"]).replace("_", " ").title())
        integration_columns[3].metric("Errores de la fuente", f"{int(bestbuy_runs['status'].eq('failed').sum()):,}")
        st.caption(
            f"Última ejecución: {latest_bestbuy['started_at']:%d/%m/%Y %H:%M} · "
            f"Solicitudes: {int(latest_bestbuy['requests_made']):,} · Páginas: {int(latest_bestbuy['pages_processed']):,}"
        )
        if latest_bestbuy["error_message"]:
            st.warning(f"Último error registrado: {latest_bestbuy['error_message']}")

    if pipeline_runs.empty:
        st.info("Todavía no existen ejecuciones registradas. Ejecutá `python scripts/run_pipeline.py` para iniciar el pipeline supervisado.")
    else:
        latest_run = pipeline_runs.iloc[0]
        st.subheader("Última ejecución")
        run_columns = st.columns(6)
        run_columns[0].metric("Estado", str(latest_run["status"]).replace("_", " ").title())
        run_columns[1].metric("Duración", f"{float(latest_run['duration_seconds'] or 0):.2f} s")
        run_columns[2].metric("Recibidos", f"{int(latest_run['received']):,}")
        run_columns[3].metric("Nuevos", f"{int(latest_run['inserted']):,}")
        run_columns[4].metric("Duplicados", f"{int(latest_run['duplicates_skipped']):,}")
        run_columns[5].metric("Rechazados", f"{int(latest_run['rejected']):,}")
        st.caption(
            f"Solicitudes: {int(latest_run['requests_made']):,} · Páginas: {int(latest_run['pages_processed']):,} · "
            f"Normalizados: {int(latest_run['normalized']):,}"
        )

        completed = pipeline_runs.loc[pipeline_runs["status"].ne("running")]
        success_rate = completed["status"].isin(["success", "partial_success"]).mean() * 100 if not completed.empty else 0.0
        st.metric("Tasa de éxito", f"{success_rate:.1f}%")
        charts = st.columns(3)
        status_counts = pipeline_runs.groupby("status", as_index=False).size()
        charts[0].plotly_chart(px.pie(status_counts, names="status", values="size", hole=0.45,
                                      title="Ejecuciones por estado"), width="stretch")
        duration_data = pipeline_runs.dropna(subset=["duration_seconds"]).sort_values("started_at")
        charts[1].plotly_chart(px.line(duration_data, x="started_at", y="duration_seconds", markers=True,
                                       title="Duración de ejecuciones",
                                       labels={"started_at": "Inicio", "duration_seconds": "Segundos"}), width="stretch")
        processed = pipeline_runs.sort_values("started_at")
        charts[2].plotly_chart(px.bar(processed, x="started_at", y=["inserted", "duplicates_skipped", "rejected"],
                                      title="Registros por ejecución", labels={"started_at": "Inicio", "value": "Registros"}),
                               width="stretch")

        st.subheader("Historial reciente")
        st.dataframe(pipeline_runs, hide_index=True, width="stretch",
                     column_config={"duration_seconds": st.column_config.NumberColumn("Duración (s)", format="%.2f")})
        run_options = {f"{row.started_at:%d/%m/%Y %H:%M:%S} · {row.source} · {row.status}": row.run_id
                       for row in pipeline_runs.itertuples()}
        selected_label = st.selectbox("Detalle de ejecución", list(run_options), key="selected_pipeline_run")
        detail = pipeline_runs.loc[pipeline_runs["run_id"].eq(run_options[selected_label])].iloc[0]
        st.json({
            "run_id": detail["run_id"], "status": detail["status"], "source": detail["source"],
            "started_at": str(detail["started_at"]), "finished_at": str(detail["finished_at"]),
            "duration_seconds": detail["duration_seconds"], "received": int(detail["received"]),
            "requests_made": int(detail["requests_made"]), "pages_processed": int(detail["pages_processed"]),
            "normalized": int(detail["normalized"]),
            "inserted": int(detail["inserted"]), "duplicates_skipped": int(detail["duplicates_skipped"]),
            "rejected": int(detail["rejected"]), "process_version": detail["process_version"],
            "error_message": detail["error_message"],
        })
