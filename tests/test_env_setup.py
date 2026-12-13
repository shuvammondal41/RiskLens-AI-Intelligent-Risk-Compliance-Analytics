import importlib.util
import stat
from pathlib import Path
from tempfile import TemporaryDirectory


def test_env_creation() -> None:
    spec = importlib.util.spec_from_file_location(
        "create_env", Path(__file__).parents[1] / "infra/create_env.py"
    )
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    with TemporaryDirectory() as directory:
        root = Path(directory)
        (root / ".env.example").write_text(
            "POSTGRES_PASSWORD=\nDB_PASSWORD=\nMIGRATION_PASSWORD=\n"
        )
        module.create_env(root)
        output = root / ".env"
        credentials = [line.split("=", 1)[1] for line in output.read_text().splitlines()]
        assert len(set(credentials)) == 3 and all(len(value) == 64 for value in credentials)
        assert stat.S_IMODE(output.stat().st_mode) == 0o600
        before = output.read_bytes()
        try:
            module.create_env(root)
        except FileExistsError:
            pass
        else:
            raise AssertionError("Existing credentials overwritten")
        assert output.read_bytes() == before


if __name__ == "__main__":
    test_env_creation()
    print("Environment setup self-check passed; credentials not printed.")


def test_add_auth_key_preserves_existing_private_secrets(tmp_path):
    spec = importlib.util.spec_from_file_location(
        "create_env", Path(__file__).parents[1] / "infra/create_env.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    env = tmp_path / ".env"
    original = "DB_PASSWORD=private-existing-test-only\n"
    env.write_text(original)
    env.chmod(0o600)
    module.add_auth_key(tmp_path)
    body = env.read_text()
    assert body.startswith(original)
    assert len(body.split("AUTH_SIGNING_KEY=")[1].strip()) == 64
    try:
        module.add_auth_key(tmp_path)
    except ValueError:
        pass
    else:
        raise AssertionError("Configured secret overwritten")
    assert env.read_text() == body


def test_add_auth_key_refuses_public_file_and_symlink(tmp_path):
    import pytest

    spec = importlib.util.spec_from_file_location(
        "create_env", Path(__file__).parents[1] / "infra/create_env.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    env = tmp_path / ".env"
    env.write_text("DB_PASSWORD=test-only\n")
    env.chmod(0o644)
    with pytest.raises(ValueError):
        module.add_auth_key(tmp_path)
    env.unlink()
    target = tmp_path / "target"
    target.write_text("untouched")
    env.symlink_to(target)
    with pytest.raises(OSError):
        module.add_auth_key(tmp_path)
    assert target.read_text() == "untouched"
