#!/usr/bin/env python3
"""Run an end-to-end CRUD smoke test against a deployed HTTP API."""

import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request
import uuid
from typing import Any


def request(base_url: str, method: str, path: str, body: dict[str, Any] | None = None) -> tuple[int, Any]:
    data = None if body is None else json.dumps(body).encode("utf-8")
    http_request = urllib.request.Request(
        f"{base_url.rstrip('/')}{path}",
        data=data,
        method=method,
        headers={"Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(http_request, timeout=15) as result:
            response_body = result.read()
            return result.status, json.loads(response_body) if response_body else None
    except urllib.error.HTTPError as error:
        response_body = error.read()
        try:
            parsed_body = json.loads(response_body) if response_body else None
        except (json.JSONDecodeError, UnicodeDecodeError):
            parsed_body = None
        return error.code, parsed_body


def check(label: str, passed: bool, detail: str = "") -> bool:
    print(f"{'PASS' if passed else 'FAIL'} {label}{f': {detail}' if detail else ''}")
    return passed


def main() -> int:
    base_url = os.environ.get("API_BASE_URL", "").strip()
    if not base_url.startswith(("https://", "http://")):
        print("FAIL Set API_BASE_URL to the deployed HTTP API base URL (https://...).")
        return 2

    failures = 0
    try:
        status, _ = request(base_url, "GET", "/items")
        failures += not check("API is reachable (GET /items)", status == 200, f"HTTP {status}")

        item_id = f"verify-{uuid.uuid4().hex}"
        item = {"id": item_id, "name": "Verification Widget", "price": 12.5}
        status, _ = request(base_url, "PUT", "/items", item)
        failures += not check("Create item", status == 201, f"HTTP {status}")

        status, body = request(base_url, "GET", "/items")
        list_contains_item = (
            status == 200
            and isinstance(body, dict)
            and isinstance(body.get("items"), list)
            and any(
                isinstance(candidate, dict) and candidate.get("id") == item_id
                for candidate in body["items"]
            )
        )
        failures += not check("Retrieve all items", list_contains_item, f"HTTP {status}")

        encoded_id = urllib.parse.quote(item_id, safe="")
        status, body = request(base_url, "GET", f"/items/{encoded_id}")
        one_item_matches = (
            status == 200
            and isinstance(body, dict)
            and isinstance(body.get("item"), dict)
            and body["item"].get("id") == item_id
        )
        failures += not check("Retrieve one item", one_item_matches, f"HTTP {status}")

        status, _ = request(base_url, "DELETE", f"/items/{encoded_id}")
        failures += not check("Delete item", status == 200, f"HTTP {status}")

        status, _ = request(base_url, "GET", f"/items/{encoded_id}")
        failures += not check("Deleted item returns 404", status == 404, f"HTTP {status}")

        status, _ = request(base_url, "PUT", "/items", {"id": "invalid-test"})
        failures += not check("Invalid input returns 400", status == 400, f"HTTP {status}")
    except (OSError, ValueError) as error:
        print(f"FAIL API request failed: {error}")
        return 1

    if failures:
        print(f"{failures} verification check(s) failed.")
        return 1
    print("All verification checks passed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
