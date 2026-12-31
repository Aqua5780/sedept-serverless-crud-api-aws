#!/usr/bin/env bash
set -euo pipefail

cat <<'NOTICE'
This script deletes the named SAM CloudFormation stack, including its
stack-managed HTTP API, Lambda function, IAM role, log group, and DynamoDB
table. If the stack owns the table, its data is deleted too.
It does not search for or delete manually created tutorial resources.
NOTICE

STACK_NAME=""
AWS_REGION="${AWS_REGION:-ap-northeast-1}"

while (($#)); do
  case "$1" in
    --stack-name)
      if (($# < 2)); then
        echo "Missing value for --stack-name." >&2
        exit 2
      fi
      STACK_NAME="$2"
      shift 2
      ;;
    --region)
      if (($# < 2)); then
        echo "Missing value for --region." >&2
        exit 2
      fi
      AWS_REGION="$2"
      shift 2
      ;;
    *)
      echo "Usage: $0 --stack-name STACK_NAME [--region AWS_REGION]" >&2
      exit 2
      ;;
  esac
done

if [[ -z "$STACK_NAME" ]]; then
  echo "A stack name is required; no resources were changed." >&2
  echo "Usage: $0 --stack-name STACK_NAME [--region AWS_REGION]" >&2
  exit 2
fi

if ! command -v aws >/dev/null 2>&1; then
  echo "AWS CLI is required; no resources were changed." >&2
  exit 2
fi

PROJECT_TAG="$(
  aws cloudformation describe-stacks \
    --stack-name "$STACK_NAME" \
    --region "$AWS_REGION" \
    --query "Stacks[0].Tags[?Key=='Project'].Value | [0]" \
    --output text
)"
if [[ "$PROJECT_TAG" != "serverless-crud-api" ]]; then
  echo "Stack is not tagged Project=serverless-crud-api; no resources were changed." >&2
  exit 1
fi

printf 'About to delete CloudFormation stack "%s" in region "%s".\n' "$STACK_NAME" "$AWS_REGION"
printf 'This may delete the stack-managed DynamoDB table and all its data.\n'
printf 'Type the stack name to confirm: '
read -r CONFIRMATION
if [[ "$CONFIRMATION" != "$STACK_NAME" ]]; then
  echo "Confirmation did not match; no resources were changed."
  exit 1
fi

aws cloudformation delete-stack --stack-name "$STACK_NAME" --region "$AWS_REGION"
aws cloudformation wait stack-delete-complete --stack-name "$STACK_NAME" --region "$AWS_REGION"
printf 'Stack "%s" was deleted.\n' "$STACK_NAME"
