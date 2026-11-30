"""Read-only AWS connectivity check used by the `AWS verify` GitHub Action.

Checks, in order: STS identity, S3 bucket access, Knowledge Base + data source status, and
that the configured foundation model exists. Settings come from the same env vars as the app.
Never prints credentials or the full account id. Exit code 1 if any check fails.
"""

import sys
from collections.abc import Callable

from botocore.exceptions import BotoCoreError, ClientError

from app.clients.aws import make_client
from app.core.config import Settings


def check_identity(s: Settings) -> str:
    ident = make_client("sts", s.aws_region).get_caller_identity()
    return f"authenticated, account ending {ident['Account'][-4:]}"


def check_s3(s: Settings) -> str:
    if not s.s3_bucket:
        raise ValueError("S3_BUCKET is not set")
    client = make_client("s3", s.aws_region)
    resp = client.list_objects_v2(Bucket=s.s3_bucket, Prefix=s.s3_prefix, MaxKeys=1)
    return f"bucket reachable, objects under '{s.s3_prefix}': {resp.get('KeyCount', 0) > 0}"


def check_knowledge_base(s: Settings) -> str:
    if not s.kb_configured:
        raise ValueError("BEDROCK_KB_ID / BEDROCK_DATA_SOURCE_ID not set")
    client = make_client("bedrock-agent", s.aws_region)
    kb = client.get_knowledge_base(knowledgeBaseId=s.bedrock_kb_id)["knowledgeBase"]
    ds = client.get_data_source(
        knowledgeBaseId=s.bedrock_kb_id, dataSourceId=s.bedrock_data_source_id
    )["dataSource"]
    if kb["status"] != "ACTIVE":
        raise RuntimeError(f"knowledge base status is {kb['status']}")
    return f"KB {kb['status']}, data source {ds['status']}"


def check_model(s: Settings) -> str:
    if not s.bedrock_model_arn:
        raise ValueError("BEDROCK_MODEL_ARN is not set")
    model_id = s.bedrock_model_arn.rsplit("/", 1)[-1]
    client = make_client("bedrock", s.aws_region)
    detail = client.get_foundation_model(modelIdentifier=model_id)["modelDetails"]
    return f"model {detail['modelId']} lifecycle {detail['modelLifecycle']['status']}"


CHECKS: list[tuple[str, Callable[[Settings], str]]] = [
    ("sts", check_identity),
    ("s3", check_s3),
    ("bedrock-kb", check_knowledge_base),
    ("bedrock-model", check_model),
]


def main() -> int:
    settings = Settings()
    failures = 0
    for name, fn in CHECKS:
        try:
            print(f"PASS {name}: {fn(settings)}")
        except ClientError as exc:
            print(f"FAIL {name}: AWS error {exc.response.get('Error', {}).get('Code')}")
            failures += 1
        except BotoCoreError as exc:
            print(f"FAIL {name}: {type(exc).__name__}")
            failures += 1
        except (ValueError, RuntimeError) as exc:
            print(f"FAIL {name}: {exc}")
            failures += 1
    print(f"{len(CHECKS) - failures}/{len(CHECKS)} checks passed")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
