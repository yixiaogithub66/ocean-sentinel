import json
from types import SimpleNamespace

import httpx
import pytest

from app.services import ai_query
from app.services.ai_query import ProviderUnavailable, plan_query


@pytest.mark.parametrize("base_url,expected_trust_env", [
    ("https://agi.tongji.edu.cn/v1", False),
    ("https://AGI.TONGJI.EDU.CN/v1/", False),
    ("https://agi.tongji.edu.cn./v1", True),
    ("https://api.deepseek.com", True),
    ("https://agi.tongji.edu.cn.example.com/v1", True),
    ("https://agi.tongji.edu.cn@other.example/v1", True),
])
def test_only_campus_api_bypasses_system_proxy(monkeypatch, base_url, expected_trust_env):
    settings = SimpleNamespace(deepseek_base_url=base_url, deepseek_api_key="synthetic-test-key", deepseek_model="test-model")
    monkeypatch.setattr(ai_query, "get_settings", lambda: settings)
    client_options = []
    original_client = httpx.Client

    def response(request):
        assert request.url.path.rstrip("/").endswith("/chat/completions")
        return httpx.Response(200, json={"choices": [{"finish_reason": "stop", "message": {"content": '{"ok":true}'}}]})

    def client(**kwargs):
        client_options.append(kwargs.copy())
        return original_client(transport=httpx.MockTransport(response), **kwargs)

    monkeypatch.setattr(ai_query.httpx, "Client", client)
    assert ai_query._deepseek_json([{"role": "user", "content": "Return JSON"}]) == {"ok": True}
    assert client_options[0]["trust_env"] is expected_trust_env
    assert client_options[0]["follow_redirects"] is False


def test_model_planner_repairs_unsafe_candidate(monkeypatch):
    responses = iter([{"sql": "SELECT * FROM users"}, {"sql": "SELECT COUNT(*) FROM v_observations"}])
    monkeypatch.setattr(ai_query, "_deepseek_json", lambda *args, **kwargs: next(responses))
    assert plan_query("观测有多少条", [], "2025-12-31") == "SELECT COUNT(*) FROM v_observations"


def test_model_refusal_is_not_executed(monkeypatch):
    monkeypatch.setattr(ai_query, "_deepseek_json", lambda *args, **kwargs: {"sql": "", "refusal": "无法查询用户密码"})
    with pytest.raises(ValueError, match="无法查询"):
        plan_query("查密码", [], None)


def test_explanation_empty_result_never_calls_model(monkeypatch):
    monkeypatch.setattr(ai_query, "_deepseek_json", lambda *args, **kwargs: pytest.fail("No model call needed"))
    assert "没有满足条件" in ai_query.explain_result("不存在的日期", {"rows": []})


def test_explanation_unavailable_is_explicit(monkeypatch):
    def fail(*args, **kwargs):
        raise ProviderUnavailable("timeout")
    monkeypatch.setattr(ai_query, "_deepseek_json", fail)
    result = {"rows": [[21.2]], "columns": ["sst"], "sql": "SELECT sst FROM v_observations", "row_count": 1, "truncated": False}
    assert "暂不可用" in ai_query.explain_result("海温", result)


@pytest.mark.integration
def test_ai_requires_analyst(client, auth_headers):
    response = client.post("/api/v1/ai/query", json={"sql": "SELECT * FROM v_observations"}, headers=auth_headers["viewer"])
    assert response.status_code == 403


@pytest.mark.integration
def test_manual_sql_block_is_audited(client, auth_headers):
    response = client.post("/api/v1/ai/query", json={"sql": "DELETE FROM users"}, headers=auth_headers["analyst"])
    assert response.status_code == 400
    history = client.get("/api/v1/ai/history", headers=auth_headers["analyst"]).json()
    assert history["items"][0]["status"] == "blocked"


@pytest.mark.integration
def test_failed_provider_is_audited_without_secrets(client, auth_headers, monkeypatch):
    import app.api.ai as route
    monkeypatch.setattr(route, "safe_schema", lambda: [])
    def unavailable(*args, **kwargs):
        raise ProviderUnavailable("接口暂时不可用")
    monkeypatch.setattr(route, "plan_query", unavailable)
    response = client.post("/api/v1/ai/query", json={"question": "最新海温"}, headers=auth_headers["analyst"])
    assert response.status_code == 503
    history = client.get("/api/v1/ai/history", headers=auth_headers["analyst"]).json()
    assert history["items"][0]["status"] == "error"
    assert "password" not in json.dumps(history)


@pytest.mark.integration
def test_query_history_is_private_by_user(client, auth_headers, monkeypatch):
    import app.api.ai as route
    monkeypatch.setattr(route, "execute_readonly", lambda sql: {"sql": sql, "rows": [[1]], "columns": ["count"], "row_count": 1, "elapsed_ms": 1.0, "truncated": False})
    response = client.post("/api/v1/ai/query", json={"sql": "SELECT COUNT(*) FROM v_observations"}, headers=auth_headers["analyst"])
    assert response.status_code == 200
    own = client.get("/api/v1/ai/history", headers=auth_headers["analyst"]).json()
    other = client.get("/api/v1/ai/history", headers=auth_headers["viewer"]).json()
    assert own["total"] == 1
    assert other["total"] == 0
