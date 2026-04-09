# Enterprise Knowledge Base Q&A System
### Amazon Bedrock Knowledge Bases · RAG · Streamlit · EC2

---

## Architecture

```
User (Browser)
     │  HTTP :8501
     ▼
┌──────────────────────────────┐
│  EC2 Instance (IAM Role)     │
│  ┌────────────────────────┐  │
│  │  Streamlit (app.py)    │  │
│  │  BedrockRAGClient      │  │
│  └────────────┬───────────┘  │
└───────────────┼──────────────┘
                │ AWS SDK (boto3)
    ┌───────────┴────────────┐
    │  Amazon Bedrock        │
    │  Knowledge Base (RAG)  │
    │  ┌─────────────────┐  │
    │  │ Vector Store    │  │
    │  │ (OpenSearch /   │  │
    │  │  Aurora / Redis)│  │
    │  └────────┬────────┘  │
    │           │retrieve    │
    │  ┌────────▼────────┐  │
    │  │ Foundation Model│  │
    │  │ (Claude 3.5)    │  │
    │  └─────────────────┘  │
    └────────────────────────┘
              │  S3
    ┌─────────▼──────────┐
    │ Company Documents  │
    │ (PDFs, DOCX, TXT…) │
    └────────────────────┘
```

---

## Prerequisites

| Requirement | Detail |
|---|---|
| AWS Account | With Bedrock access enabled |
| Foundation Model | Claude 3.5 Sonnet enabled in Bedrock console |
| Knowledge Base | Created in Amazon Bedrock (see below) |
| EC2 Instance | Amazon Linux 2023 or Ubuntu 22.04, t3.small+ |
| IAM Role | Attached to EC2 with `iam_policy.json` permissions |
| Python | 3.9+ |

---

## Step-by-Step Setup

### 1 · Upload Documents to S3

```bash
# Create bucket
aws s3 mb s3://your-company-kb-docs --region us-east-1

# Upload your internal documents
aws s3 cp ./docs/ s3://your-company-kb-docs/documents/ --recursive
```

Supported formats: PDF, DOCX, TXT, HTML, Markdown, CSV.

---

### 2 · Create Amazon Bedrock Knowledge Base

1. AWS Console → **Amazon Bedrock** → **Knowledge bases** → **Create**
2. Name: `enterprise-kb`
3. IAM role: let Bedrock create one, or use an existing role
4. Data source: **S3** → `s3://your-company-kb-docs/documents/`
5. Embedding model: **Titan Embeddings G1 - Text**
6. Vector store: **OpenSearch Serverless** (default) or Aurora PostgreSQL
7. Click **Create** → wait ~5 min → note the **Knowledge Base ID**
8. Click **Sync** to index your documents

---

### 3 · Create IAM Role for EC2

```bash
# Create the role
aws iam create-role \
  --role-name EnterpriseRAGRole \
  --assume-role-policy-document '{
    "Version":"2012-10-17",
    "Statement":[{
      "Effect":"Allow",
      "Principal":{"Service":"ec2.amazonaws.com"},
      "Action":"sts:AssumeRole"
    }]
  }'

# Edit iam_policy.json — replace YOUR-BUCKET-NAME — then attach
aws iam put-role-policy \
  --role-name EnterpriseRAGRole \
  --policy-name BedrockKBAccess \
  --policy-document file://iam_policy.json

# Create instance profile
aws iam create-instance-profile --instance-profile-name EnterpriseRAGProfile
aws iam add-role-to-instance-profile \
  --instance-profile-name EnterpriseRAGProfile \
  --role-name EnterpriseRAGRole
```

---

### 4 · Launch EC2 Instance

```bash
aws ec2 run-instances \
  --image-id ami-0c02fb55956c7d316 \   # Amazon Linux 2023 us-east-1
  --instance-type t3.small \
  --iam-instance-profile Name=EnterpriseRAGProfile \
  --security-group-ids sg-XXXXXXXX \
  --key-name your-key-pair \
  --tag-specifications 'ResourceType=instance,Tags=[{Key=Name,Value=enterprise-rag}]'
```

**Security group inbound rules required:**
- Port 22 (SSH) – your IP
- Port 8501 (Streamlit) – your IP or `0.0.0.0/0`

---

### 5 · Deploy the App

```bash
# SSH into EC2
ssh -i your-key.pem ec2-user@<EC2-PUBLIC-IP>

# Clone/copy project files, then:
cd enterprise-rag
nano deploy.sh          # Set KNOWLEDGE_BASE_ID and S3_BUCKET_NAME
bash deploy.sh
```

App will be live at: `http://<EC2-PUBLIC-IP>:8501`

---

## Project Structure

```
enterprise-rag/
├── app.py              # Streamlit UI (main entry point)
├── bedrock_client.py   # Amazon Bedrock RAG client wrapper
├── config.py           # Configuration (env-var driven)
├── utils.py            # Formatting helpers
├── requirements.txt    # Python dependencies
├── deploy.sh           # EC2 deploy script
├── iam_policy.json     # IAM permissions for EC2 role
└── README.md
```

---

## Environment Variables

| Variable | Required | Default | Description |
|---|---|---|---|
| `KNOWLEDGE_BASE_ID` | ✅ | — | Bedrock KB ID |
| `AWS_REGION` | ✅ | `us-east-1` | AWS region |
| `MODEL_ID` | ❌ | Claude 3.5 Sonnet | Foundation model ARN |
| `MAX_RESULTS` | ❌ | `5` | Retrieved chunks per query |
| `S3_BUCKET_NAME` | ❌ | — | S3 bucket for documents |

---

## How RAG Works (in this app)

1. **Question** arrives from the user.
2. Bedrock embeds the question using **Titan Embeddings**.
3. **Vector similarity search** finds the top-N most relevant chunks from your documents.
4. Retrieved chunks are injected into a **prompt context**.
5. **Claude 3.5 Sonnet** generates a grounded, citation-backed answer.
6. Citations (source file + relevance score) are returned alongside the answer.

---

## Troubleshooting

| Error | Fix |
|---|---|
| `NoCredentialsError` | Attach IAM role to EC2; do not hard-code keys |
| `AccessDeniedException` | Check `iam_policy.json` is attached to the role |
| `ResourceNotFoundException` | Verify `KNOWLEDGE_BASE_ID` and region |
| Port 8501 unreachable | Add inbound rule to EC2 security group |
| Empty answers | Re-sync Knowledge Base after uploading new docs |

---

## Security Best Practices

- ✅ Use EC2 IAM Instance Profile (never store keys in code)
- ✅ Restrict security group to known IPs in production
- ✅ Enable S3 bucket versioning and server-side encryption
- ✅ Enable AWS CloudTrail for audit logging
- ✅ Consider putting the app behind an ALB + HTTPS in production
