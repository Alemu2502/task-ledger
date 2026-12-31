"""12-Factor environment configuration loader."""

from dataclasses import dataclass
import os
from pathlib import Path


def _load_dotenv(env_path: str = ".env") -> None:
    path = Path(env_path)
    if not path.is_file():
        return
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip())


@dataclass(frozen=True, slots=True)
class Settings:
    database_url: str
    cors_origins: list[str]
    max_concurrency: int

    @classmethod
    def load(cls) -> "Settings":
        _load_dotenv()
        origins_raw = os.getenv("CORS_ORIGINS", "http://localhost:3000")
        concurrency = int(os.getenv("MAX_CONCURRENCY", "5"))
        if not (1 <= concurrency <= 100):
            raise ValueError("MAX_CONCURRENCY must be between 1 and 100")

        return cls(
            database_url=os.getenv("DATABASE_URL", "ledger.db"),
            cors_origins=[o.strip() for o in origins_raw.split(",") if o.strip()],
            max_concurrency=concurrency,
        )
