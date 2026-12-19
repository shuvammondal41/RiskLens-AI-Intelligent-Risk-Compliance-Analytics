"""Read from stdin inside a disposable Linux API image without network access."""

import os
import secrets
import subprocess
import time
from http.client import HTTPConnection
from pathlib import Path

env = dict(
    os.environ,
    ENVIRONMENT="production",
    AUTH_SIGNING_KEY=secrets.token_hex(32),
    DB_PASSWORD=secrets.token_hex(32),
    CORS_ORIGINS='["https://portfolio.invalid"]',
)
started = time.monotonic()
with subprocess.Popen(
    ["uvicorn", "app.main:create_app", "--factory", "--host", "127.0.0.1", "--no-access-log"],
    env=env,
) as api:
    try:
        while time.monotonic() - started < 120 and api.poll() is None:
            http = HTTPConnection("127.0.0.1", 8000, timeout=2)
            try:
                http.request("GET", "/api/v1/health")
                if http.getresponse().status == 200:
                    break
            except ConnectionRefusedError:
                time.sleep(0.05)
            finally:
                http.close()
        else:
            raise RuntimeError("Health probe failed")
        print(f"Healthy in {time.monotonic() - started:.3f}s")
        for line in Path(f"/proc/{api.pid}/status").read_text().splitlines():
            if line.startswith(("VmRSS:", "VmHWM:")):
                print(line)
        for name in ("current", "peak"):
            file = Path("/sys/fs/cgroup/memory." + name)
            if file.exists():
                print(name, file.read_text().strip(), "bytes including probe")
    finally:
        api.terminate()
        api.wait(timeout=15)
