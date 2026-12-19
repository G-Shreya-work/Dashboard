from __future__ import annotations

import json
import math
from collections import defaultdict
from datetime import date
from pathlib import Path
from typing import Any


DATA_PATH = Path(__file__).resolve().parents[1] / "data" / "service-usage.json"
METRIC_FIELDS = ("requests", "errors", "p95_ms", "cost_usd")


def _is_number(value: Any) -> bool:
    return (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and math.isfinite(float(value))
    )


def _valid_count(value: Any) -> bool:
    return _is_number(value) and value >= 0 and int(value) == value


def _valid_measurement(value: Any) -> bool:
    return _is_number(value) and value >= 0


def _warning(code: str, count: int, message: str) -> dict[str, Any]:
    return {"code": code, "count": count, "message": message}


def _aggregate(records: list[dict[str, Any]]) -> dict[str, Any]:
    requests = sum(record["requests"] for record in records)
    errors = sum(record["errors"] for record in records)
    p95_values = [
        record["p95_ms"]
        for record in records
        if _valid_measurement(record["p95_ms"])
    ]
    costs = [
        record["cost_usd"]
        for record in records
        if _valid_measurement(record["cost_usd"])
    ]

    return {
        "requests": requests,
        "errors": errors,
        "error_rate": errors / requests if requests else None,
        "avg_p95_ms": sum(p95_values) / len(p95_values) if p95_values else None,
        "cost_usd": round(sum(costs), 2),
        "record_count": len(records),
        "p95_record_count": len(p95_values),
        "cost_record_count": len(costs),
    }


def _trend(records: list[dict[str, Any]]) -> dict[str, Any]:
    ordered = sorted(records, key=lambda record: record["date"])
    if len(ordered) < 6:
        return {"worsening": False, "comparison_available": False}

    baseline = ordered[:3]
    recent = ordered[-3:]
    baseline_p95 = [record["p95_ms"] for record in baseline if _valid_measurement(record["p95_ms"])]
    recent_p95 = [record["p95_ms"] for record in recent if _valid_measurement(record["p95_ms"])]
    if len(baseline_p95) < 2 or len(recent_p95) < 2:
        return {"worsening": False, "comparison_available": False}

    baseline_mean = sum(baseline_p95) / len(baseline_p95)
    recent_mean = sum(recent_p95) / len(recent_p95)
    baseline_requests = sum(record["requests"] for record in baseline)
    recent_requests = sum(record["requests"] for record in recent)
    baseline_error_rate = sum(record["errors"] for record in baseline) / baseline_requests
    recent_error_rate = sum(record["errors"] for record in recent) / recent_requests

    return {
        "worsening": (
            baseline_mean > 0
            and baseline_error_rate > 0
            and recent_mean >= baseline_mean * 1.5
            and recent_error_rate >= baseline_error_rate * 1.5
        ),
        "comparison_available": True,
        "baseline_p95_ms": baseline_mean,
        "recent_p95_ms": recent_mean,
        "baseline_error_rate": baseline_error_rate,
        "recent_error_rate": recent_error_rate,
    }


