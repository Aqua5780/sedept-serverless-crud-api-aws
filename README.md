# Build a Serverless CRUD API on AWS

A beginner-friendly REST API project that uses Amazon API Gateway, AWS Lambda,
and Amazon DynamoDB to create, read, and delete item records. The Lambda
function is written for Python 3.13 and uses Boto3 to access DynamoDB.

> **Two deployment paths:** This project documents the original manually
> configured tutorial resources and also includes an optional AWS SAM template.
> SAM creates its own stack-managed resources with generated physical names; it
> does not adopt or replace the manually created resources.

## Project objectives

- Build a serverless HTTP API with four CRUD routes.
- Validate requests and return useful HTTP status codes.
- Connect Python Lambda code to a DynamoDB table with least-privilege IAM.
- Add browser CORS support and CloudWatch logging.
- Practice both AWS Console deployment and Infrastructure as Code with SAM.

## AWS services

| Service | Purpose |
| --- | --- |
| Amazon API Gateway (HTTP API) | Receives HTTP requests and invokes the Lambda integration. |
| AWS Lambda | Runs `lambda_function.py` on Python 3.13. |
| Amazon DynamoDB | Stores items with a string `id` partition key. |
| AWS IAM | Grants Lambda only the required table actions and log permissions. |
| Amazon CloudWatch | Stores Lambda execution logs for troubleshooting and monitoring. |

## Architecture

The request path is **Client → API Gateway → Lambda → DynamoDB**. Responses
return through API Gateway to the client. IAM controls the service permissions,
and Lambda sends execution logs to CloudWatch.

![Serverless CRUD API architecture](docs/architecture.png)

The editable vector version is [docs/architecture.svg](docs/architecture.svg).

## Repository structure

```text
serverless-crud-api/
├── docs/
│   ├── architecture.png
│   └── architecture.svg
├── test_events/
│   ├── test-get-items.json
│   ├── test-missing-fields.json
│   └── test-not-found.json
├── .gitignore
├── README.md
├── cleanup.sh
├── lambda_function.py
├── requirements.txt
├── template.yaml
├── tests/
│   └── test_lambda_function.py
└── verify.py
```

## Data model

Each DynamoDB item has a required string partition key, `id`, and the following
application fields:

```json
{
  "id": "123",
  "name": "Widget",
  "price": 100
}
```

The original console tutorial table is named `http-crud-tutorial-items`. The
Lambda reads its table name from `DYNAMODB_TABLE`, defaulting to that name.
Values can be overridden with an environment variable when deploying manually.

## API endpoints

Set `API_BASE_URL` to the base URL printed by API Gateway or the SAM stack
output. Do not include an individual route path in this value.

| Method | Path | Behavior | Success |
| --- | --- | --- | --- |
| `GET` | `/items` | Retrieve every item, scanning all DynamoDB pages. | `200` |
| `GET` | `/items/{id}` | Retrieve one item by its `id`. | `200` |
| `PUT` | `/items` | Create or replace an item. | `201` new, `200` replaced |
| `DELETE` | `/items/{id}` | Delete one item by its `id`. | `200` |
| `OPTIONS` | API paths | Browser preflight response. | `200` |

Example create request:

```bash
curl -i -X PUT "$API_BASE_URL/items" \
  -H 'Content-Type: application/json' \
  -d '{"id":"123","name":"Widget","price":100}'
```

Example create response (`201 Created`):

```json
{
  "item": {
    "id": "123",
    "name": "Widget",
    "price": 100
  }
}
```

Example collection response:

```json
{
  "items": [
    {
      "id": "123",
      "name": "Widget",
      "price": 100
    }
  ]
}
```

Read, delete, invalid-input, and missing-item examples:

```bash
curl -i "$API_BASE_URL/items"
curl -i "$API_BASE_URL/items/123"
curl -i -X DELETE "$API_BASE_URL/items/123"
curl -i -X PUT "$API_BASE_URL/items" \
  -H 'Content-Type: application/json' \
  -d '{"id":"incomplete"}'
```

