from pathlib import Path
from typing import Iterator

IGNORED_DIRS = {
    ".git",
    "node_modules",
    "venv",
    ".venv",
    "__pycache__",
    "dist",
    "build",
}

ALLOWED_EXTENSIONS = {
    ".py",
    ".js",
    ".jsx",
    ".ts",
    ".tsx",
    ".java",
    ".go",
    ".rs",
    ".c",
    ".h",
    ".cpp",
    ".hpp",
}


def iter_source_files(root: Path) -> Iterator[Path]:
    """Yield source file paths relative to root, skipping ignored directories."""
    root = Path(root).expanduser().resolve()

    if not root.exists():
        raise FileNotFoundError(f"Repository path does not exist: {root}")
    if not root.is_dir():
        raise NotADirectoryError(f"Repository path is not a directory: {root}")

    for path in root.rglob("*"):
        if not path.is_file():
            continue

        rel_path = path.relative_to(root)

        # Skip files that live inside an ignored directory.
        if any(part in IGNORED_DIRS for part in rel_path.parts[:-1]):
            continue

        if path.suffix.lower() not in ALLOWED_EXTENSIONS:
            continue

        yield rel_path
