"""Config loading (agent.yaml + .env) and secret access.

Secrets are looked up through the `secrets` name map, so the repo's .env names
(AURORA_ID, AURORA_PASSWORD) never need renaming. Secret values are registered
with the redactor the moment they are read.
"""
from __future__ import annotations

import copy
import hashlib
import json
import os
from pathlib import Path
from typing import Any

import yaml

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_CONFIG = REPO_ROOT / "testcase_gen" / "config" / "agent.yaml"


class ConfigError(ValueError):
    pass


class MissingSecret(KeyError):
    def __init__(self, name: str):
        super().__init__(name)
        self.name = name

    def __str__(self) -> str:  # never include values
        return f"secret {self.name!r} is not set in .env"


class Section:
    """Read-only attribute view over a nested dict."""

    def __init__(self, data: dict):
        object.__setattr__(self, "_data", data)

    def __getattr__(self, key: str) -> Any:
        try:
            v = self._data[key]
        except KeyError as e:
            raise AttributeError(key) from e
        return Section(v) if isinstance(v, dict) else v

    def __setattr__(self, key, value):
        raise AttributeError("config is read-only")

    def get(self, key: str, default=None):
        v = self._data.get(key, default)
        return Section(v) if isinstance(v, dict) else v

    def to_dict(self) -> dict:
        return copy.deepcopy(self._data)

    def __repr__(self) -> str:
        return f"Section({self._data!r})"


def _check_keys(user: dict, base: dict, where: str = "") -> None:
    for k, v in user.items():
        if k not in base:
            raise ConfigError(f"unknown config key: {where}{k}")
        if isinstance(v, dict) and isinstance(base[k], dict) and base[k] and k not in ("steps",):
            _check_keys(v, base[k], f"{where}{k}.")


def _merge(base: dict, over: dict) -> dict:
    out = copy.deepcopy(base)
    for k, v in over.items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = _merge(out[k], v)
        else:
            out[k] = copy.deepcopy(v)
    return out


class Config(Section):
    def path(self, key: str) -> Path:
        p = Path(self._data["paths"][key])
        return p if p.is_absolute() else REPO_ROOT / p

    @property
    def knowledge_dir(self) -> Path:
        return self.path("knowledge")

    @property
    def out_dir(self) -> Path:
        return self.path("out")

    def with_paths(self, **paths) -> "Config":
        d = self.to_dict()
        d["paths"].update({k: str(v) for k, v in paths.items()})
        return Config(d)

    def with_overrides(self, over: dict) -> "Config":
        return Config(_merge(self.to_dict(), over))

    def step_model(self, step: str) -> str:
        s = (self._data["llm"].get("steps") or {}).get(step) or {}
        return s.get("model") or self._data["llm"]["model"]


def load_config(path: str | Path | None = None, overrides: dict | None = None) -> Config:
    base = yaml.safe_load(DEFAULT_CONFIG.read_text(encoding="utf-8"))
    data = base
    if path and Path(path).resolve() != DEFAULT_CONFIG.resolve():
        user = yaml.safe_load(Path(path).read_text(encoding="utf-8")) or {}
        _check_keys(user, base)
        data = _merge(base, user)
    if overrides:
        _check_keys(overrides, base)
        data = _merge(data, overrides)
    return Config(data)


def config_hash(cfg: Section) -> str:
    """Hash of the settings that shape generation. `storage` only says where data is kept, so it is left
    out: switching backends must not change the hash recorded in every case file."""
    d = cfg.to_dict()
    d.pop("storage", None)
    return hashlib.sha256(json.dumps(d, sort_keys=True).encode()).hexdigest()[:16]


_ENV_LOADED = False


def load_env(path: str | Path | None = None) -> None:
    global _ENV_LOADED
    from dotenv import load_dotenv
    load_dotenv(Path(path) if path else REPO_ROOT / ".env", override=False)
    _ENV_LOADED = True


def secret(name: str, cfg: Section | None = None) -> str:
    """Return a secret by logical name (TEST_USER, ...). Raises MissingSecret."""
    if not _ENV_LOADED:
        load_env()
    cfg = cfg or load_config()
    env_name = (cfg.to_dict().get("secrets") or {}).get(name, name)
    val = os.environ.get(env_name)
    if not val:
        raise MissingSecret(name)
    from testcase_gen.agent.trace import register_secret
    register_secret(name, val)
    return val


def register_all_secrets(cfg: Section | None = None) -> None:
    """Register every configured secret that is set, so redaction covers them."""
    cfg = cfg or load_config()
    for logical in (cfg.to_dict().get("secrets") or {}):
        try:
            secret(logical, cfg)
        except MissingSecret:
            pass
