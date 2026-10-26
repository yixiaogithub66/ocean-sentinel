"""Exercise real Vite proxy loss/recovery without touching production listeners.

Run with the existing backend environment::

    backend/.venv/Scripts/python.exe scripts/test_proxy_recovery.py

For the lightweight startup-only probe, use scripts/check_web_gateway.py.

The integration mode creates a temporary, minimal frontend and starts isolated
Vite processes on port 5174. It never changes the project's configuration,
branches, 5173 process, or backend process. The real local backend must already
be available on port 8000. Only health reads and deliberately invalid logins are
sent; no .env file, real password, or access token is read.

An absent auto-discovered configuration is Vite's configFile=false/default case.
The CLI spelling ``--config false`` would instead name a file called "false";
the reproduction therefore removes only a temporary fixture configuration.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import socket
import subprocess
import tempfile
import time
import uuid
from collections.abc import Callable
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import BinaryIO, Self

import httpx

if __package__:
    from .check_web_gateway import check_gateway
else:
    from check_web_gateway import check_gateway


PROJECT_ROOT = Path(__file__).resolve().parents[1]
VITE_CLI = PROJECT_ROOT / "frontend/node_modules/vite/bin/vite.js"
BACKEND_ORIGIN = "http://127.0.0.1:8000"
TEST_PORT = 5174
TEST_ORIGIN = f"http://127.0.0.1:{TEST_PORT}"
FIXTURE_TITLE = "ocean-sentinel-isolated-proxy-fixture"
CONFIG_SOURCE = """export default {
  server: {
    proxy: { '/api': { target: 'http://127.0.0.1:8000', changeOrigin: true } }
  }
};
"""


@dataclass(frozen=True)
class ProxyProbe:
    health_status: int | None
    health_content_type: str
    service: str | None
    database: str | None
    login_status: int | None
    login_json_detail: bool
    transport_error: str | None = None

    @property
    def healthy(self) -> bool:
        return (
            self.health_status == 200
            and self.health_content_type == "application/json"
            and self.service == "ocean-sentinel"
            and self.database == "connected"
            and self.login_status == 401
            and self.login_json_detail
        )


def json_object(response: httpx.Response) -> dict:
    try:
        result = response.json()
    except ValueError:
        return {}
    return result if isinstance(result, dict) else {}


def probe_proxy(client: httpx.Client, origin: str) -> ProxyProbe:
    """A 200 HTML fallback is unhealthy; both GET and POST must reach the API."""
    try:
        health = client.get(f"{origin}/api/v1/health")
        health_json = json_object(health)
        # Randomly generated, deliberately invalid credentials; never user secrets.
        nonce = uuid.uuid4().hex
        login = client.post(
            f"{origin}/api/v1/auth/login",
            json={
                "username": f"proxy-regression-{nonce[:12]}",
                "password": f"invalid-{nonce}",
            },
        )
        login_json = json_object(login)
        return ProxyProbe(
            health_status=health.status_code,
            health_content_type=health.headers.get("content-type", "")
            .split(";", 1)[0]
            .strip(),
            service=health_json.get("service"),
            database=health_json.get("database"),
            login_status=login.status_code,
            login_json_detail=isinstance(login_json.get("detail"), str),
        )
    except httpx.HTTPError as exc:
        return ProxyProbe(None, "", None, None, None, False, type(exc).__name__)


def require(condition: bool, message: str) -> None:
    if not condition:
        raise AssertionError(message)


def wait_until(
    condition: Callable[[], bool], message: str, *, timeout: float = 15
) -> None:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if condition():
            return
        time.sleep(0.1)
    raise TimeoutError(message)


class IsolatedVite:
    def __init__(self, directory: Path, *, explicit_config: bool):
        self.directory = directory
        self.config = directory / "vite.config.mjs"
        self.log_path = directory / (
            "explicit.log" if explicit_config else "automatic.log"
        )
        self.explicit_config = explicit_config
        self.process: subprocess.Popen[bytes] | None = None
        self.log_file: BinaryIO | None = None

    def __enter__(self) -> Self:
        node = shutil.which("node")
        if not node or not VITE_CLI.is_file():
            raise RuntimeError(
                "Node or local Vite is missing; complete the documented npm ci setup first"
            )
        command = [
            node,
            str(VITE_CLI),
            "--host",
            "127.0.0.1",
            "--port",
            str(TEST_PORT),
            "--strictPort",
        ]
        if self.explicit_config:
            command.extend(["--config", str(self.config.resolve())])
        self.log_file = self.log_path.open("wb")
        self.process = subprocess.Popen(
            command,
            cwd=self.directory,
            stdout=self.log_file,
            stderr=subprocess.STDOUT,
            creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0,
        )
        return self

    def __exit__(self, *_: object) -> None:
        if self.process and self.process.poll() is None:
            if os.name == "nt":
                # esbuild inherits the log handle. Stop only the process tree
                # rooted at the still-running Popen instance that we created.
                subprocess.run(
                    ["taskkill", "/PID", str(self.process.pid), "/T", "/F"],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    check=False,
                    timeout=5,
                    creationflags=subprocess.CREATE_NO_WINDOW,
                )
            else:
                self.process.terminate()
            try:
                self.process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                self.process.kill()
                self.process.wait(timeout=5)
        if self.log_file:
            self.log_file.close()

    def log_offset(self) -> int:
        return self.log_path.stat().st_size

    def log_after(self, offset: int) -> str:
        with self.log_path.open("rb") as log:
            log.seek(offset)
            return log.read().decode("utf-8", errors="replace")

    def wait_log(self, text: str, offset: int) -> None:
        wait_until(
            lambda: text in self.log_after(offset),
            f"Isolated Vite did not log {text!r}: {self.log_after(offset)[-2000:]}",
        )

    def wait_ready(self, client: httpx.Client) -> None:
        def ready() -> bool:
            if self.process and self.process.poll() is not None:
                raise RuntimeError(
                    f"Isolated Vite exited early: {self.log_after(0)[-2000:]}"
                )
            try:
                response = client.get(TEST_ORIGIN)
                return response.status_code == 200 and FIXTURE_TITLE in response.text
            except httpx.HTTPError:
                return False

        wait_until(ready, "Isolated Vite did not become ready on port 5174")


def record_case(
    cases: list[dict], name: str, probe: ProxyProbe, *, healthy: bool
) -> None:
    require(
        probe.healthy == healthy, f"{name}: unexpected proxy result: {asdict(probe)}"
    )
    gateway_check = check_gateway(TEST_PORT, timeout=3)
    require(
        gateway_check["healthy"] is healthy,
        f"{name}: startup gateway checker disagrees: {gateway_check}",
    )
    cases.append(
        {
            "name": name,
            "passed": True,
            "probe": asdict(probe),
            "startup_gateway_check": gateway_check,
        }
    )


def run_integration(client: httpx.Client) -> dict:
    backend = probe_proxy(client, BACKEND_ORIGIN)
    require(
        backend.healthy, f"Real backend is not ready on port 8000: {asdict(backend)}"
    )
    # Refuse to interfere with any listener, including another test run.
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as port_check:
        try:
            port_check.bind(("127.0.0.1", TEST_PORT))
        except OSError as exc:
            raise RuntimeError(
                "Port 5174 is occupied; no existing process was changed"
            ) from exc

    cases: list[dict] = []
    with tempfile.TemporaryDirectory(prefix="ocean-sentinel-proxy-") as temp:
        directory = Path(temp)
        config = directory / "vite.config.mjs"
        saved_config = directory / "removed-config.txt"
        config.write_text(CONFIG_SOURCE, encoding="utf-8")
        (directory / "index.html").write_text(
            f"<!doctype html><html><head><title>{FIXTURE_TITLE}</title></head><body>{FIXTURE_TITLE}</body></html>",
            encoding="utf-8",
        )

        with IsolatedVite(directory, explicit_config=False) as automatic:
            automatic.wait_ready(client)
            record_case(
                cases,
                "auto_discovered_config_initially_routes_get_and_post",
                probe_proxy(client, TEST_ORIGIN),
                healthy=True,
            )
            offset = automatic.log_offset()
            config.replace(saved_config)
            automatic.wait_log("server restarted.", offset)
            missing = probe_proxy(client, TEST_ORIGIN)
            record_case(
                cases,
                "missing_auto_config_is_detected_as_broken_proxy",
                missing,
                healthy=False,
            )
            require(
                missing.health_status == 200
                and missing.health_content_type == "text/html",
                "Expected Vite's misleading 200 HTML fallback",
            )
            require(
                missing.login_status == 404,
                "Expected the missing proxy to return POST login 404",
            )
            saved_config.replace(config)
            # Let the restored-file event run. Future Vite versions may fix automatic
            # rediscovery; record that improvement rather than require the bug forever.
            time.sleep(1)
            restored = probe_proxy(client, TEST_ORIGIN)
            gateway_check = check_gateway(TEST_PORT, timeout=3)
            require(
                gateway_check["healthy"] is restored.healthy,
                "Startup checker disagrees after automatic config restoration",
            )
            cases.append(
                {
                    "name": "automatic_config_restore_observation",
                    "passed": True,
                    "proxy_recovered_automatically": restored.healthy,
                    "probe": asdict(restored),
                    "startup_gateway_check": gateway_check,
                }
            )

        with IsolatedVite(directory, explicit_config=True) as explicit:
            explicit.wait_ready(client)
            record_case(
                cases,
                "explicit_config_restart_recovers_get_and_post",
                probe_proxy(client, TEST_ORIGIN),
                healthy=True,
            )
            offset = explicit.log_offset()
            config.replace(saved_config)
            explicit.wait_log("server restart failed", offset)
            record_case(
                cases,
                "missing_explicit_config_keeps_previous_valid_proxy",
                probe_proxy(client, TEST_ORIGIN),
                healthy=True,
            )
            offset = explicit.log_offset()
            saved_config.replace(config)
            explicit.wait_log("server restarted.", offset)
            record_case(
                cases,
                "restored_explicit_config_routes_get_and_post",
                probe_proxy(client, TEST_ORIGIN),
                healthy=True,
            )

    return {
        "result": "passed",
        "captured_at": datetime.now(UTC).isoformat(),
        "isolated_port": TEST_PORT,
        "backend": asdict(backend),
        "cases": cases,
        "production_processes_modified": False,
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.parse_args()
    try:
        with httpx.Client(timeout=3, trust_env=False, follow_redirects=False) as client:
            result = run_integration(client)
            code = 0
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return code
    except (AssertionError, RuntimeError, OSError, ValueError, httpx.HTTPError) as exc:
        print(
            json.dumps(
                {"result": "failed", "error": str(exc)}, ensure_ascii=False, indent=2
            )
        )
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
