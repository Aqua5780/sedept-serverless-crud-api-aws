"""HTTP API Lambda handler for a DynamoDB-backed CRUD API."""

import base64
import json
import logging
import math
import os
from decimal import Decimal
from typing import Any

import boto3
from boto3.resources.base import ServiceResource

logger = logging.getLogger()
logger.setLevel(logging.INFO)

TABLE_NAME = os.environ.get("DYNAMODB_TABLE", "http-crud-tutorial-items")
dynamodb: ServiceResource = boto3.resource(
    "dynamodb",
    region_name=(
        os.environ.get("AWS_REGION")
        or os.environ.get("AWS_DEFAULT_REGION")
        or "ap-northeast-1"
    ),
)
table = dynamodb.Table(TABLE_NAME)

CORS_HEADERS = {
    "Access-Control-Allow-Origin": "*",
    "Access-Control-Allow-Methods": "GET, PUT, DELETE, OPTIONS",
    "Access-Control-Allow-Headers": "Content-Type, Authorization",
    "Content-Type": "application/json",
}


class InvalidRequest(ValueError):
    """Raised when an API Gateway request cannot be safely processed."""


def _reject_json_constant(value: str) -> None:
    raise ValueError(f"Invalid JSON constant: {value}")


def _json_value(value: Any) -> Any:
    """Convert DynamoDB Decimal values to JSON-compatible numbers."""
    if isinstance(value, Decimal):
        if value == value.to_integral_value():
            return int(value)
        return float(value)
    if isinstance(value, dict):
        return {key: _json_value(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_json_value(item) for item in value]
    return value


def response(status_code: int, body: Any = None) -> dict[str, Any]:
    """Build an API Gateway response with consistent CORS headers."""
    return {
        "statusCode": status_code,
        "headers": CORS_HEADERS,
        "body": "" if body is None else json.dumps(_json_value(body), allow_nan=False),
    }


def _request_method_and_path(event: dict[str, Any]) -> tuple[str, str]:
    request_context = event.get("requestContext") or {}
    if not isinstance(request_context, dict):
        raise InvalidRequest("Request context must be an object")
    http_context = request_context.get("http") or {}
    if not isinstance(http_context, dict):
        raise InvalidRequest("HTTP request context must be an object")
    method = http_context.get("method") or event.get("httpMethod")
    path = event.get("rawPath") or event.get("path")
    if not isinstance(method, str) or not isinstance(path, str):
        raise InvalidRequest("Request method and path are required")
    return method.upper(), path


def _item_id(event: dict[str, Any], path: str) -> str:
    path_parameters = event.get("pathParameters") or {}
    if not isinstance(path_parameters, dict):
        raise InvalidRequest("Path parameters must be an object")
    item_id = path_parameters.get("id")
    if item_id is None:
        item_id = path.removeprefix("/items/")
    if not isinstance(item_id, str) or not item_id or "/" in item_id:
        raise InvalidRequest("Item id is required")
    return item_id


def _parse_item(body: Any, is_base64_encoded: bool) -> dict[str, Any]:
    if not isinstance(body, str):
        raise InvalidRequest("A JSON request body is required")
    try:
        raw_body = base64.b64decode(body, validate=True) if is_base64_encoded else body.encode()
        item = json.loads(raw_body, parse_constant=_reject_json_constant)
    except (ValueError, UnicodeError):
        raise InvalidRequest("Request body must contain valid JSON") from None

    if not isinstance(item, dict):
        raise InvalidRequest("Request body must be a JSON object")
    for field in ("id", "name", "price"):
        if field not in item:
            raise InvalidRequest(f"Missing required field: {field}")
    if not isinstance(item["id"], str) or not item["id"].strip():
        raise InvalidRequest("id must be a non-empty string")
    if not isinstance(item["name"], str) or not item["name"].strip():
        raise InvalidRequest("name must be a non-empty string")
    price = item["price"]
    if isinstance(price, bool) or not isinstance(price, (int, float)):
        raise InvalidRequest("price must be a number")
    if isinstance(price, float) and not math.isfinite(price):
        raise InvalidRequest("price must be a finite number")

    item["id"] = item["id"].strip()
    item["name"] = item["name"].strip()
    if isinstance(price, float):
        item["price"] = Decimal(str(price))
    return item


def _get_all_items() -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    scan_args: dict[str, Any] = {}
    while True:
        page = table.scan(**scan_args)
        items.extend(page.get("Items", []))
        last_key = page.get("LastEvaluatedKey")
        if not last_key:
            return items
        scan_args["ExclusiveStartKey"] = last_key


def lambda_handler(event: dict[str, Any], context: Any) -> dict[str, Any]:
    """Handle HTTP API v2 requests for the four CRUD routes."""
    del context
    try:
        if not isinstance(event, dict):
            raise InvalidRequest("Request event must be an object")
        method, path = _request_method_and_path(event)
        logger.info("Handling API request", extra={"method": method, "path": path})

        if method == "OPTIONS":
            return response(200)
        if method == "GET" and path == "/items":
            return response(200, {"items": _get_all_items()})
        if method == "PUT" and path == "/items":
            encoded = event.get("isBase64Encoded", False)
            if not isinstance(encoded, bool):
                raise InvalidRequest("isBase64Encoded must be a boolean")
            item = _parse_item(event.get("body"), encoded)
            existing = table.get_item(Key={"id": item["id"]}).get("Item")
            table.put_item(Item=item)
            return response(200 if existing else 201, {"item": item})
        if method == "GET" and path.startswith("/items/"):
            item_id = _item_id(event, path)
            item = table.get_item(Key={"id": item_id}).get("Item")
            if item is None:
                return response(404, {"message": "Item not found"})
            return response(200, {"item": item})
        if method == "DELETE" and path.startswith("/items/"):
            item_id = _item_id(event, path)
            deleted = table.delete_item(
                Key={"id": item_id},
                ReturnValues="ALL_OLD",
            ).get("Attributes")
            if deleted is None:
                return response(404, {"message": "Item not found"})
            return response(200, {"message": "Item deleted", "item": deleted})

        return response(400, {"message": "Unsupported route"})
    except InvalidRequest as error:
        return response(400, {"message": str(error)})
    except Exception:
        logger.exception("Unexpected error while handling API request")
        return response(500, {"message": "An internal server error occurred"})


handler = lambda_handler
