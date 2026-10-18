"""Explicit local configuration. Credentials are never fields in this object."""

import os
from dataclasses import asdict, dataclass
from pathlib import Path


class ConfigurationError(ValueError):
    pass


@dataclass
class RunConfig:
    model: str
    auth_mode: str = "subscription"
    persistence_dir: str | None = None
    max_iterations: int = 12
    timeout_seconds: float = 180

    def to_dict(self) -> dict:
        return asdict(self)

    def validate(self) -> None:
        if not self.model.strip() or self.auth_mode not in {"api_key", "subscription"}:
            raise ConfigurationError("set a model and valid authentication mode")
        if (type(self.max_iterations) is not int or not 1 <= self.max_iterations <= 12
                or not 0 < self.timeout_seconds <= 180):
            raise ConfigurationError("limits must be 1..12 iterations and >0..180 seconds")
        if self.auth_mode == "api_key":
            if not os.environ.get("AGENT_DEV_API_KEY"):
                raise ConfigurationError("set AGENT_DEV_API_KEY locally")
        elif (not self.persistence_dir
              or not (Path(self.persistence_dir) / "auth").is_dir()):
            raise ConfigurationError("set OH_PERSISTENCE_DIR to existing SDK authentication")


def load_config() -> RunConfig:
    config = RunConfig(
        model=os.environ.get("AGENT_DEV_MODEL", ""),
        auth_mode=os.environ.get("AGENT_DEV_AUTH_MODE", "subscription"),
        persistence_dir=os.environ.get("OH_PERSISTENCE_DIR"),
    )
    config.validate()
    return config
