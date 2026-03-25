"""Tests for oncoci.config."""

import os

import pytest
import yaml

from oncoci.config import ConfigError, get_api_key, write_api_key


def test_env_var_takes_priority(monkeypatch, tmp_path):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-ant-env-key")
    # Even if config file exists with a different key, env var wins
    config_file = tmp_path / "config.yaml"
    config_file.write_text(yaml.dump({"api_key": "sk-ant-file-key"}))
    monkeypatch.setattr("oncoci.config.CONFIG_FILE", config_file)

    assert get_api_key() == "sk-ant-env-key"


def test_reads_from_config_file(tmp_path, monkeypatch):
    config_file = tmp_path / "config.yaml"
    config_file.write_text(yaml.dump({"api_key": "sk-ant-file-key"}))
    monkeypatch.setattr("oncoci.config.CONFIG_FILE", config_file)

    assert get_api_key() == "sk-ant-file-key"


def test_missing_raises_config_error(tmp_path, monkeypatch):
    monkeypatch.setattr("oncoci.config.CONFIG_FILE", tmp_path / "nonexistent.yaml")
    with pytest.raises(ConfigError, match="oncoci init"):
        get_api_key()


def test_config_file_empty_key_raises(tmp_path, monkeypatch):
    config_file = tmp_path / "config.yaml"
    config_file.write_text(yaml.dump({"api_key": ""}))
    monkeypatch.setattr("oncoci.config.CONFIG_FILE", config_file)
    with pytest.raises(ConfigError):
        get_api_key()


def test_write_api_key_creates_file(tmp_path, monkeypatch):
    config_dir = tmp_path / "oncoci"
    config_file = config_dir / "config.yaml"
    monkeypatch.setattr("oncoci.config.CONFIG_DIR", config_dir)
    monkeypatch.setattr("oncoci.config.CONFIG_FILE", config_file)

    write_api_key("sk-ant-test-key")

    assert config_file.exists()
    with open(config_file) as f:
        data = yaml.safe_load(f)
    assert data["api_key"] == "sk-ant-test-key"
    # File should be owner-readable only
    assert oct(config_file.stat().st_mode)[-3:] == "600"
