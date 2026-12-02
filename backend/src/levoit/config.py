"""Server settings, read from environment variables."""

import os
from dataclasses import dataclass
from pathlib import Path

ENV_PREFIX = "LEVOIT_"
DEFAULT_DATA_DIR = ".data"
DEFAULT_HOST = "127.0.0.1"
DEFAULT_PORT = 8765
# VeSync uses the time zone for timers and history requests.
DEFAULT_TIME_ZONE = "Europe/Prague"
TOKEN_FILE_NAME = "vesync-session.json"


@dataclass(frozen=True)
class Config:
    data_dir: Path
    host: str
    port: int
    time_zone: str

    @classmethod
    def from_env(cls) -> Config:
        def env(name: str, default: str) -> str:
            return os.environ.get(ENV_PREFIX + name, default)

        return cls(
            data_dir=Path(env("DATA_DIR", DEFAULT_DATA_DIR)),
            host=env("HOST", DEFAULT_HOST),
            port=int(env("PORT", str(DEFAULT_PORT))),
            time_zone=env("TIME_ZONE", DEFAULT_TIME_ZONE),
        )

    @property
    def token_file(self) -> Path:
        return self.data_dir / TOKEN_FILE_NAME

    def prepare_data_dir(self) -> None:
        """Create the data directory, readable only by its owner where supported."""
        self.data_dir.mkdir(parents=True, exist_ok=True)
        if os.name == "posix":
            self.data_dir.chmod(0o700)
