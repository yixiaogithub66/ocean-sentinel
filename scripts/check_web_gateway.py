"""Check the browser's API path, including SPA-fallback and login-route failures."""
from __future__ import annotations

import argparse
import json

import httpx


def check_gateway(port: int = 5173, timeout: float = 2) -> dict:
    result = {"healthy": False, "port": port}
    try:
        with httpx.Client(base_url=f"http://127.0.0.1:{port}", timeout=timeout, trust_env=False) as client:
            health = client.get("/api/v1/health")
            result.update(health_status=health.status_code, health_content_type=health.headers.get("content-type", ""))
            if health.status_code != 200 or "application/json" not in result["health_content_type"]:
                result["error"] = "Web gateway is not forwarding API requests to the backend"
                return result
            body = health.json()
            if not isinstance(body, dict) or body.get("service") != "ocean-sentinel" or body.get("database") != "connected":
                result["error"] = "Web gateway returned a different or unavailable service"
                return result
            # A deliberately nonexistent login checks route presence without reading
            # an administrator password or storing an authentication token.
            login = client.post("/api/v1/auth/login", json={"username": "__ocean_route_probe__", "password": "route-probe-not-a-password"})
            result["login_status"] = login.status_code
            if login.status_code != 401 or "application/json" not in login.headers.get("content-type", ""):
                result["error"] = "Web gateway login route is unavailable"
                return result
        result["healthy"] = True
    except (httpx.HTTPError, ValueError):
        result["error"] = "Web gateway did not return a valid API response"
    return result


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=5173)
    parser.add_argument("--timeout", type=float, default=2)
    args = parser.parse_args()
    result = check_gateway(args.port, args.timeout)
    print(json.dumps(result))
    raise SystemExit(0 if result["healthy"] else 1)


if __name__ == "__main__":
    main()
