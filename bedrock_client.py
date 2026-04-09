"""
bedrock_client.py
Wraps Amazon Bedrock retrieve_and_generate (managed RAG) and the
lower-level retrieve + InvokeModel flow so callers get a single .query() API.
"""

import boto3
import json
import logging
from botocore.exceptions import ClientError, NoCredentialsError

logger = logging.getLogger(__name__)


class BedrockRAGClient:
    """
    Thin wrapper around Amazon Bedrock Knowledge Bases.

    Uses `retrieve_and_generate` (single API call) so Bedrock handles
    chunking, embedding, retrieval, and generation end-to-end.
    Falls back to a manual retrieve → generate loop if needed.
    """

    def __init__(
        self,
        knowledge_base_id: str,
        region_name: str = "us-east-1",
        model_id: str = "anthropic.claude-3-5-sonnet-20241022-v2:0",
        max_results: int = 5,
    ):
        if not knowledge_base_id:
            raise ValueError("knowledge_base_id must not be empty.")

        self.knowledge_base_id = knowledge_base_id
        self.model_id = model_id
        self.max_results = max_results

        # Bedrock Agent Runtime – retrieve_and_generate lives here
        self.agent_runtime = boto3.client(
            "bedrock-agent-runtime", region_name=region_name
        )
        # Bedrock Runtime – for direct InvokeModel calls
        self.bedrock_runtime = boto3.client(
            "bedrock-runtime", region_name=region_name
        )

        # Quick connectivity check
        self._validate_connection()

    # ── Public API ────────────────────────────────────────────────────────────

    def query(self, question: str) -> dict:
        """
        Run RAG query. Returns:
        {
            "answer":    str,
            "citations": [{"source": str, "excerpt": str, "score": float}],
            "raw":       dict   # full Bedrock response
        }
        """
        try:
            return self._retrieve_and_generate(question)
        except ClientError as e:
            code = e.response["Error"]["Code"]
            logger.warning(
                "retrieve_and_generate failed (%s), falling back to manual flow.", code
            )
            return self._manual_rag(question)

    # ── Private helpers ───────────────────────────────────────────────────────

    def _validate_connection(self):
        """Lightweight probe – list KBs (no quota cost)."""
        try:
            agent = boto3.client(
                "bedrock-agent",
                region_name=self.agent_runtime.meta.region_name,
            )
            agent.list_knowledge_bases(maxResults=1)
        except NoCredentialsError:
            raise RuntimeError(
                "No AWS credentials found. Attach an IAM role to this EC2 instance "
                "or set AWS_ACCESS_KEY_ID / AWS_SECRET_ACCESS_KEY environment variables."
            )
        except ClientError as e:
            # ValidationException or AccessDenied still means credentials work
            if e.response["Error"]["Code"] not in ("ValidationException", "AccessDeniedException"):
                raise

    def _retrieve_and_generate(self, question: str) -> dict:
        """Single-call managed RAG via Bedrock Knowledge Bases."""
        resp = self.agent_runtime.retrieve_and_generate(
            input={"text": question},
            retrieveAndGenerateConfiguration={
                "type": "KNOWLEDGE_BASE",
                "knowledgeBaseConfiguration": {
                    "knowledgeBaseId": self.knowledge_base_id,
                    "modelArn": f"arn:aws:bedrock:{self.agent_runtime.meta.region_name}::foundation-model/{self.model_id}",
                    "retrievalConfiguration": {
                        "vectorSearchConfiguration": {
                            "numberOfResults": self.max_results
                        }
                    },
                },
            },
        )

        answer = resp.get("output", {}).get("text", "No answer generated.")
        citations = self._parse_citations(resp.get("citations", []))
        return {"answer": answer, "citations": citations, "raw": resp}

    def _manual_rag(self, question: str) -> dict:
        """
        Fallback: retrieve chunks → build prompt → invoke model directly.
        Useful when retrieve_and_generate is unavailable in a region.
        """
        # 1. Retrieve
        retrieve_resp = self.agent_runtime.retrieve(
            knowledgeBaseId=self.knowledge_base_id,
            retrievalQuery={"text": question},
            retrievalConfiguration={
                "vectorSearchConfiguration": {"numberOfResults": self.max_results}
            },
        )
        results = retrieve_resp.get("retrievalResults", [])

        # 2. Build context
        context_blocks = []
        citations = []
        for i, r in enumerate(results, 1):
            content = r.get("content", {}).get("text", "")
            location = r.get("location", {})
            source = self._extract_source(location)
            score = r.get("score", 0.0)
            context_blocks.append(f"[{i}] {content}")
            citations.append({"source": source, "excerpt": content[:500], "score": score})

        context = "\n\n".join(context_blocks) or "No relevant documents found."

        # 3. Build prompt (Claude Messages API format)
        prompt_messages = [
            {
                "role": "user",
                "content": (
                    "You are an enterprise knowledge assistant. "
                    "Answer the question using ONLY the provided context. "
                    "If the context doesn't contain the answer, say so clearly. "
                    "Cite sources with [N] notation.\n\n"
                    f"Context:\n{context}\n\nQuestion: {question}"
                ),
            }
        ]

        # 4. Invoke model
        body = json.dumps(
            {
                "anthropic_version": "bedrock-2023-05-31",
                "max_tokens": 1024,
                "messages": prompt_messages,
            }
        )
        invoke_resp = self.bedrock_runtime.invoke_model(
            modelId=self.model_id,
            contentType="application/json",
            accept="application/json",
            body=body,
        )
        resp_body = json.loads(invoke_resp["body"].read())
        answer = resp_body.get("content", [{}])[0].get("text", "No answer generated.")

        return {"answer": answer, "citations": citations, "raw": retrieve_resp}

    @staticmethod
    def _parse_citations(raw_citations: list) -> list:
        parsed = []
        for cit in raw_citations:
            for ref in cit.get("retrievedReferences", []):
                content = ref.get("content", {}).get("text", "")
                location = ref.get("location", {})
                source = BedrockRAGClient._extract_source(location)
                parsed.append(
                    {
                        "source": source,
                        "excerpt": content[:500],
                        "score": ref.get("score", 0.0),
                    }
                )
        return parsed

    @staticmethod
    def _extract_source(location: dict) -> str:
        if "s3Location" in location:
            uri = location["s3Location"].get("uri", "")
            return uri.split("/")[-1] or uri
        if "webLocation" in location:
            return location["webLocation"].get("url", "Web source")
        return "Internal document"