def analyze_records(source_rows: list[Any]) -> dict[str, Any]:
    """Normalize source rows, annotate suspicious data, and compute safe rollups."""
    records: list[dict[str, Any]] = []
    original_dates: list[str] = []

    for source_index, source in enumerate(source_rows):
        if not isinstance(source, dict):
            records.append({
                "source_index": source_index,
                "service": None,
                "service_original": None,
                "date": None,
                "region": None,
                "requests": None,
                "errors": None,
                "p95_ms": None,
                "cost_usd": None,
                "quality_flags": ["invalid_record"],
                "included_in_rollups": False,
            })
            continue

        original_service = source.get("service")
        service = original_service.strip().lower() if isinstance(original_service, str) else None
        record = {
            "source_index": source_index,
            "date": source.get("date"),
            "service": service or None,
            "service_original": original_service,
            "region": source.get("region"),
            "requests": source.get("requests"),
            "errors": source.get("errors"),
            "p95_ms": source.get("p95_ms"),
            "cost_usd": source.get("cost_usd"),
            "quality_flags": [],
            "included_in_rollups": True,
        }

        try:
            date.fromisoformat(record["date"])
            if not isinstance(record["date"], str):
                raise ValueError
            original_dates.append(record["date"])
        except (TypeError, ValueError):
            record["quality_flags"].append("invalid_date")
            record["included_in_rollups"] = False

        if not service:
            record["quality_flags"].append("invalid_service")
            record["included_in_rollups"] = False

        if not _valid_count(record["requests"]):
            record["quality_flags"].append("invalid_requests")
            record["included_in_rollups"] = False

        if not _valid_count(record["errors"]):
            record["quality_flags"].append("invalid_errors")
            record["included_in_rollups"] = False

        if (
            _valid_count(record["requests"])
            and _valid_count(record["errors"])
            and record["errors"] > record["requests"]
        ):
            record["quality_flags"].append("errors_exceed_requests")
            record["included_in_rollups"] = False

        if record["p95_ms"] is None:
            record["quality_flags"].append("missing_p95")
        elif not _valid_measurement(record["p95_ms"]):
            record["quality_flags"].append("invalid_p95")

        if not _valid_measurement(record["cost_usd"]):
            record["quality_flags"].append(
                "missing_cost" if record["cost_usd"] is None else "invalid_cost"
            )

        records.append(record)

    groups: dict[tuple[Any, Any, Any], list[dict[str, Any]]] = defaultdict(list)
    for record in records:
        if (
            isinstance(record["date"], str)
            and "invalid_date" not in record["quality_flags"]
            and record["service"]
            and isinstance(record["region"], str)
            and record["region"]
        ):
            groups[(record["date"], record["service"], record["region"])].append(record)

    for group in groups.values():
        if len(group) < 2:
            continue

        first_signature = tuple(group[0][field] for field in METRIC_FIELDS)
        if all(
            tuple(record[field] for field in METRIC_FIELDS) == first_signature
            for record in group[1:]
        ):
            for duplicate in group[1:]:
                duplicate["quality_flags"].append("duplicate_exact")
                duplicate["included_in_rollups"] = False
        else:
            for conflict in group:
                conflict["quality_flags"].append("duplicate_conflict")
                conflict["included_in_rollups"] = False

    records.sort(key=lambda record: (
        record["date"] if isinstance(record["date"], str) else "",
        record["source_index"],
    ))
    included = [record for record in records if record["included_in_rollups"]]
    services = sorted({record["service"] for record in included})
    service_rollups = []
    for service in services:
        service_records = [record for record in included if record["service"] == service]
        service_rollups.append({
            "service": service,
            **_aggregate(service_records),
            "trend": _trend(service_records),
        })

    flags = [flag for record in records for flag in record["quality_flags"]]
    warnings = []
    warning_specs = (
        ("duplicate_exact", "exact duplicate row(s) are retained but counted once in rollups"),
        ("duplicate_conflict", "conflicting same-day rows are retained but excluded from rollups"),
        ("missing_p95", "row(s) have no p95 latency; they are omitted from the average"),
        ("invalid_p95", "row(s) have invalid p95 latency; they are omitted from the average"),
        ("invalid_cost", "row(s) have invalid or negative cost; they are omitted from cost totals"),
        ("missing_cost", "row(s) have no cost; they are omitted from cost totals"),
        ("invalid_record", "non-object record(s) are retained and excluded from rollups"),
        ("invalid_date", "row(s) have invalid dates and are excluded from rollups"),
        ("invalid_service", "row(s) have missing service names and are excluded from rollups"),
        ("invalid_requests", "row(s) have invalid request counts and are excluded from rollups"),
        ("invalid_errors", "row(s) have invalid error counts and are excluded from rollups"),
        ("errors_exceed_requests", "row(s) report more errors than requests and are excluded from rollups"),
    )
    for code, message in warning_specs:
        count = flags.count(code)
        if count:
            warnings.append(_warning(code, count, message))

    out_of_order = sum(
        current < previous
        for previous, current in zip(original_dates, original_dates[1:])
    )
    if out_of_order:
        warnings.append(_warning(
            "unsorted_dates",
            out_of_order,
            "source date sequence(s) were out of order; records are shown chronologically",
        ))

    expected_dates = sorted(set(original_dates))
    observed_service_days = {
        (record["service"], record["date"])
        for record in records
        if record["service"] and "invalid_date" not in record["quality_flags"]
    }
    missing_service_days = sum(
        (service, day) not in observed_service_days
        for service in services
        for day in expected_dates
    )
    if missing_service_days:
        warnings.append(_warning(
            "missing_service_days",
            missing_service_days,
            "service-day(s) have no source record; missing data is not synthesized",
        ))

    return {
        "summary": _aggregate(included),
        "services": service_rollups,
        "records": records,
        "warnings": warnings,
        "source_record_count": len(source_rows),
        "rollup_record_count": len(included),
    }


def load_usage(path: Path = DATA_PATH) -> dict[str, Any]:
    with path.open(encoding="utf-8") as source_file:
        source_rows = json.load(source_file)
    if not isinstance(source_rows, list):
        raise ValueError("service-usage.json must contain a JSON array")
    return analyze_records(source_rows)