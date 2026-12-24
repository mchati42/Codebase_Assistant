import argparse
from pathlib import Path

from app.rag.chunker import CodeChunk, chunk_file
from app.rag.context import build_context, build_prompt, chunks_to_sources
from app.rag.generator import Generator, QwenGenerator
from app.rag.loader import iter_source_files
from app.rag.retriever import BM25Retriever


class FakeGenerator:
    def generate(self, prompt: str) -> str:
        return "Fake answer. See source [1]."


def collect_chunks(root: Path, chunk_size: int = 500) -> list[CodeChunk]:
    chunks: list[CodeChunk] = []
    for rel_path in iter_source_files(root):
        chunks.extend(chunk_file(rel_path, root, chunk_size=chunk_size))
    return chunks


def main() -> None:
    parser = argparse.ArgumentParser(description="Ask a question about a codebase.")
    parser.add_argument("question", nargs="?", default="where is the health endpoint?")
    parser.add_argument("--root", type=Path, default=Path("."))
    parser.add_argument("--k", type=int, default=5)
    parser.add_argument("--chunk-size", type=int, default=500)
    parser.add_argument("--fake", action="store_true", help="Skip loading Qwen.")
    args = parser.parse_args()

    chunks = collect_chunks(args.root, args.chunk_size)
    retriever = BM25Retriever()
    retriever.add_chunks(chunks)
    results = retriever.search(args.question, k=args.k)

    top_chunks = [chunk for chunk, _score in results]
    context = build_context(top_chunks)
    prompt = build_prompt(args.question, context)

    generator: Generator
    if args.fake:
        generator = FakeGenerator()
    else:
        generator = QwenGenerator()

    answer = generator.generate(prompt)
    sources = chunks_to_sources(top_chunks)

    print("Question:", args.question)
    print("\nAnswer:\n" + answer)
    print("\nSources:")
    for index, source in enumerate(sources, start=1):
        print(f"[{index}] {source.path}:{source.start_line}-{source.end_line}")


if __name__ == "__main__":
    main()
