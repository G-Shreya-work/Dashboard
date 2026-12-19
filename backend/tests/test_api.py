from backend.app import app


def test_usage_endpoint_serves_rollups_and_quality_warnings():
    client = app.test_client()
    response = client.get("/api/usage")

    assert response.status_code == 200
    payload = response.get_json()
    assert payload["source_record_count"] == 241
    assert len(payload["services"]) == 8
    assert payload["summary"]["requests"] > 0
    assert any(warning["code"] == "missing_service_days" for warning in payload["warnings"])