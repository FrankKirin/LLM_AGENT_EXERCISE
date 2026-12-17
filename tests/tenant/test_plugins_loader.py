import pytest

from infra.saas_platform.plugins.plugin_loader import (
    instantiate_plugin,
    load_pulgin_class,
)


def test_load_valid_plugin():
    plugin = instantiate_plugin(
        "infra.saas_platform.plugins.fetch_weather:FetchWeather",
        {"location": "Beijing"},
    )
    node_name, runnable = plugin.build_sub_graph()

    assert node_name == "weather_worker"
    assert hasattr(runnable, "ainvoke")


def test_load_invalid_plugin_path():
    with pytest.raises(RuntimeError):
        load_pulgin_class("not_exist_module:NoClass")
