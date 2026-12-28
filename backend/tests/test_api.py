import shutil
import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app
from app.rag.embeddings import HashingEmbedder
from app.rag.vector_store import InMemoryVectorStore
from app.services.repository_service import RepositoryService


class FakeGenerator:
    def __init__(self) -> None:
        self.prompts: list[str] = []

    def generate(self, prompt: str) -> str:
        self.prompts.append(prompt)
        return "The health endpoint is defined in app/health.py [1]."


def write_file(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


class ApiTest(unittest.TestCase):
    def setUp(self) -> None:
        self.repo_dir = Path(tempfile.mkdtemp(prefix="codebase-assistant-test-"))
        write_file(
            self.repo_dir / "app" / "health.py",
            '@router.get("/health")\ndef health_check():\n'
            '    return {"status": "Ok"}\n',
        )
        write_file(
            self.repo_dir / "app" / "payments.py",
            "def pay_invoice(invoice_id):\n"
            "    return charge(invoice_id)\n",
        )
        write_file(self.repo_dir / "README.txt", "not source code")

        self.generator = FakeGenerator()
        self.settings = Settings(
            database_url=f"sqlite:///{self.repo_dir / 'test.db'}",
            embedding_provider="hashing",
            embedding_dim=64,
            use_celery=False,
            qdrant_url=None,
        )
        self.app = create_app(generator=self.generator, settings=self.settings)
        self.client = TestClient(self.app)
        registered = self.client.post(
            "/auth/register",
            json={
                "email": "api@example.com",
                "name": "API Tester",
                "password": "password123",
            },
        )
        self.assertEqual(registered.status_code, 201)
        self.auth_headers = {
            "Authorization": f"Bearer {registered.json()['token']}"
        }
        self.client.headers.update(self.auth_headers)

    def tearDown(self) -> None:
        self.client.close()
        if getattr(self.app.state, "engine", None) is not None:
            self.app.state.engine.dispose()
        shutil.rmtree(self.repo_dir, ignore_errors=True)

    def index_repo(self) -> dict:
        response = self.client.post(
            "/repositories",
            json={"local_path": str(self.repo_dir)},
        )
        self.assertEqual(response.status_code, 201)
        return response.json()

    def test_health_and_about(self) -> None:
        self.assertEqual(self.client.get("/health").json(), {"status": "Ok"})
        self.assertEqual(
            self.client.get("/about").json(),
            {"project": "Codebase Assistant"},
        )

    def test_create_repository_indexes_source_files(self) -> None:
        body = self.index_repo()

        self.assertEqual(body["id"], 1)
        self.assertEqual(body["source"], str(self.repo_dir))
        self.assertEqual(body["source_type"], "local")
        self.assertEqual(body["status"], "ready")
        self.assertEqual(body["files_count"], 2)
        self.assertGreater(body["chunks_count"], 0)
        self.assertIsNone(body["error"])

    def test_list_and_get_repositories(self) -> None:
        created = self.index_repo()

        listed = self.client.get("/repositories")
        self.assertEqual(listed.status_code, 200)
        self.assertEqual(listed.json(), [created])

        fetched = self.client.get(f"/repositories/{created['id']}")
        self.assertEqual(fetched.status_code, 200)
        self.assertEqual(fetched.json(), created)

    def test_chat_returns_answer_sources_and_conversation(self) -> None:
        repository = self.index_repo()

        response = self.client.post(
            "/chat",
            json={
                "repository_id": repository["id"],
                "question": "where is the health endpoint?",
            },
        )

        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertIn("health endpoint", body["answer"])
        self.assertGreaterEqual(len(body["sources"]), 1)
        self.assertEqual(body["sources"][0]["path"], "app/health.py")
        self.assertGreaterEqual(body["sources"][0]["start_line"], 1)
        self.assertGreaterEqual(
            body["sources"][0]["end_line"],
            body["sources"][0]["start_line"],
        )
        self.assertEqual(body["conversation_id"], 1)
        self.assertEqual(len(self.generator.prompts), 1)
        self.assertIn("app/health.py", self.generator.prompts[0])

    def test_chat_persists_conversation_and_follow_up(self) -> None:
        repository = self.index_repo()

        first = self.client.post(
            "/chat",
            json={
                "repository_id": repository["id"],
                "question": "where is the health endpoint?",
            },
        ).json()

        second = self.client.post(
            "/chat",
            json={
                "repository_id": repository["id"],
                "question": "where is invoice payment?",
                "conversation_id": first["conversation_id"],
            },
        )
        self.assertEqual(second.status_code, 200)
        self.assertEqual(
            second.json()["conversation_id"],
            first["conversation_id"],
        )

        conversation = self.client.get(
            f"/conversations/{first['conversation_id']}"
        )
        self.assertEqual(conversation.status_code, 200)
        messages = conversation.json()["messages"]
        self.assertEqual(len(messages), 4)
        self.assertEqual(messages[0]["role"], "user")
        self.assertEqual(messages[1]["role"], "assistant")
        self.assertGreaterEqual(len(messages[1]["sources"]), 1)

        conversations = self.client.get(
            f"/repositories/{repository['id']}/conversations"
        )
        self.assertEqual(conversations.status_code, 200)
        self.assertEqual(len(conversations.json()), 1)

    def test_chat_without_matches_refuses(self) -> None:
        repository = self.index_repo()

        response = self.client.post(
            "/chat",
            json={
                "repository_id": repository["id"],
                "question": "quantum banana",
            },
        )

        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(body["answer"], "Not enough information.")
        self.assertEqual(body["sources"], [])
        self.assertEqual(self.generator.prompts, [])

    def test_chat_unknown_repository_returns_404(self) -> None:
        response = self.client.post(
            "/chat",
            json={"repository_id": 999, "question": "where is health?"},
        )
        self.assertEqual(response.status_code, 404)

    def test_chat_unknown_conversation_returns_404(self) -> None:
        repository = self.index_repo()
        response = self.client.post(
            "/chat",
            json={
                "repository_id": repository["id"],
                "question": "where is health?",
                "conversation_id": 999,
            },
        )
        self.assertEqual(response.status_code, 404)

    def test_delete_repository(self) -> None:
        repository = self.index_repo()

        deleted = self.client.delete(f"/repositories/{repository['id']}")
        self.assertEqual(deleted.status_code, 204)
        self.assertEqual(self.client.get("/repositories").json(), [])
        self.assertEqual(
            self.client.delete(f"/repositories/{repository['id']}").status_code,
            404,
        )

    def test_create_repository_with_missing_path_returns_400(self) -> None:
        response = self.client.post(
            "/repositories",
            json={"local_path": str(self.repo_dir / "missing")},
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("does not exist", response.json()["detail"])

    def test_create_repository_without_source_files_returns_400(self) -> None:
        empty_dir = self.repo_dir / "empty"
        empty_dir.mkdir()
        response = self.client.post(
            "/repositories",
            json={"local_path": str(empty_dir)},
        )
        self.assertEqual(response.status_code, 400)

    def test_repository_request_requires_exactly_one_source(self) -> None:
        neither = self.client.post("/repositories", json={})
        self.assertEqual(neither.status_code, 422)

        both = self.client.post(
            "/repositories",
            json={
                "local_path": str(self.repo_dir),
                "github_url": "https://github.com/example/repo",
            },
        )
        self.assertEqual(both.status_code, 422)

    def test_chat_request_validation(self) -> None:
        blank = self.client.post(
            "/chat",
            json={"repository_id": 1, "question": "   "},
        )
        self.assertEqual(blank.status_code, 422)

        missing_question = self.client.post("/chat", json={"repository_id": 1})
        self.assertEqual(missing_question.status_code, 422)

    def test_create_repository_from_github_url_uses_clone(self) -> None:
        checkout = Path(tempfile.mkdtemp(prefix="codebase-assistant-clone-"))
        repo_copy = checkout / "repo"
        shutil.copytree(self.repo_dir, repo_copy)

        def fake_clone(url: str) -> Path:
            self.assertEqual(url, "https://github.com/example/repo")
            return repo_copy

        engine = self.app.state.engine
        from app.database.connection import create_session_factory

        _engine, session_factory = create_session_factory(
            self.settings.database_url
        )
        self.app.state.repository_service = RepositoryService(
            session_factory=session_factory,
            embedder=HashingEmbedder(dimension=64),
            vector_store=InMemoryVectorStore(),
            generator=self.generator,
            clone_repository=fake_clone,
        )
        try:
            response = self.client.post(
                "/repositories",
                json={"github_url": "https://github.com/example/repo"},
            )
            self.assertEqual(response.status_code, 201)
            self.assertEqual(
                response.json()["source"],
                "https://github.com/example/repo",
            )
            self.assertEqual(response.json()["source_type"], "github")
            self.assertTrue(response.json()["status"] == "ready")

            repository_id = response.json()["id"]
            deleted = self.client.delete(f"/repositories/{repository_id}")
            self.assertEqual(deleted.status_code, 204)
            self.assertFalse(checkout.exists())
        finally:
            shutil.rmtree(checkout, ignore_errors=True)
            if engine is not None:
                engine.dispose()


if __name__ == "__main__":
    unittest.main()
