from pathlib import Path

from langchain_text_splitters import (
    PythonCodeTextSplitter,
    RecursiveCharacterTextSplitter,
    TextSplitter,
)
from pydantic import BaseModel

LANGUAGE_BY_EXTENSION = {
    ".py": "python",
    ".js": "javascript",
    ".jsx": "javascript",
    ".ts": "typescript",
    ".tsx": "typescript",
    ".java": "java",
    ".go": "go",
    ".rs": "rust",
    ".c": "c",
    ".h": "c",
    ".cpp": "cpp",
    ".hpp": "cpp",
}


class CodeChunk(BaseModel):
    path: str
    language: str
    start_line: int
    end_line: int
    text: str


def language_for_path(path: Path) -> str:
    return LANGUAGE_BY_EXTENSION.get(path.suffix.lower(), "text")


def _make_splitter(language: str, chunk_size: int) -> TextSplitter:
    if language == "python":
        return PythonCodeTextSplitter(
            chunk_size=chunk_size,
            chunk_overlap=0,
            strip_whitespace=False,
        )

    return RecursiveCharacterTextSplitter(
        chunk_size=chunk_size,
        chunk_overlap=0,
        strip_whitespace=False,
    )


def _split_with_positions(
    text: str,
    splitter: TextSplitter,
) -> list[tuple[str, int, int]]:
    """Split text and return (chunk, start_char, end_char) for each chunk."""
    result: list[tuple[str, int, int]] = []
    search_from = 0

    for chunk in splitter.split_text(text):
        if not chunk:
            continue

        start = text.find(chunk, search_from)
        if start == -1:
            raise ValueError("Could not find chunk in original text")

        end = start + len(chunk)
        result.append((chunk, start, end))
        search_from = end

    return result


def _line_at(text: str, char_index: int) -> int:
    """Return the 1-based line number for a character index."""
    return text.count("\n", 0, char_index) + 1


def _content_bounds(chunk: str, start: int) -> tuple[int, int] | None:
    """Find first and last real characters, ignoring edge newlines."""
    left = 0
    while left < len(chunk) and chunk[left] in "\r\n":
        left += 1

    right = len(chunk) - 1
    while right >= left and chunk[right] in "\r\n":
        right -= 1

    if left > right:
        return None

    return start + left, start + right


def chunk_code(
    text: str,
    path: str,
    language: str,
    chunk_size: int = 2000,
) -> list[CodeChunk]:
    """Split source code text into chunks with path and line metadata."""
    if not text.strip():
        return []

    splitter = _make_splitter(language, chunk_size)
    parts = _split_with_positions(text, splitter)

    chunks: list[CodeChunk] = []
    for chunk_text, start, _end in parts:
        bounds = _content_bounds(chunk_text, start)
        if bounds is None:
            continue

        content_start, content_end = bounds
        chunks.append(
            CodeChunk(
                path=path,
                language=language,
                start_line=_line_at(text, content_start),
                end_line=_line_at(text, content_end),
                text=chunk_text,
            )
        )

    return chunks


def chunk_file(
    file_path: Path,
    root: Path,
    chunk_size: int = 2000,
) -> list[CodeChunk]:
    """Read a source file and return its chunks with relative path metadata."""
    root = Path(root).resolve()
    file_path = Path(file_path)
    if not file_path.is_absolute():
        file_path = root / file_path
    file_path = file_path.resolve()

    rel_path = file_path.relative_to(root).as_posix()
    language = language_for_path(file_path)
    text = file_path.read_text(encoding="utf-8", errors="ignore")

    return chunk_code(
        text=text,
        path=rel_path,
        language=language,
        chunk_size=chunk_size,
    )
