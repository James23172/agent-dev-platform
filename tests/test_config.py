import json

import pytest

from agent_dev.config import ConfigurationError, RunConfig, load_config


def test_missing_model(monkeypatch):
    monkeypatch.delenv("AGENT_DEV_MODEL", raising=False)
    with pytest.raises(ConfigurationError):
        load_config()


def test_api_secret_not_serialized(monkeypatch):
    monkeypatch.setenv("AGENT_DEV_MODEL", "test-model")
    monkeypatch.setenv("AGENT_DEV_AUTH_MODE", "api_key")
    monkeypatch.setenv("AGENT_DEV_API_KEY", "secret-never-save")
    config = load_config()
    config.validate()
    assert "secret-never-save" not in json.dumps(config.to_dict())


def test_subscription_uses_existing_directory(tmp_path):
    (tmp_path / "auth").mkdir()
    config = RunConfig("model", persistence_dir=str(tmp_path))
    config.validate()
    assert list(tmp_path.iterdir()) == [tmp_path / "auth"]


@pytest.mark.parametrize("kwargs", [
    {"auth_mode": "unknown"}, {"max_iterations": 13}, {"timeout_seconds": 181},
    {"max_iterations": 0}, {"timeout_seconds": 0},
])
def test_invalid_config(kwargs):
    with pytest.raises(ConfigurationError):
        RunConfig("model", **kwargs).validate()
