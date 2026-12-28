import shutil
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

from app.services.github_service import (
    RepositoryCloneError,
    clone_github_repository,
)


class GithubServiceTest(unittest.TestCase):
    def test_rejects_non_github_url(self) -> None:
        with self.assertRaises(RepositoryCloneError):
            clone_github_repository("https://example.com/owner/repo")

    def test_rejects_url_without_repo_name(self) -> None:
        with self.assertRaises(RepositoryCloneError):
            clone_github_repository("https://github.com/owner")

    def test_downloads_and_extracts_github_archive(self) -> None:
        def fake_download(url: str, destination: Path) -> None:
            self.assertEqual(
                url, "https://github.com/example/repo/archive/HEAD.zip"
            )
            with zipfile.ZipFile(destination, "w") as archive:
                archive.writestr("repo-abc123/hello.py", "print('hi')\n")
                archive.writestr("repo-abc123/pkg/mod.py", "x = 1\n")

        with patch(
            "app.services.github_service._download_archive",
            side_effect=fake_download,
        ):
            target = clone_github_repository(
                "https://github.com/example/repo.git"
            )
        try:
            self.assertEqual(target.name, "repo")
            self.assertEqual(
                (target / "hello.py").read_text(), "print('hi')\n"
            )
            self.assertEqual((target / "pkg" / "mod.py").read_text(), "x = 1\n")
        finally:
            shutil.rmtree(target.parent, ignore_errors=True)

    def test_download_failure_raises_clear_error_and_cleans_up(self) -> None:
        parent = Path(tempfile.mkdtemp(prefix="clone-test-"))
        with patch(
            "app.services.github_service.tempfile.mkdtemp",
            return_value=str(parent),
        ), patch(
            "app.services.github_service._download_archive",
            side_effect=RepositoryCloneError(
                "Could not clone repository: repository not found"
            ),
        ):
            with self.assertRaises(RepositoryCloneError) as ctx:
                clone_github_repository("https://github.com/example/missing")
        self.assertIn("repository not found", str(ctx.exception))
        self.assertFalse(parent.exists())

    def test_rejects_unsafe_archive_path(self) -> None:
        def fake_download(url: str, destination: Path) -> None:
            with zipfile.ZipFile(destination, "w") as archive:
                archive.writestr("../evil.py", "bad\n")

        parent = Path(tempfile.mkdtemp(prefix="clone-test-"))
        with patch(
            "app.services.github_service.tempfile.mkdtemp",
            return_value=str(parent),
        ), patch(
            "app.services.github_service._download_archive",
            side_effect=fake_download,
        ):
            with self.assertRaises(RepositoryCloneError) as ctx:
                clone_github_repository("https://github.com/example/repo")
        self.assertIn("unsafe archive path", str(ctx.exception))
        self.assertFalse(parent.exists())


if __name__ == "__main__":
    unittest.main()
