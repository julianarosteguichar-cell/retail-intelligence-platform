from streamlit.testing.v1 import AppTest


def launch_app():
    app = AppTest.from_file("app.py", default_timeout=30).run()
    assert not app.exception
    return app


def test_dashboard_loads_all_main_sections_and_components():
    app = launch_app()
    tab_labels = [tab.label for tab in app.tabs]
    assert tab_labels[:6] == [
        "Resumen ejecutivo", "Análisis de productos", "Comparador", "Calidad de datos", "Exportación", "Histórico de precios"
    ]
    assert "Ejecuciones" in tab_labels
    assert set(["Mayores subas", "Mayores bajas", "Mayor volatilidad", "Sin cambios", "Variación por retailer"]).issubset(tab_labels)
    assert [metric.label for metric in app.metric[:8]] == [
        "Productos analizados", "Modelos únicos", "Marcas", "Retailers", "Precio promedio",
        "Precio mínimo", "Precio máximo", "Registros válidos",
    ]
    assert app.metric[0].value == "443"
    assert app.metric[1].value == "175"
    assert app.metric[2].value == "8"
    assert app.metric[3].value == "5"
    assert [item.label for item in app.multiselect] == ["Marca", "Categoría", "Retailer", "Fuente"]
    assert len(app.slider) == 1
    assert len(app.text_input) == 1
    assert len(app.selectbox) == 6
    assert "Moneda" in [item.label for item in app.selectbox]
    assert "Detalle de ejecución" in [item.label for item in app.selectbox]
    assert len(app.get("plotly_chart")) >= 9
    assert len(app.get("download_button")) == 2


def test_global_filters_update_metrics_and_empty_state():
    app = launch_app()
    app.multiselect[0].set_value(["Auron"]).run()
    assert not app.exception
    assert app.metric[2].value == "1"

    app.multiselect[1].set_value(["Laptops"]).run()
    assert not app.exception
    assert app.metric[1].value == "2"

    app.text_input[0].set_value("MODEL-THAT-DOES-NOT-EXIST").run()
    assert not app.exception
    assert app.metric[0].value == "0"
    assert any("No hay resultados" in warning.value for warning in app.warning)


def test_comparator_and_quality_sections_have_expected_metrics():
    app = launch_app()
    labels = [metric.label for metric in app.metric]
    assert "Diferencia absoluta" in labels
    assert "Diferencia porcentual" in labels
    assert "Registros procesados" in labels
    assert "Registros rechazados" in labels
    assert "Duplicados eliminados" in labels
    assert "Tasa de validez" in labels
    assert "Precio actual" in labels
    assert "Mínimo histórico" in labels
    assert "Variación del período" in labels
    assert "Última actualización" in labels
    assert "Observaciones totales" in labels
    assert "Errores recientes" in labels
    assert "Observaciones reales" in labels
    assert any(frame.value.shape[0] == 1 for frame in app.dataframe)  # One rejection reason: invalid price.
