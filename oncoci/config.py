"""Configuration — loads API key from env var (priority) or ~/.oncoci/config.yaml."""

import os
from pathlib import Path

import yaml

CONFIG_DIR = Path.home() / ".oncoci"
CONFIG_FILE = CONFIG_DIR / "config.yaml"


class ConfigError(Exception):
    pass


def get_api_key() -> str:
    """Return Anthropic API key. Env var takes priority over config file."""
    key = os.environ.get("ANTHROPIC_API_KEY", "").strip()
    if key:
        return key

    if CONFIG_FILE.exists():
        with open(CONFIG_FILE) as f:
            data = yaml.safe_load(f) or {}
        key = (data.get("api_key") or "").strip()
        if key:
            return key

    raise ConfigError(
        "Anthropic API key not found.\n"
        "Run `oncoci init` to configure, or set the ANTHROPIC_API_KEY environment variable."
    )


def write_api_key(key: str) -> None:
    """Write API key to ~/.oncoci/config.yaml."""
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    with open(CONFIG_FILE, "w") as f:
        yaml.dump({"api_key": key}, f)
    CONFIG_FILE.chmod(0o600)  # owner read/write only
