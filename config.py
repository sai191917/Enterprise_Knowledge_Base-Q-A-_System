"""
config.py – Central configuration for the Enterprise RAG app.
Override any value with an environment variable of the same name.
"""

import os

# ── AWS / Bedrock ──────────────────────────────────────────────────────────────
AWS_REGION           = os.getenv("AWS_REGION", "us-east-1")
KNOWLEDGE_BASE_ID    = os.getenv("KNOWLEDGE_BASE_ID", "")   # Required – set before running
MODEL_ID             = os.getenv(
    "MODEL_ID",
    "anthropic.claude-3-5-sonnet-20241022-v2:0",
)
MAX_RESULTS          = int(os.getenv("MAX_RESULTS", "5"))

# ── S3 (for document upload) ───────────────────────────────────────────────────
S3_BUCKET_NAME       = os.getenv("S3_BUCKET_NAME", "")      # e.g. my-company-kb-docs

# ── App UI ─────────────────────────────────────────────────────────────────────
APP_TITLE            = os.getenv("APP_TITLE", "Enterprise Knowledge Base Q&A")
APP_SUBTITLE         = os.getenv(
    "APP_SUBTITLE",
    "Powered by Amazon Bedrock Knowledge Bases · RAG",
)

# ── Logging ────────────────────────────────────────────────────────────────────
LOG_LEVEL            = os.getenv("LOG_LEVEL", "INFO")
