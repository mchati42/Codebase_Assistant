from pydantic import BaseModel

from app.rag.chunker import CodeChunk


class Source(BaseModel):
    path: str
    start_line: int
    end_line: int


def build_context(chunks: list[CodeChunk]) -> str:
    """Format retrieved chunks as labelled context for the prompt."""
    if not chunks:
        return ""

    blocks: list[str] = []
    for index, chunk in enumerate(chunks, start=1):
        text = chunk.text
        if len(text) > 1500:
            text = text[:1500] + "\n...[truncated]"
        blocks.append(
            f"[{index}] {chunk.path}:{chunk.start_line}-{chunk.end_line}\n"
            f"{text}"
        )
    return "\n\n".join(blocks)


def build_prompt(
    question: str,
    context: str,
    history: list[dict[str, str]] | None = None,
) -> str:
    """Build the final prompt with rules, optional history, context, and question."""
    history_section = ""
    if history:
        lines = []
        for item in history[-6:]:
            role = "User" if item["role"] == "user" else "Assistant"
            content = item["content"].strip()
            if len(content) > 1500:
                content = content[:1500] + "\n...[truncated]"
            lines.append(f"{role}: {content}")
        history_section = (
            "Conversation so far (for follow-up context only):\n"
            + "\n\n".join(lines)
            + "\n\n"
        )

    return (
        "You are a precise codebase assistant. Answer the question using ONLY "
        "the repository context below.\n"
        "Rules:\n"
        "- Use only the provided code context. Never invent files, functions, or behavior.\n"
        '- If the context does not directly answer the question, reply exactly: '
        '"Not enough information." Do not guess.\n'
        "- Be concise and exact: give the direct answer in 1-3 short sentences. "
        "Use brief bullets only if listing items. Do not add filler, background, "
        "or unrequested explanation.\n"
        "- Cite only the sources that support the answer, using their labels like [1] or [2].\n\n"
        f"{history_section}"
        f"Context:\n{context}\n\n"
        f"Question:\n{question}\n"
    )


def chunks_to_sources(chunks: list[CodeChunk]) -> list[Source]:
    """Convert chunks to source references for the API response."""
    return [
        Source(
            path=chunk.path,
            start_line=chunk.start_line,
            end_line=chunk.end_line,
        )
        for chunk in chunks
    ]
