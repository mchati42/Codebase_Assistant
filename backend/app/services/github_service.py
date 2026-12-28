from pathlib import Path
from urllib.parse import urlparse

import shutil
import tempfile
import zipfile

import httpx

GITHUB_HOSTS = {"github.com", "www.github.com"}
CLONE_TIMEOUT_SECONDS = 120
MAX_ARCHIVE_BYTES = 100 * 1024 * 1024
MAX_EXTRACTED_BYTES = 200 * 1024 * 1024


class RepositoryCloneError(Exception):
    """Raised when a GitHub repository cannot be downloaded."""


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


def _archive_url(url: str) -> str:
    parsed = urlparse(url)
    repo_parts = [part for part in parsed.path.split("/") if part]
    owner = repo_parts[0]
    repo = repo_parts[1]
    if repo.endswith(".git"):
        repo = repo[:-4]
    if not owner or not repo:
        raise RepositoryCloneError(
            "GitHub URL must include an owner and repository name"
        )
    return f"https://github.com/{owner}/{repo}/archive/HEAD.zip"


def _download_archive(url: str, destination: Path) -> None:
    """Download the repository zip archive without requiring the git binary."""
    try:
        with httpx.stream(
            "GET",
            url,
            follow_redirects=True,
            timeout=CLONE_TIMEOUT_SECONDS,
        ) as response:
            if response.status_code == 404:
                raise RepositoryCloneError(
                    "Could not clone repository: repository not found"
                )
            if response.status_code >= 400:
                raise RepositoryCloneError(
                    "Could not clone repository: GitHub returned "
                    f"HTTP {response.status_code}"
                )
            total = 0
            with destination.open("wb") as handle:
                for block in response.iter_bytes():
                    total += len(block)
                    if total > MAX_ARCHIVE_BYTES:
                        raise RepositoryCloneError(
                            "Could not clone repository: archive is too large"
                        )
                    handle.write(block)
    except RepositoryCloneError:
        raise
    except httpx.TimeoutException as exc:
        raise RepositoryCloneError(
            f"Timed out cloning repository after {CLONE_TIMEOUT_SECONDS} seconds"
        ) from exc
    except httpx.HTTPError as exc:
        raise RepositoryCloneError(f"Could not clone repository: {exc}") from exc


def _extract_archive(archive_path: Path, target: Path) -> Path:
    target.mkdir(parents=True, exist_ok=True)
    try:
        with zipfile.ZipFile(archive_path) as archive:
            infos = [info for info in archive.infolist() if info.filename]
            top_levels = {Path(info.filename).parts[0] for info in infos}
            strip_top = len(top_levels) == 1
            total_size = 0
            for info in infos:
                parts = Path(info.filename).parts
                if Path(info.filename).is_absolute() or ".." in parts:
                    raise RepositoryCloneError(
                        "Could not clone repository: unsafe archive path"
                    )
                rel_parts = parts[1:] if strip_top else parts
                if not rel_parts or info.is_dir():
                    continue
                total_size += info.file_size
                if total_size > MAX_EXTRACTED_BYTES:
                    raise RepositoryCloneError(
                        "Could not clone repository: archive is too large"
                    )
                output_path = target.joinpath(*rel_parts)
                output_path.parent.mkdir(parents=True, exist_ok=True)
                with archive.open(info) as source, output_path.open("wb") as output:
                    shutil.copyfileobj(source, output)
    except zipfile.BadZipFile as exc:
        raise RepositoryCloneError(
            "Could not clone repository: invalid archive"
        ) from exc
    return target


def clone_github_repository(url: str) -> Path:
    """Download a public GitHub repository archive into a temporary directory.

    Returns the extracted repository directory. The parent temporary directory
    is owned by the caller and can be removed after indexing/deletion.
    """
    validate_github_url(url)
    archive_url = _archive_url(url)

    temp_dir = Path(tempfile.mkdtemp(prefix="codebase-assistant-"))
    target = temp_dir / "repo"
    archive_path = temp_dir / "archive.zip"

    try:
        _download_archive(archive_url, archive_path)
        root = _extract_archive(archive_path, target)
    except Exception:
        shutil.rmtree(temp_dir, ignore_errors=True)
        raise
    finally:
        try:
            archive_path.unlink(missing_ok=True)
        except OSError:
            pass
    return root
