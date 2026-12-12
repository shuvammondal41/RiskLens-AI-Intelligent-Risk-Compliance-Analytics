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
