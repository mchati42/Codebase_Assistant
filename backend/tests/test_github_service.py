import shutil
import subprocess
import tempfile
import unittest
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

    @patch("app.services.github_service.subprocess.run")
    def test_clone_command_uses_url_and_depth(self, run_mock) -> None:
        run_mock.return_value = subprocess.CompletedProcess([], 0, "", "")
        parent = Path(tempfile.mkdtemp(prefix="clone-test-"))
        try:
            with patch(
                "app.services.github_service.tempfile.mkdtemp",
                return_value=str(parent),
            ):
                target = clone_github_repository(
                    "https://github.com/example/repo"
                )
            self.assertEqual(target, parent / "repo")
            args = run_mock.call_args.args[0]
            self.assertEqual(
                args[:4],
                ["git", "clone", "--depth", "1"],
            )
            self.assertEqual(args[4], "https://github.com/example/repo")
        finally:
            shutil.rmtree(parent, ignore_errors=True)

    @patch("app.services.github_service.subprocess.run")
    def test_clone_failure_raises_clear_error(self, run_mock) -> None:
        run_mock.side_effect = subprocess.CalledProcessError(
            128,
            ["git", "clone"],
            stderr="fatal: repository not found",
        )
        with self.assertRaises(RepositoryCloneError) as ctx:
            clone_github_repository("https://github.com/example/missing")
        self.assertIn("repository not found", str(ctx.exception))


if __name__ == "__main__":
    unittest.main()
