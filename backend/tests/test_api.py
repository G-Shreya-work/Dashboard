from backend.app import app


def test_health_endpoint():
    response = app.test_client().get("/api/health")

    assert response.status_code == 200
    assert response.get_json() == {"status": "ok"}


def test_usage_endpoint_serves_rollups_records_and_quality_warnings():
    client = app.test_client()
    response = client.get("/api/usage")

    assert response.status_code == 200
    payload = response.get_json()
    assert payload["source_record_count"] == 241
    assert payload["rollup_record_count"] == 238
    assert len(payload["records"]) == 241
    assert len(payload["services"]) == 8
    assert payload["summary"]["p95_record_count"] == 236
    assert payload["summary"]["cost_record_count"] == 237

    warning_codes = {warning["code"] for warning in payload["warnings"]}
    assert warning_codes >= {
        "duplicate_exact",
        "duplicate_conflict",
        "missing_p95",
        "invalid_cost",
        "unsorted_dates",
        "missing_service_days",
    }


def test_usage_endpoint_returns_service_trend_evidence():
    payload = app.test_client().get("/api/usage").get_json()
    search = next(service for service in payload["services"] if service["service"] == "search")

    assert search["trend"]["worsening"] is True
    assert search["trend"]["baseline_p95_ms"] == 245.0
    assert round(search["trend"]["recent_p95_ms"], 1) == 1270.7