## Validation, responses, and CORS

For `PUT /items`, the handler requires `id`, `name`, and `price`. The `id` and
`name` must be non-empty strings. `price` must be a finite JSON number (not a
boolean or a string). Malformed JSON, a non-object body, and missing or
incorrectly typed fields return `400`.

| Status | Meaning |
| --- | --- |
| `200` | Item retrieval, replacement, deletion, or preflight succeeded. |
| `201` | A new item was created. |
| `400` | Invalid request or unsupported route. |
| `404` | The requested item does not exist. |
| `500` | Unexpected server or DynamoDB error. The response does not expose internal details. |

Every Lambda response includes `Access-Control-Allow-Origin`,
`Access-Control-Allow-Methods`, and `Access-Control-Allow-Headers`. The
`Access-Control-Allow-Origin: *` setting is suitable for this learning example;
restrict it to your trusted frontend origin before using the API in production.
For browser clients, configure CORS on API Gateway as well. This repository's
SAM HTTP API has an explicit CORS configuration; when deploying the original
manual API, configure API Gateway's CORS settings so it can answer browser
preflight requests.

Lambda logs useful request and exception information to CloudWatch. API clients
receive a generic message for unexpected failures rather than DynamoDB or
infrastructure details.

## IAM permissions

Attach the AWS-managed `AWSLambdaBasicExecutionRole` policy for CloudWatch Logs.
The Lambda execution role also needs these DynamoDB actions on the project
table's ARN only:

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": [
        "dynamodb:GetItem",
        "dynamodb:PutItem",
        "dynamodb:Scan",
        "dynamodb:UpdateItem",
        "dynamodb:DeleteItem"
      ],
      "Resource": "arn:aws:dynamodb:REGION:ACCOUNT_ID:table/http-crud-tutorial-items"
    }
  ]
}
```

Replace `REGION` and `ACCOUNT_ID` with values from your own AWS environment;
neither is stored in this repository. `UpdateItem` is included in the requested
minimum policy even though this API currently replaces items with `PutItem`.
The SAM template scopes the same actions to its own table ARN and attaches the
managed logging policy.

## Deployment

Choose **one** deployment path to start. The console path uses the existing
tutorial resource names. The SAM path creates a separate CloudFormation stack
and generated resource names so it can coexist with the original resources.

### Option A: original AWS Console deployment

This path reflects a project initially created manually in the AWS Console.
It assumes or creates these resources in `ap-northeast-1` (Tokyo):

- DynamoDB table `http-crud-tutorial-items`, partition key `id` (String).
- Lambda function `http-crud-tutorial-function`, Python 3.13 runtime.
- API Gateway HTTP API `http-crud-tutorial-api`.

1. In DynamoDB, create the table with the name and partition key above. For a
   learning project, on-demand capacity is a simple choice.
2. Create a Lambda execution role. Attach `AWSLambdaBasicExecutionRole` and an
   inline policy like the one above, replacing its resource ARN with the
   table's exact ARN.
3. Create the Lambda function using Python 3.13, the role, and
   `lambda_function.lambda_handler` as the handler. Package
   `lambda_function.py` and Boto3 if needed for your deployment environment.
4. Set the Lambda environment variable `DYNAMODB_TABLE` to
   `http-crud-tutorial-items`. The code defaults to this value if it is omitted.
5. In API Gateway, create an HTTP API and add the four routes in the endpoint
   table above. Integrate each route with the Lambda function, then deploy the
   API to a stage. Allow API Gateway to invoke the Lambda.
6. Configure API Gateway CORS for `GET`, `PUT`, `DELETE`, and `OPTIONS`, and
   allow the headers your client sends (at minimum `Content-Type`). Use a
   restricted origin for production.
7. Copy the API invoke URL, set it as `API_BASE_URL`, and run the verification
   script below.

Console labels change over time; the route methods, resource names, handler,
table key, and permissions above are the required configuration.

### Option B: AWS SAM (separate resources)

Prerequisites: AWS CLI, AWS SAM CLI, Python 3.13, and an AWS profile with
permissions to create the stack resources. Configure credentials using your
usual secure AWS CLI method; never add credentials to this repository.

From this directory:

```bash
sam validate --template-file template.yaml
sam build --template-file template.yaml
sam deploy --guided --template-file template.yaml --tags Project=serverless-crud-api
```

Choose a stack name such as `serverless-crud-api` and region
`ap-northeast-1` when prompted. The template creates its own HTTP API, Lambda,
and DynamoDB table. It intentionally does not set fixed table or function names,
so it will not collide with the manually created `http-crud-tutorial-*`
resources. Save the `ApiEndpoint` output after deployment.

SAM's HTTP API CORS configuration handles browser preflight at the gateway.
Lambda also returns CORS headers for integration responses and for direct
Lambda invocation. To change the API's allowed browser origins, update
`CorsConfiguration` in `template.yaml` and redeploy.

## Testing

### Lambda console test events

Use the JSON files in `test_events/` as HTTP API payload format 2.0 Lambda test
events:

- `test-get-items.json` calls `GET /items`.
- `test-missing-fields.json` calls `PUT /items` with an incomplete item and
  should return `400`.
- `test-not-found.json` calls `GET /items/does-not-exist` and should return
  `404` when that ID is absent.

When testing with the Lambda console, ensure the function role can access the
table and the function's `DYNAMODB_TABLE` value points to that table.

### Local unit tests

Install the requirements and run the offline handler tests from this directory:

```bash
python3 -m pip install -r requirements.txt
python3 -m unittest discover -s tests -v
```

These tests replace the DynamoDB table with an in-memory mock; they do not
contact AWS.

### Deployed API end-to-end check

`verify.py` uses only the Python standard library for HTTP requests and creates
a UUID-based item ID to avoid overwriting existing records. It tests API
reachability, create, list, get, delete, not-found, and invalid input:

```bash
export API_BASE_URL='https://your-api-id.execute-api.ap-northeast-1.amazonaws.com/'
python3 verify.py
```

The script's invalid-input and deleted-item checks expect `400` and `404`
responses respectively. It does not need AWS credentials because it talks to
the public API endpoint.

## Cleanup

For SAM resources, the script requires an explicit stack name, verifies that
the CloudFormation stack has the `Project=serverless-crud-api` tag, and asks
for a typed confirmation before it requests stack deletion. Deploy with the
tag shown in the SAM command above:

```bash
./cleanup.sh --stack-name serverless-crud-api --region ap-northeast-1
```

**Stack deletion deletes the SAM-managed DynamoDB table and its data.** Check
the stack name and region before confirming. The script never searches for or
deletes resources created manually in the AWS Console. To remove manually
created resources, review and delete each one yourself in AWS; this script does
not do that.

## Key concepts and learning outcomes

- Serverless request routing and Lambda proxy responses with HTTP API payload
  format 2.0.
- CRUD operations using DynamoDB's `GetItem`, `PutItem`, `Scan`, and
  `DeleteItem` APIs.
- Pagination using `LastEvaluatedKey` when scanning DynamoDB.
- Input validation, safe client-facing errors, numeric JSON serialization, and
  browser CORS.
- Least-privilege execution roles and CloudWatch-based troubleshooting.
- Manual cloud configuration versus repeatable infrastructure deployment with
  AWS SAM and CloudFormation.

## Local development notes

Install the single runtime dependency if you want to import or package the
Lambda code locally:

```bash
python3 -m pip install -r requirements.txt
```

The API verification script itself does not require third-party packages.
Local Lambda invocation still needs AWS credentials and access to a DynamoDB
table unless you use an isolated mock or local DynamoDB setup.

The PNG diagram is checked in. To regenerate it after editing the SVG, install
the optional `librsvg` renderer (for example, `brew install librsvg` on macOS)
and run:

```bash
rsvg-convert --output docs/architecture.png docs/architecture.svg
```

`librsvg` is only needed to regenerate the diagram and is not an application
dependency in `requirements.txt`.
