"""Configuration loader for the Driver Monitoring System.

Loads ``config.yaml`` and expands environment references so that no secret or
deployment-specific value is ever hardcoded. Supported reference syntax inside
string values:

    ${VAR}            -> value of env var VAR, or "" if unset
    ${VAR:-default}   -> value of env var VAR, or "default" if unset/empty

A ``.env`` file in the project root is loaded automatically if present.
"""

from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Any

import yaml

try:  # optional; .env is convenient but not required
    from dotenv import load_dotenv
except Exception:  # pragma: no cover - dotenv is a light dep but guard anyway
    load_dotenv = None

_PROJECT_ROOT = Path(__file__).resolve().parent
_DEFAULT_CONFIG_PATH = _PROJECT_ROOT / "config.yaml"

# ${VAR} or ${VAR:-default}
_ENV_PATTERN = re.compile(r"\$\{([A-Za-z_][A-Za-z0-9_]*)(?::-(.*?))?\}")


class Config(dict):
    """A dict with convenient dotted-path access.

    ``cfg.get_path("thresholds.ear_threshold")`` reads nested values without a
    chain of ``[]`` lookups and without raising on a missing branch.
    """

    def get_path(self, dotted: str, default: Any = None) -> Any:
        node: Any = self
        for part in dotted.split("."):
            if isinstance(node, dict) and part in node:
                node = node[part]
            else:
                return default
        return node


def _expand_env(value: str) -> str:
    def repl(match: "re.Match[str]") -> str:
        var, default = match.group(1), match.group(2)
        env_val = os.environ.get(var)
        if env_val is None or env_val == "":
            return default if default is not None else ""
        return env_val

    return _ENV_PATTERN.sub(repl, value)


def _expand(node: Any) -> Any:
    if isinstance(node, dict):
        return {k: _expand(v) for k, v in node.items()}
    if isinstance(node, list):
        return [_expand(v) for v in node]
    if isinstance(node, str):
        return _expand_env(node)
    return node


def load_config(path: "str | os.PathLike[str] | None" = None) -> Config:
    """Load and return the expanded configuration.

    Parameters
    ----------
    path:
        Optional path to a YAML config file. Defaults to ``config.yaml`` beside
        this module.
    """
    if load_dotenv is not None:
        env_file = _PROJECT_ROOT / ".env"
        if env_file.exists():
            load_dotenv(env_file)

    config_path = Path(path) if path is not None else _DEFAULT_CONFIG_PATH
    with open(config_path, "r", encoding="utf-8") as fh:
        raw = yaml.safe_load(fh) or {}

    return Config(_expand(raw))
