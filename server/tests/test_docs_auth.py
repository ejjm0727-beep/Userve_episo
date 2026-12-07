"""/docs 의 Authorize 버튼 (Bearer 보안 스킴)과 로그인 헤더 처리."""

from fastapi.testclient import TestClient

from app.main import create_app
from app.mock.store import MockStore


def client():
    return TestClient(create_app(MockStore()))


def login(c):
    return c.post("/v1/auth/device", json={"device_id": "docs-auth-test-0001"}).json()["access_token"]


def test_openapi_has_bearer_scheme_on_protected_routes():
    spec = client().get("/openapi.json").json()
    schemes = spec["components"]["securitySchemes"]
    assert any(s["type"] == "http" and s["scheme"] == "bearer" for s in schemes.values())
    me = spec["paths"]["/v1/me"]["get"]
    assert me.get("security"), "로그인이 필요한 API에 자물쇠가 붙어야 Authorize 값이 전달된다"
    # 예전처럼 authorization 을 일반 헤더 칸으로 띄우지 않는다 (Swagger 가 그 값을 보내지 않음)
    assert not any(p["name"].lower() == "authorization" for p in me.get("parameters", []))
    assert not spec["paths"]["/v1/auth/device"]["post"].get("security")


def test_bearer_header_works_case_insensitive():
    c = client()
    token = login(c)
    for scheme in ("Bearer", "bearer"):
        assert c.get("/v1/me", headers={"Authorization": f"{scheme} {token}"}).status_code == 200


def test_missing_or_wrong_scheme_is_our_401():
    c = client()
    token = login(c)
    for headers in ({}, {"Authorization": f"Basic {token}"}, {"Authorization": token}, {"Authorization": "Bearer "}):
        r = c.get("/v1/me", headers=headers)
        assert r.status_code == 401, headers
        assert r.json()["error"]["code"] == "UNAUTHORIZED"
