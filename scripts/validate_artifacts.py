#!/usr/bin/env python3
"""Validate repository JSON, CSV, and Python artifacts offline."""
from __future__ import annotations

import ast
import csv
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CSV_HEADERS = {
    "results_edge.csv": ["case", "expected", "http", "observed_body", "ms"],
    "results_labeled.csv": ["test_id", "expected", "observed", "match", "http", "ms", "duplicate", "lead_id"],
    "results_manchester.csv": ["case", "http", "category", "reply", "ms"],
}
VALID_CATEGORIES = {"HOT", "WARM", "COLD"}


def validate_labeled_json(parsed: object, label: str) -> list[str]:
    errors: list[str] = []
    if not isinstance(parsed, dict) or not isinstance(parsed.get("leads"), list) or not parsed["leads"]:
        return [f"{label}: expected a non-empty leads array"]
    seen: set[str] = set()
    for index, lead in enumerate(parsed["leads"], 1):
        prefix = f"{label}: lead row {index}"
        if not isinstance(lead, dict):
            errors.append(f"{prefix} must be an object")
            continue
        test_id = lead.get("test_id")
        if not isinstance(test_id, str) or not test_id.strip() or test_id in seen:
            errors.append(f"{prefix} requires a unique non-empty test_id")
        else:
            seen.add(test_id)
        category = lead.get("expected_category")
        if not isinstance(category, str) or category not in VALID_CATEGORIES:
            errors.append(f"{prefix} has invalid expected_category")
        if not isinstance(lead.get("why"), str) or not lead["why"].strip():
            errors.append(f"{prefix} requires a non-empty why field")
        payload = lead.get("payload")
        if not isinstance(payload, dict):
            errors.append(f"{prefix} payload must be an object")
            continue
        for field in ("name", "message"):
            if not isinstance(payload.get(field), str) or not payload[field].strip():
                errors.append(f"{prefix} payload requires non-empty {field}")
        if not any(isinstance(payload.get(field), str) and payload[field].strip() for field in ("email", "phone")):
            errors.append(f"{prefix} payload requires email or phone")
    return errors


def validate_csv_rows(name: str, rows: list[list[str]], label: str) -> list[str]:
    errors: list[str] = []
    schema_name = name
    if schema_name not in CSV_HEADERS:
        for historical_name in CSV_HEADERS:
            stem = historical_name.removesuffix(".csv")
            if name.startswith(stem + "_") and name.endswith(".csv"):
                schema_name = historical_name
                break
    expected = CSV_HEADERS.get(schema_name)
    if not rows:
        return [f"{label}: empty CSV"]
    if expected is None:
        return errors
    if rows[0] != expected:
        return [f"{label}: unexpected header"]
    if len(rows) < 2:
        return [f"{label}: expected at least one data row"]
    for row_no, row in enumerate(rows[1:], 2):
        prefix = f"{label}:{row_no}"
        if len(row) != len(expected):
            errors.append(f"{prefix}: inconsistent column count")
            continue
        if schema_name == "results_labeled.csv":
            if not row[0].strip() or row[1] not in VALID_CATEGORIES or row[2] not in VALID_CATEGORIES | {"-"}:
                errors.append(f"{prefix}: invalid labeled result identifiers or categories")
            expected_match = row[1] == row[2]
            if row[3] not in {"YES", "NO"} or (row[3] == "YES") != expected_match or not _valid_http_status(row[4]) or not _integer_in_range(row[5], 0):
                errors.append(f"{prefix}: invalid match, HTTP status, or duration")
            if row[6] not in {"True", "False", ""}:
                errors.append(f"{prefix}: invalid duplicate flag")
        elif schema_name == "results_edge.csv":
            if not row[0].strip() or not row[1].strip() or not _valid_http_status(row[2]) or not row[3].strip() or not _integer_in_range(row[4], 0):
                errors.append(f"{prefix}: invalid edge result fields")
        elif schema_name == "results_manchester.csv":
            if not row[0].strip() or not _valid_http_status(row[1]) or row[2] not in VALID_CATEGORIES | {""} or not _integer_in_range(row[4], 0):
                errors.append(f"{prefix}: invalid Manchester result fields")
    return errors


def _integer_in_range(value: str, minimum: int, maximum: int | None = None) -> bool:
    try:
        parsed = int(value)
    except (TypeError, ValueError):
        return False
    return parsed >= minimum and (maximum is None or parsed <= maximum)


def _valid_http_status(value: str) -> bool:
    return value == "0" or _integer_in_range(value, 100, 599)


def validate() -> list[str]:
    errors: list[str] = []
    for path in sorted(ROOT.rglob("*.json")):
        if ".git" in path.parts or "__pycache__" in path.parts:
            continue
        try:
            parsed = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, UnicodeError, json.JSONDecodeError) as exc:
            errors.append(f"{path.relative_to(ROOT)}: invalid JSON ({type(exc).__name__})")
            continue
        if path.name == "labeled_leads_london.json":
            errors.extend(validate_labeled_json(parsed, str(path.relative_to(ROOT))))

    for path in sorted(ROOT.rglob("*.csv")):
        if ".git" in path.parts or "__pycache__" in path.parts:
            continue
        try:
            with path.open(newline="", encoding="utf-8") as stream:
                rows = list(csv.reader(stream, strict=True))
        except (OSError, UnicodeError, csv.Error) as exc:
            errors.append(f"{path.relative_to(ROOT)}: unreadable CSV ({type(exc).__name__})")
            continue
        errors.extend(validate_csv_rows(path.name, rows, str(path.relative_to(ROOT))))

    for path in sorted(ROOT.rglob("*.py")):
        if ".git" in path.parts or "__pycache__" in path.parts:
            continue
        try:
            ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        except (OSError, UnicodeError, SyntaxError) as exc:
            errors.append(f"{path.relative_to(ROOT)}: invalid Python syntax ({type(exc).__name__})")
    return errors


def main() -> int:
    errors = validate()
    if errors:
        print("Artifact validation failed:")
        print("\n".join(errors))
        return 1
    counts = {suffix: sum(1 for p in ROOT.rglob(f"*{suffix}") if ".git" not in p.parts and "__pycache__" not in p.parts) for suffix in (".json", ".csv", ".py")}
    print(f"Artifacts OK (JSON: {counts['.json']}, CSV: {counts['.csv']}, Python syntax: {counts['.py']}; contents not printed).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
