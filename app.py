"""
Enterprise Knowledge Base Q&A System
Using Amazon Bedrock Knowledge Bases (RAG)
"""

import streamlit as st
import boto3
import json
import time
from datetime import datetime
from config import (
    AWS_REGION,
    KNOWLEDGE_BASE_ID,
    MODEL_ID,
    MAX_RESULTS,
    APP_TITLE,
    APP_SUBTITLE,
)
from bedrock_client import BedrockRAGClient
from utils import format_citations, format_response_metadata

# ── Page config ──────────────────────────────────────────────────────────────
st.set_page_config(
    page_title=APP_TITLE,
    page_icon="🧠",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── Custom CSS ────────────────────────────────────────────────────────────────
st.markdown(
    """
    <style>
    .main-header {
        background: linear-gradient(135deg, #1a1a2e 0%, #16213e 50%, #0f3460 100%);
        padding: 2rem;
        border-radius: 12px;
        margin-bottom: 2rem;
        text-align: center;
    }
    .main-header h1 { color: #e94560; font-size: 2rem; margin: 0; }
    .main-header p  { color: #a8b2d8; margin: 0.5rem 0 0; }

    .answer-box {
        background: #1e1e2e;
        border-left: 4px solid #e94560;
        border-radius: 8px;
        padding: 1.5rem;
        margin: 1rem 0;
        color: #cdd6f4;
        line-height: 1.7;
    }
    .citation-card {
        background: #181825;
        border: 1px solid #313244;
        border-radius: 8px;
        padding: 1rem;
        margin: 0.5rem 0;
        font-size: 0.85rem;
        color: #a6adc8;
    }
    .citation-card .source-title {
        color: #89b4fa;
        font-weight: 600;
        font-size: 0.9rem;
    }
    .citation-card .score-badge {
        background: #313244;
        color: #a6e3a1;
        padding: 2px 8px;
        border-radius: 12px;
        font-size: 0.75rem;
        float: right;
    }
    .metric-card {
        background: #1e1e2e;
        border: 1px solid #313244;
        border-radius: 8px;
        padding: 1rem;
        text-align: center;
    }
    .metric-card .value { font-size: 1.5rem; font-weight: 700; color: #cba6f7; }
    .metric-card .label { font-size: 0.8rem; color: #6c7086; margin-top: 4px; }

    .stTextArea textarea {
        background: #1e1e2e !important;
        color: #cdd6f4 !important;
        border: 1px solid #313244 !important;
        border-radius: 8px !important;
    }
    .history-item {
        background: #181825;
        border-radius: 8px;
        padding: 0.75rem 1rem;
        margin: 0.4rem 0;
        cursor: pointer;
        border: 1px solid #313244;
        font-size: 0.85rem;
        color: #a6adc8;
    }
    .history-item:hover { border-color: #e94560; }
    </style>
    """,
    unsafe_allow_html=True,
)

# ── Session state ─────────────────────────────────────────────────────────────
if "chat_history" not in st.session_state:
    st.session_state.chat_history = []
if "rag_client" not in st.session_state:
    st.session_state.rag_client = None
if "total_queries" not in st.session_state:
    st.session_state.total_queries = 0
if "avg_latency" not in st.session_state:
    st.session_state.avg_latency = 0.0

# ── Header ────────────────────────────────────────────────────────────────────
st.markdown(
    f"""
    <div class="main-header">
        <h1>🧠 {APP_TITLE}</h1>
        <p>{APP_SUBTITLE}</p>
    </div>
    """,
    unsafe_allow_html=True,
)

# ── Sidebar ───────────────────────────────────────────────────────────────────
with st.sidebar:
    st.markdown("### ⚙️ Configuration")

    kb_id = st.text_input(
        "Knowledge Base ID",
        value=KNOWLEDGE_BASE_ID,
        help="Your Amazon Bedrock Knowledge Base ID",
    )
    region = st.selectbox(
        "AWS Region",
        ["us-east-1", "us-west-2", "eu-west-1", "ap-southeast-1"],
        index=["us-east-1", "us-west-2", "eu-west-1", "ap-southeast-1"].index(
            AWS_REGION
        ),
    )
    model = st.selectbox(
        "Foundation Model",
        [
            "anthropic.claude-3-5-sonnet-20241022-v2:0",
            "anthropic.claude-3-haiku-20240307-v1:0",
            "anthropic.claude-3-opus-20240229-v1:0",
            "amazon.titan-text-premier-v1:0",
        ],
        index=0,
    )
    max_results = st.slider("Max Retrieved Chunks", 1, 10, MAX_RESULTS)

    st.markdown("---")
    st.markdown("### 🔗 Connection")

    if st.button("🔌 Connect to Bedrock", use_container_width=True):
        with st.spinner("Connecting…"):
            try:
                client = BedrockRAGClient(
                    knowledge_base_id=kb_id,
                    region_name=region,
                    model_id=model,
                    max_results=max_results,
                )
                st.session_state.rag_client = client
                st.success("✅ Connected!")
            except Exception as e:
                st.error(f"Connection failed: {e}")

    status = "🟢 Connected" if st.session_state.rag_client else "🔴 Not connected"
    st.info(status)

    st.markdown("---")
    st.markdown("### 📊 Session Stats")
    col1, col2 = st.columns(2)
    with col1:
        st.markdown(
            f'<div class="metric-card"><div class="value">{st.session_state.total_queries}</div>'
            '<div class="label">Queries</div></div>',
            unsafe_allow_html=True,
        )
    with col2:
        st.markdown(
            f'<div class="metric-card"><div class="value">{st.session_state.avg_latency:.1f}s</div>'
            '<div class="label">Avg Latency</div></div>',
            unsafe_allow_html=True,
        )

    st.markdown("---")
    st.markdown("### 🕓 History")
    for i, item in enumerate(reversed(st.session_state.chat_history[-10:])):
        q = item["question"][:55] + ("…" if len(item["question"]) > 55 else "")
        st.markdown(f'<div class="history-item">💬 {q}</div>', unsafe_allow_html=True)

    if st.button("🗑️ Clear History", use_container_width=True):
        st.session_state.chat_history = []
        st.session_state.total_queries = 0
        st.session_state.avg_latency = 0.0
        st.rerun()

# ── Main Q&A area ─────────────────────────────────────────────────────────────
st.markdown("### 💬 Ask a Question")

sample_questions = [
    "What is the company's remote work policy?",
    "Summarize the Q3 financial results.",
    "What are the data security requirements?",
    "Explain the employee onboarding process.",
]

cols = st.columns(len(sample_questions))
for col, q in zip(cols, sample_questions):
    if col.button(q, use_container_width=True):
        st.session_state["prefill_question"] = q

question = st.text_area(
    "Your question",
    value=st.session_state.pop("prefill_question", ""),
    placeholder="Ask anything about your company documents…",
    height=100,
    label_visibility="collapsed",
)

submit = st.button("🔍 Get Answer", type="primary", use_container_width=True)

if submit:
    if not question.strip():
        st.warning("Please enter a question.")
    elif not st.session_state.rag_client:
        st.error("Connect to Amazon Bedrock first using the sidebar.")
    else:
        with st.spinner("Retrieving relevant documents and generating answer…"):
            t0 = time.time()
            result = st.session_state.rag_client.query(question)
            latency = time.time() - t0

        # Update stats
        n = st.session_state.total_queries
        st.session_state.avg_latency = (
            st.session_state.avg_latency * n + latency
        ) / (n + 1)
        st.session_state.total_queries += 1

        # Save to history
        st.session_state.chat_history.append(
            {
                "question": question,
                "answer": result.get("answer", ""),
                "citations": result.get("citations", []),
                "latency": latency,
                "timestamp": datetime.now().strftime("%H:%M:%S"),
            }
        )

# ── Display results ────────────────────────────────────────────────────────────
for item in reversed(st.session_state.chat_history):
    with st.container():
        st.markdown(f"**🙋 Question** · `{item['timestamp']}`")
        st.markdown(f"> {item['question']}")

        st.markdown("**🤖 Answer**")
        st.markdown(
            f'<div class="answer-box">{item["answer"]}</div>',
            unsafe_allow_html=True,
        )

        if item.get("citations"):
            with st.expander(f"📚 Sources ({len(item['citations'])} documents)"):
                for i, cit in enumerate(item["citations"], 1):
                    score_pct = f"{cit.get('score', 0) * 100:.0f}%"
                    st.markdown(
                        f"""
                        <div class="citation-card">
                            <span class="source-title">📄 [{i}] {cit.get('source', 'Unknown')}</span>
                            <span class="score-badge">Relevance: {score_pct}</span>
                            <br/><br/>
                            <em>{cit.get('excerpt', '')[:300]}…</em>
                        </div>
                        """,
                        unsafe_allow_html=True,
                    )

        st.markdown(
            f"<small>⏱ Response time: {item['latency']:.2f}s</small>",
            unsafe_allow_html=True,
        )
        st.divider()
