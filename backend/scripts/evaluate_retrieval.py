import argparse
import json
from pathlib import Path

from app.rag.chunker import CodeChunk, chunk_file
from app.rag.embeddings import build_embedder
from app.rag.evaluation import evaluate_retrievers
from app.rag.loader import iter_source_files
from app.rag.vector_store import InMemoryVectorStore


def collect_chunks(root: Path, chunk_size: int = 500) -> list[CodeChunk]:
    chunks: list[CodeChunk] = []
    for rel_path in iter_source_files(root):
        chunks.extend(chunk_file(rel_path, root, chunk_size=chunk_size))
    return chunks


def main() -> None:
    parser = argparse.ArgumentParser(description="Evaluate retrieval modes.")
    parser.add_argument(
        "--root",
        type=Path,
        default=Path(__file__).resolve().parents[1],
    )
    parser.add_argument(
        "--dataset",
        type=Path,
        default=Path(__file__).resolve().parents[1]
        / "evaluation"
        / "questions.json",
    )
    parser.add_argument("--k", type=int, default=5)
    parser.add_argument("--provider", default="hashing")
    parser.add_argument("--dimension", type=int, default=384)
    parser.add_argument("--output", type=Path, default=None)
    args = parser.parse_args()

    dataset = json.loads(args.dataset.read_text(encoding="utf-8"))
    chunks = collect_chunks(args.root)
    embedder = build_embedder(args.provider, dimension=args.dimension)
    store = InMemoryVectorStore()

    metrics = evaluate_retrievers(
        chunks=chunks,
        dataset=dataset,
        embedder=embedder,
        vector_store=store,
        k=args.k,
    )

    print(f"Repository: {args.root}")
    print(f"Chunks indexed: {len(chunks)} | Queries: {len(dataset)} | k={args.k}")
    for result in metrics:
        print(
            f"{result.mode:15s} Recall@{args.k}={result.recall_at_k:.3f} "
            f"MRR={result.mrr:.3f}"
        )

    if args.output:
        payload = {
            "root": str(args.root),
            "chunks": len(chunks),
            "k": args.k,
            "metrics": [
                {
                    "mode": m.mode,
                    "recall_at_k": m.recall_at_k,
                    "mrr": m.mrr,
                    "queries": m.queries,
                }
                for m in metrics
            ],
        }
        args.output.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        print(f"Saved results to {args.output}")


if __name__ == "__main__":
    main()
