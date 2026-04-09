"""
utils.py – Formatting helpers used by the Streamlit app.
"""

from datetime import datetime


def format_citations(citations: list) -> str:
    """Return a markdown string of numbered citations."""
    if not citations:
        return "_No source documents retrieved._"
    lines = []
    for i, c in enumerate(citations, 1):
        score_pct = f"{c.get('score', 0) * 100:.0f}%"
        lines.append(
            f"**[{i}] {c.get('source', 'Unknown')}** · relevance {score_pct}\n"
            f"> {c.get('excerpt', '')[:200]}…"
        )
    return "\n\n".join(lines)


def format_response_metadata(latency: float, n_sources: int) -> str:
    """One-liner metadata footer for a RAG response."""
    ts = datetime.now().strftime("%H:%M:%S")
    return (
        f"⏱ {latency:.2f}s · 📚 {n_sources} source(s) retrieved · 🕐 {ts}"
    )


def truncate(text: str, max_len: int = 300, suffix: str = "…") -> str:
    if len(text) <= max_len:
        return text
    return text[:max_len].rstrip() + suffix
