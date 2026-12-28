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
        blocks.append(
            f"[{index}] {chunk.path}:{chunk.start_line}-{chunk.end_line}\n"
            f"{chunk.text}"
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
        "You are a careful codebase assistant. Answer the question using only "
        "the repository context below.\n"
        "Rules:\n"
        "- Use only the provided code context. Never invent files, functions, or behavior.\n"
        '- If the answer is not in the context, say "Not enough information."\n'
        "- Explain what the relevant code does and why it works that way.\n"
        "- Mention the important functions, classes, routes, or data flow you see.\n"
        "- Write a useful explanation of several short paragraphs or bullet points, "
        "not a one-line answer. Keep it concise but complete.\n"
        "- Cite sources with their labels like [1], [2] after the claims they support.\n\n"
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
