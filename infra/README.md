# Infrastructure

| File | Purpose |
|---|---|
| `iam-policy.json` | Least-privilege policy for the SmartPDF API identity. Replace `REPLACE_BUCKET`, `REPLACE_ACCOUNT_ID`, `REPLACE_KB_ID` (and the model ARN if you switch models). |

Create it with the AWS CLI:

```bash
aws iam create-policy --policy-name SmartPdfApi --policy-document file://infra/iam-policy.json
```

Attach it to the IAM user / role the API runs as (an EC2 instance role when deployed; see
[`docs/DEPLOYMENT.md`](../docs/DEPLOYMENT.md)). Full setup: [`docs/AWS_SETUP.md`](../docs/AWS_SETUP.md).
