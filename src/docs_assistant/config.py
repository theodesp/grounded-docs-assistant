from collections.abc import Mapping
from dataclasses import dataclass

DEFAULT_THRESHOLD = 0.35
DEFAULT_MODEL = "claude-sonnet-5-5"
DEFAULT_INDEX = "./index"


class ConfigError(Exception):
    pass


@dataclass(frozen=True)
class Config:
    threshold: float
    index_path: str
    model_name: str
    api_key: str | None


def load_config(env: Mapping[str, str]) -> Config:
    raw = env.get("DOCS_ASSISTANT_THRESHOLD") or ""
    if raw == "":
        threshold = DEFAULT_THRESHOLD
    else:
        try:
            threshold = float(raw)
        except ValueError as error:
            raise ConfigError("DOCS_ASSISTANT_THRESHOLD must be a number between 0 and 1") from error
        if not 0.0 <= threshold <= 1.0:
            raise ConfigError("DOCS_ASSISTANT_THRESHOLD must be between 0 and 1")
    return Config(
        threshold=threshold,
        index_path=env.get("DOCS_ASSISTANT_INDEX") or DEFAULT_INDEX,
        model_name=env.get("DOCS_ASSISTANT_MODEL") or DEFAULT_MODEL,
        api_key=env.get("ANTHROPIC_API_KEY") or None,
    )
