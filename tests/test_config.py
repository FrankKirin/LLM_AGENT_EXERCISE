from infra.settings import get_settings, settings


def test_settings_loaded_from_test_env():
    current = get_settings()

    assert current.llm_api_key.get_secret_value() == "test-key"
    assert current.embedding_api_key.get_secret_value() == "test-key"
    assert current.service_name == "llm-agent-server"


def test_lazy_settings_proxy_is_transparent():
    assert settings.service_name == get_settings().service_name
    assert settings.env.value == "development"
