def test_health_returns_status(client):
    response = client.get("/api/health")
    assert response.status_code == 200
    body = response.json()
    assert body["app"] == "FootPerf AI"
    assert body["status"] in {"ok", "degraded"}
    assert body["database"] in {"up", "down"}


def test_unknown_route_uses_uniform_error_format(client):
    response = client.get("/api/route-inexistante")
    assert response.status_code == 404
    error = response.json()["error"]
    assert error["code"] == "not_found"


def test_cors_allows_frontend_origin(client):
    response = client.options(
        "/api/health",
        headers={"Origin": "http://localhost:5173", "Access-Control-Request-Method": "GET"},
    )
    assert response.headers.get("access-control-allow-origin") == "http://localhost:5173"


def test_cors_rejects_unknown_origin(client):
    response = client.options(
        "/api/health",
        headers={"Origin": "http://malveillant.example", "Access-Control-Request-Method": "GET"},
    )
    assert "access-control-allow-origin" not in response.headers


def test_swagger_available_outside_production(client):
    assert client.get("/docs").status_code == 200
    assert client.get("/openapi.json").status_code == 200
