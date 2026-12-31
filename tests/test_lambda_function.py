import json
import unittest
from decimal import Decimal
from unittest.mock import Mock, patch

import lambda_function


def event(method: str, path: str, body: str | None = None) -> dict:
    payload = {
        "version": "2.0",
        "rawPath": path,
        "requestContext": {"http": {"method": method, "path": path}},
        "isBase64Encoded": False,
    }
    if body is not None:
        payload["body"] = body
    if path.startswith("/items/"):
        payload["pathParameters"] = {"id": path.removeprefix("/items/")}
    return payload


class LambdaHandlerTests(unittest.TestCase):
    def invoke(self, request: dict) -> tuple[int, dict]:
        result = lambda_function.lambda_handler(request, None)
        return result["statusCode"], json.loads(result["body"]) if result["body"] else {}

    @patch.object(lambda_function, "table")
    def test_scan_follows_all_pages_and_converts_decimals(self, table: Mock) -> None:
        table.scan.side_effect = [
            {"Items": [{"id": "one", "price": Decimal("12.5")}], "LastEvaluatedKey": {"id": "one"}},
            {"Items": [{"id": "two", "price": Decimal("4")}]},
        ]

        status, body = self.invoke(event("GET", "/items"))

        self.assertEqual(status, 200)
        self.assertEqual(body["items"], [{"id": "one", "price": 12.5}, {"id": "two", "price": 4}])
        self.assertEqual(table.scan.call_count, 2)
        self.assertEqual(table.scan.call_args_list[1].kwargs, {"ExclusiveStartKey": {"id": "one"}})

    @patch.object(lambda_function, "table")
    def test_put_returns_created_then_replaced(self, table: Mock) -> None:
        table.get_item.side_effect = [{}, {"Item": {"id": "123"}}]
        request = event("PUT", "/items", '{"id":"123","name":"Widget","price":12.5}')

        created_status, created = self.invoke(request)
        replaced_status, _ = self.invoke(request)

        self.assertEqual(created_status, 201)
        self.assertEqual(created["item"]["price"], 12.5)
        self.assertIsInstance(table.put_item.call_args_list[0].kwargs["Item"]["price"], Decimal)
        self.assertEqual(replaced_status, 200)

    @patch.object(lambda_function, "table")
    def test_invalid_put_returns_400_with_cors(self, table: Mock) -> None:
        status, body = self.invoke(event("PUT", "/items", '{"id":"123","name":"Widget"}'))

        self.assertEqual(status, 400)
        self.assertIn("price", body["message"])
        self.assertEqual(
            lambda_function.lambda_handler(event("OPTIONS", "/items"), None)["headers"][
                "Access-Control-Allow-Methods"
            ],
            "GET, PUT, DELETE, OPTIONS",
        )
        table.put_item.assert_not_called()

    @patch.object(lambda_function, "table")
    def test_malformed_context_and_json_return_400(self, table: Mock) -> None:
        malformed_event = event("PUT", "/items", "{")
        malformed_context = event("GET", "/items")
        malformed_context["requestContext"] = "not-an-object"

        self.assertEqual(self.invoke(malformed_event)[0], 400)
        self.assertEqual(self.invoke(malformed_context)[0], 400)
        table.put_item.assert_not_called()

    @patch.object(lambda_function, "table")
    def test_get_and_delete_return_404_for_missing_item(self, table: Mock) -> None:
        table.get_item.return_value = {}
        table.delete_item.return_value = {}

        self.assertEqual(self.invoke(event("GET", "/items/missing"))[0], 404)
        self.assertEqual(self.invoke(event("DELETE", "/items/missing"))[0], 404)

    @patch.object(lambda_function, "table")
    def test_database_failure_returns_generic_500(self, table: Mock) -> None:
        table.scan.side_effect = RuntimeError("internal detail")

        status, body = self.invoke(event("GET", "/items"))

        self.assertEqual(status, 500)
        self.assertNotIn("internal detail", body["message"])


if __name__ == "__main__":
    unittest.main()
