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


def build_prompt(question: str, context: str) -> str:
    """Build the final prompt with rules, context, and question."""
    return (
        "You are a code assistant. Answer the question using only the context below.\n"
        "Rules:\n"
        "- Use only the provided code context.\n"
        '- If the answer is not in the context, say "Not enough information."\n'
        "- Cite sources with their labels like [1], [2].\n"
        "- Keep the answer short and clear.\n\n"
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
