from __future__ import annotations

from pathlib import Path

from scripts import setup_docker_env


def configure_paths(monkeypatch, tmp_path: Path) -> tuple[Path, Path]:
    dotenv = tmp_path / ".env"
    docker_env = tmp_path / ".env.docker"
    example = tmp_path / ".env.example"
    example.write_text("APP_HOST=127.0.0.1\nAPP_PORT=8000\n", encoding="utf-8")
    monkeypatch.setattr(setup_docker_env, "DOTENV", dotenv)
    monkeypatch.setattr(setup_docker_env, "DOCKER_ENV", docker_env)
    monkeypatch.setattr(setup_docker_env, "EXAMPLE", example)
    return dotenv, docker_env


def test_setup_generates_private_docker_key_without_printing_it(monkeypatch, tmp_path, capsys):
    dotenv, docker_env = configure_paths(monkeypatch, tmp_path)

    assert setup_docker_env.main() == 0

    output = capsys.readouterr().out
    key = setup_docker_env.read_key(docker_env)
    assert dotenv.read_text(encoding="utf-8") == setup_docker_env.EXAMPLE.read_text(encoding="utf-8")
    assert key is not None and len(key) >= 32
    assert key not in output
    assert docker_env.stat().st_mode & 0o777 == 0o600
    assert dotenv.stat().st_mode & 0o777 == 0o600


def test_setup_preserves_existing_configuration_and_hardens_permissions(
    monkeypatch, tmp_path, capsys
):
    dotenv, docker_env = configure_paths(monkeypatch, tmp_path)
    dotenv.write_text("APP_PORT=8123\nCUSTOM=value\n", encoding="utf-8")
    existing_key = "k" * 64
    docker_env.write_text(
        f"NIMBUS_DOCKER_API_KEY={existing_key}\n", encoding="utf-8"
    )
    dotenv.chmod(0o644)
    docker_env.chmod(0o644)

    assert setup_docker_env.main() == 0

    output = capsys.readouterr().out
    assert dotenv.read_text(encoding="utf-8") == "APP_PORT=8123\nCUSTOM=value\n"
    assert setup_docker_env.read_key(docker_env) == existing_key
    assert "NIMBUS_DOCKER_FRONTEND_PORT=5175" in docker_env.read_text(encoding="utf-8")
    assert existing_key not in output
    assert dotenv.stat().st_mode & 0o777 == 0o600
    assert docker_env.stat().st_mode & 0o777 == 0o600


def test_setup_replaces_short_docker_key(monkeypatch, tmp_path, capsys):
    _, docker_env = configure_paths(monkeypatch, tmp_path)
    docker_env.write_text("NIMBUS_DOCKER_API_KEY=short\n", encoding="utf-8")

    assert setup_docker_env.main() == 0

    output = capsys.readouterr().out
    key = setup_docker_env.read_key(docker_env)
    assert key is not None and len(key) >= 32
    assert key != "short"
    assert key not in output
    assert docker_env.stat().st_mode & 0o777 == 0o600
