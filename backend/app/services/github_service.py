from pathlib import Path
from urllib.parse import urlparse

import shutil
import subprocess
import tempfile

GITHUB_HOSTS = {"github.com", "www.github.com"}
CLONE_TIMEOUT_SECONDS = 120


class RepositoryCloneError(Exception):
    """Raised when a GitHub repository cannot be cloned."""


def validate_github_url(url: str) -> str:
    """Validate that a URL points to a GitHub repository."""
    parsed = urlparse(url)
    if parsed.scheme not in {"http", "https"}:
        raise RepositoryCloneError("Only http(s) GitHub URLs are supported")

    if parsed.netloc.lower() not in GITHUB_HOSTS:
        raise RepositoryCloneError("Only GitHub repository URLs are supported")

    repo_parts = [part for part in parsed.path.split("/") if part]
    if len(repo_parts) < 2:
        raise RepositoryCloneError(
            "GitHub URL must include an owner and repository name"
        )

    return url


def clone_github_repository(url: str) -> Path:
    """Clone a public GitHub repository into a temporary directory.

    Returns the path of the cloned repository. The parent temporary directory
    is owned by the caller and can be removed after indexing/deletion.
    """
    validate_github_url(url)

    temp_dir = Path(tempfile.mkdtemp(prefix="codebase-assistant-"))
    target = temp_dir / "repo"

    try:
        subprocess.run(
            ["git", "clone", "--depth", "1", url, str(target)],
            check=True,
            capture_output=True,
            text=True,
            timeout=CLONE_TIMEOUT_SECONDS,
        )
    except FileNotFoundError as exc:
        shutil.rmtree(temp_dir, ignore_errors=True)
        raise RepositoryCloneError("git is not installed or not on PATH") from exc
    except subprocess.TimeoutExpired as exc:
        shutil.rmtree(temp_dir, ignore_errors=True)
        raise RepositoryCloneError(
            f"Timed out cloning repository after {CLONE_TIMEOUT_SECONDS} seconds"
        ) from exc
    except subprocess.CalledProcessError as exc:
        shutil.rmtree(temp_dir, ignore_errors=True)
        detail = (exc.stderr or "").strip().splitlines()
        reason = detail[-1] if detail else "unknown git error"
        raise RepositoryCloneError(f"Could not clone repository: {reason}") from exc

    return target
