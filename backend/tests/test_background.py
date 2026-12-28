import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app


class FakeGenerator:
    def generate(self, prompt: str) -> str:
        return "Background answer [1]."


class BackgroundIndexingTest(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = Path(tempfile.mkdtemp(prefix="codebase-assistant-bg-"))
        self.repo_dir = self.temp_dir / "repo"
        self.repo_dir.mkdir()
        (self.repo_dir / "health.py").write_text(
            '@router.get("/health")\ndef health_check():\n    return "Ok"\n',
            encoding="utf-8",
        )
        self.settings = Settings(
            database_url=f"sqlite:///{self.temp_dir / 'test.db'}",
            embedding_dim=64,
            use_celery=True,
        )
        self.app = create_app(
            generator=FakeGenerator(),
            settings=self.settings,
        )
        self.client = TestClient(self.app)
        registered = self.client.post(
            "/auth/register",
            json={
                "email": "bg@example.com",
                "name": "Background Tester",
                "password": "password123",
            },
        )
        self.assertEqual(registered.status_code, 201)
        self.client.headers.update(
            {"Authorization": f"Bearer {registered.json()['token']}"}
        )

    def tearDown(self) -> None:
        self.client.close()
        engine = getattr(self.app.state, "engine", None)
        if engine is not None:
            engine.dispose()
        shutil.rmtree(self.temp_dir, ignore_errors=True)

    def test_create_repository_enqueues_task_and_returns_pending(self) -> None:
        with patch(
            "app.workers.tasks.index_repository_task.delay"
        ) as delay_mock:
            response = self.client.post(
                "/repositories",
                json={"local_path": str(self.repo_dir)},
            )

        self.assertEqual(response.status_code, 201)
        body = response.json()
        self.assertEqual(body["status"], "pending")
        delay_mock.assert_called_once_with(body["id"])

        not_ready = self.client.post(
            "/chat",
            json={"repository_id": body["id"], "question": "where is health?"},
        )
        self.assertEqual(not_ready.status_code, 409)

        record = self.app.state.repository_service.index_repository(body["id"])
        self.assertEqual(record.status, "ready")

        answer = self.client.post(
            "/chat",
            json={"repository_id": body["id"], "question": "where is health?"},
        )
        self.assertEqual(answer.status_code, 200)
        self.assertEqual(answer.json()["answer"], "Background answer [1].")

    def test_enqueue_failure_returns_503_and_removes_repository(self) -> None:
        with patch(
            "app.workers.tasks.index_repository_task.delay",
            side_effect=RuntimeError("redis down"),
        ):
            response = self.client.post(
                "/repositories",
                json={"local_path": str(self.repo_dir)},
            )

        self.assertEqual(response.status_code, 503)
        self.assertEqual(self.client.get("/repositories").json(), [])


if __name__ == "__main__":
    unittest.main()
