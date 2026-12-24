import argparse
from pathlib import Path

from app.rag.chunker import CodeChunk, chunk_file
from app.rag.loader import iter_source_files
from app.rag.retriever import BM25Retriever


def collect_chunks(root: Path, chunk_size: int = 500) -> list[CodeChunk]:
    chunks: list[CodeChunk] = []
    for rel_path in iter_source_files(root):
        chunks.extend(chunk_file(rel_path, root, chunk_size=chunk_size))
    return chunks


def main() -> None:
    parser = argparse.ArgumentParser(description="Run a simple lexical search demo.")
    parser.add_argument("query", nargs="?", default="where is the health endpoint?")
    parser.add_argument("--root", type=Path, default=Path("."))
    parser.add_argument("--k", type=int, default=5)
    args = parser.parse_args()

    chunks = collect_chunks(args.root)
    retriever = BM25Retriever()
    retriever.add_chunks(chunks)

    results = retriever.search(args.query, k=args.k)
    print(f"Query: {args.query}")
    print(f"Chunks indexed: {len(chunks)}")

    if not results:
        print("No results.")
        return

    for rank, (chunk, score) in enumerate(results, start=1):
        snippet = " ".join(chunk.text.split())[:120]
        print(
            f"{rank}. {chunk.path}:{chunk.start_line}-{chunk.end_line} "
            f"score={score:.3f}"
        )
        print(f"   {snippet}")


if __name__ == "__main__":
    main()
