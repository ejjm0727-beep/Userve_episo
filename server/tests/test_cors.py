"""앱을 웹으로 띄웠을 때 서버를 부를 수 있는 주소 (CORS). 휴대폰 앱은 상관없다."""

from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.main import create_app
from app.mock.store import MockStore


def preflight(c, origin):
    return c.options("/v1/me", headers={"Origin": origin, "Access-Control-Request-Method": "GET",
                                        "Access-Control-Request-Headers": "authorization"})


def make(monkeypatch, env, origins=""):
    monkeypatch.setenv("APP_ENV", env)
    monkeypatch.setenv("CORS_ORIGINS", origins)
    monkeypatch.setenv("SECRET_KEY", "x" * 40)
    monkeypatch.setenv("PURGE_INTERVAL_SEC", "0")
    get_settings.cache_clear()
    try:
        return TestClient(create_app(MockStore()))
    finally:
        get_settings.cache_clear()


def test_dev_allows_localhost_and_tunnel(monkeypatch):
    c = make(monkeypatch, "local")
    for origin in ("http://localhost:5173", "http://127.0.0.1:8080", "https://vampire-weblogs-operation.trycloudflare.com"):
        assert preflight(c, origin).headers.get("access-control-allow-origin") == origin
    for origin in ("https://evil.example.com", "http://abc.trycloudflare.com", "https://x.trycloudflare.com.evil.io"):
        assert "access-control-allow-origin" not in preflight(c, origin).headers


def test_prod_only_listed_origins(monkeypatch):
    c = make(monkeypatch, "production", "https://app.episo.net, https://admin.episo.net/")
    assert preflight(c, "https://app.episo.net").headers.get("access-control-allow-origin") == "https://app.episo.net"
    assert preflight(c, "https://admin.episo.net").headers.get("access-control-allow-origin")
    assert "access-control-allow-origin" not in preflight(c, "http://localhost:5173").headers
    assert "access-control-allow-origin" not in preflight(c, "https://abc.trycloudflare.com").headers


def test_prod_without_origins_has_no_cors(monkeypatch):
    c = make(monkeypatch, "production")
    assert "access-control-allow-origin" not in preflight(c, "http://localhost:5173").headers
