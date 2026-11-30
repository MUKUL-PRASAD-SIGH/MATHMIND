"""README setup: `cp .env.example .env` must give a backend that starts."""

from pathlib import Path

import pytest

from app.core.config import REPO_ROOT, Settings

pytestmark = pytest.mark.unit


def test_env_example_parses() -> None:
    s = Settings(_env_file=REPO_ROOT / ".env.example")  # type: ignore[call-arg]
    assert s.cors_origins == ["http://localhost:5173"]
    assert s.ollama_url == "http://localhost:11434"


@pytest.mark.parametrize(
    ("raw", "origins"),
    [
        ("http://localhost:5173", ["http://localhost:5173"]),  # .env.example
        ("http://a:1, http://b:2", ["http://a:1", "http://b:2"]),
        ('["http://localhost:8080"]', ["http://localhost:8080"]),  # docker-compose.yml
    ],
)
def test_cors_origins_plain_list_or_json(raw: str, origins: list[str], tmp_path: Path) -> None:
    env = tmp_path / ".env"
    env.write_text(f"CORS_ORIGINS={raw}\n", encoding="utf-8")
    assert Settings(_env_file=env).cors_origins == origins  # type: ignore[call-arg]
