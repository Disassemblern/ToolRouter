"""env/compose.yaml pins Postgres, seeds it and keeps it on this machine."""

import json
import re
from pathlib import Path

ENV = Path(__file__).resolve().parents[2] / "env"
COMPOSE = (ENV / "compose.yaml").read_text(encoding="utf-8")
IMAGE = re.compile(r"^\s+image: (postgres:[\w.-]+@sha256:[0-9a-f]{64})$", re.MULTILINE)


def postgres_env() -> dict[str, str]:
    config = json.loads((ENV / "servers.M.json").read_text(encoding="utf-8"))
    env: dict[str, str] = config["mcpServers"]["postgres"]["env"]
    return env


def test_the_image_is_pinned_by_tag_and_digest() -> None:
    assert len(IMAGE.findall(COMPOSE)) == 1
    assert COMPOSE.count("image:") == 1


def test_the_seed_is_mounted_read_only() -> None:
    assert "- ./seed/postgres.sql:/docker-entrypoint-initdb.d/shop.sql:ro" in COMPOSE
    assert (ENV / "seed" / "postgres.sql").is_file()


def test_only_this_machine_can_connect_on_the_configs_port() -> None:
    env = postgres_env()
    assert f'- "{env["POSTGRES_HOST"]}:{env["POSTGRES_PORT"]}:5432"' in COMPOSE
    assert env["POSTGRES_HOST"] == "127.0.0.1"


def test_the_database_and_password_match_the_config() -> None:
    env = postgres_env()
    assert f"POSTGRES_DB: {env['POSTGRES_DATABASE']}" in COMPOSE
    assert f"POSTGRES_USER: {env['POSTGRES_USER']}" in COMPOSE
    assert "POSTGRES_PASSWORD: ${POSTGRES_PASSWORD:?" in COMPOSE
    assert env["POSTGRES_PASSWORD"] == "${POSTGRES_PASSWORD}"


def test_every_new_container_starts_from_the_seed() -> None:
    assert "tmpfs:\n            - /var/lib/postgresql\n" in COMPOSE
    assert "\nvolumes:" not in COMPOSE
