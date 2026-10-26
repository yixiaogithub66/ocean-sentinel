"""Regression for a live-looking SPA whose browser-facing API proxy is absent."""
import importlib.util
from pathlib import Path

import httpx
import pytest

spec = importlib.util.spec_from_file_location("web_gateway_probe", Path(__file__).resolve().parents[2] / "scripts/check_web_gateway.py")
gateway = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gateway)


@pytest.mark.parametrize("scenario,expected", [
    ("spa_fallback", False),
    ("missing_login_route", False),
    ("different_service", False),
    ("working_proxy", True),
])
def test_gateway_requires_json_identity_and_auth_route(monkeypatch, scenario, expected):
    requested_paths = []

    def respond(request):
        requested_paths.append((request.method, request.url.path))
        if request.url.path == "/api/v1/health":
            if scenario == "spa_fallback":
                return httpx.Response(200, text="<!doctype html><title>海温智测</title>", headers={"content-type": "text/html"})
            return httpx.Response(200, json={"service": "other-service" if scenario == "different_service" else "ocean-sentinel", "database": "connected"})
        return httpx.Response(404 if scenario == "missing_login_route" else 401, json={"detail": "synthetic route probe"})

    original_client = httpx.Client
    monkeypatch.setattr(gateway.httpx, "Client", lambda **kwargs: original_client(transport=httpx.MockTransport(respond), **kwargs))
    assert gateway.check_gateway()["healthy"] is expected
    if expected:
        assert ("POST", "/api/v1/auth/login") in requested_paths
