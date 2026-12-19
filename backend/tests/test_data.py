from backend.data import DATA_PATH, analyze_records, load_usage


def base_row(**overrides):
    row = {
        "date": "2026-10-01",
        "service": "auth-api",
        "region": "ap-south-1",
        "requests": 100,
        "errors": 2,
        "p95_ms": 100,
        "cost_usd": 10.0,
    }
    row.update(overrides)
    return row


def test_supplied_dataset_keeps_and_flags_known_edge_cases():
    result = load_usage()
    records = result["records"]
    flags = [flag for record in records for flag in record["quality_flags"]]

    assert result["source_record_count"] == 241
    assert len(records) == 241
    assert len(result["services"]) == 8
    assert flags.count("duplicate_exact") == 1
    assert flags.count("duplicate_conflict") == 2
    assert flags.count("missing_p95") == 2
    assert flags.count("invalid_cost") == 1
    assert "unsorted_dates" in {warning["code"] for warning in result["warnings"]}
    missing_days = next(
        warning for warning in result["warnings"] if warning["code"] == "missing_service_days"
    )
    assert missing_days["count"] == 1
    assert [record["date"] for record in records] == sorted(
        record["date"] for record in records
    )

    conflicting_payments = [
        record
        for record in records
        if record["date"] == "2026-10-19" and record["service"] == "payments-api"
    ]
    assert len(conflicting_payments) == 2
    assert all("duplicate_conflict" in record["quality_flags"] for record in conflicting_payments)
    assert all(not record["included_in_rollups"] for record in conflicting_payments)

    exact_payments = [
        record
        for record in records
        if record["date"] == "2026-10-12" and record["service"] == "payments-api"
    ]
    assert len(exact_payments) == 2
    assert sum(record["included_in_rollups"] for record in exact_payments) == 1


def test_null_latency_and_negative_cost_do_not_pollute_averages():
    result = load_usage()
    records = result["records"]
    missing_latency = [record for record in records if record["p95_ms"] is None]
    invalid_cost = [record for record in records if "invalid_cost" in record["quality_flags"]]

    assert len(missing_latency) == 2
    assert all(record["included_in_rollups"] for record in missing_latency)
    assert len(invalid_cost) == 1
    assert invalid_cost[0]["service"] == "search"
    assert invalid_cost[0]["included_in_rollups"]
    assert result["summary"]["p95_record_count"] == result["rollup_record_count"] - 2
    assert result["summary"]["cost_record_count"] == result["rollup_record_count"] - 1


def test_service_names_are_normalized_for_grouping_and_filtering():
    result = analyze_records([
        base_row(service="Payments-API"),
        base_row(service=" payments-api "),
    ])

    assert len(result["services"]) == 1
    assert result["services"][0]["service"] == "payments-api"
    assert result["records"][0]["service_original"] == "Payments-API"


def test_exact_duplicate_is_flagged_and_only_counted_once():
    result = analyze_records([base_row(), base_row()])

    assert sum(record["included_in_rollups"] for record in result["records"]) == 1
    assert sum(record["quality_flags"].count("duplicate_exact") for record in result["records"]) == 1
    assert result["summary"]["requests"] == 100


def test_conflicting_duplicate_is_flagged_and_excluded():
    result = analyze_records([
        base_row(),
        base_row(requests=200, errors=20, p95_ms=200, cost_usd=20),
    ])

    assert sum(record["included_in_rollups"] for record in result["records"]) == 0
    assert all("duplicate_conflict" in record["quality_flags"] for record in result["records"])
    assert result["summary"]["requests"] == 0


def test_null_latency_is_preserved_but_excluded_from_p95_average():
    result = analyze_records([base_row(p95_ms=None), base_row(date="2026-10-02")])

    missing = [record for record in result["records"] if record["p95_ms"] is None]
    assert len(missing) == 1
    assert missing[0]["included_in_rollups"]
    assert missing[0]["quality_flags"].count("missing_p95") == 1
    assert result["summary"]["p95_record_count"] == 1


def test_negative_cost_is_preserved_but_excluded_from_cost_total():
    result = analyze_records([base_row(cost_usd=-10), base_row(date="2026-10-02")])

    invalid = [record for record in result["records"] if record["cost_usd"] == -10]
    assert len(invalid) == 1
    assert invalid[0]["included_in_rollups"]
    assert invalid[0]["quality_flags"].count("invalid_cost") == 1
    assert result["summary"]["cost_record_count"] == 1
    assert result["summary"]["cost_usd"] == 10.0


def test_unsorted_dates_and_missing_service_days_are_reported_not_synthesized():
    result = analyze_records([
        base_row(date="2026-10-02", service="auth-api"),
        base_row(date="2026-10-01", service="auth-api"),
        base_row(date="2026-10-01", service="ledger"),
    ])

    codes = {warning["code"] for warning in result["warnings"]}
    assert "unsorted_dates" in codes
    assert "missing_service_days" in codes
    assert [record["date"] for record in result["records"]] == [
        "2026-10-01",
        "2026-10-01",
        "2026-10-02",
    ]


def test_supplied_dataset_metric_counts_match_rollup_rules():
    result = load_usage()

    assert result["summary"]["record_count"] == 238
    assert result["summary"]["p95_record_count"] == 236
    assert result["summary"]["cost_record_count"] == 237


def test_data_path_points_to_original_supplied_file():
    assert DATA_PATH.name == "service-usage.json"
    assert DATA_PATH.is_file()


def test_search_is_flagged_only_when_both_recent_signals_worsen():
    result = load_usage()
    flagged = [service for service in result["services"] if service["trend"]["worsening"]]

    assert [service["service"] for service in flagged] == ["search"]
    search_trend = flagged[0]["trend"]
    assert search_trend["comparison_available"]
    assert search_trend["recent_p95_ms"] >= search_trend["baseline_p95_ms"] * 1.5
    assert search_trend["recent_error_rate"] >= search_trend["baseline_error_rate"] * 1.5