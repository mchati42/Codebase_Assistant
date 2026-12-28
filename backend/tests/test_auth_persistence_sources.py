import shutil
import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app


class RecordingGenerator:
    def __init__(self) -> None:
        self.prompts: list[str] = []

    def generate(self, prompt: str) -> str:
        self.prompts.append(prompt)
        return (
            "The health route is declared in app/health.py [1]. "
            "It returns an Ok status so callers can verify the API is up."
        )


def write_file(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def register(client: TestClient, email: str, name: str = "Test User") -> dict:
    response = client.post(
        "/auth/register",
        json={"email": email, "name": name, "password": "password123"},
    )
    if response.status_code != 201:
        raise AssertionError(response.text)
    return response.json()


def auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


class CloudWorkflowTest(unittest.TestCase):
    def setUp(self) -> None:
        self.root = Path(tempfile.mkdtemp(prefix="codebase-assistant-cloud-test-"))
        self.repo_dir = self.root / "sample_repo"
        write_file(
            self.repo_dir / "app" / "health.py",
            "from fastapi import APIRouter\n\n"
            "router = APIRouter()\n\n"
            '@router.get("/health")\n'
            "def health_check():\n"
            '    return {"status": "Ok"}\n',
        )
        write_file(
            self.repo_dir / "app" / "payments.py",
            "def pay_invoice(invoice_id):\n"
            "    return charge(invoice_id)\n",
        )
        self.db_path = self.root / "cloud.db"
        self.settings = Settings(
            database_url=f"sqlite:///{self.db_path}",
            embedding_provider="hashing",
            embedding_dim=64,
            use_celery=False,
            qdrant_url=None,
        )
        self.generator = RecordingGenerator()
        self.app = create_app(generator=self.generator, settings=self.settings)
        self.client = TestClient(self.app)

    def tearDown(self) -> None:
        self.client.close()
        if getattr(self.app.state, "engine", None) is not None:
            self.app.state.engine.dispose()
        shutil.rmtree(self.root, ignore_errors=True)

    def index_repo(self, token: str) -> dict:
        response = self.client.post(
            "/repositories",
            headers=auth(token),
            json={"local_path": str(self.repo_dir)},
        )
        self.assertEqual(response.status_code, 201, response.text)
        return response.json()

    def ask(self, token: str, repo_id: int, question: str, conversation_id: int | None = None):
        payload = {"repository_id": repo_id, "question": question}
        if conversation_id is not None:
            payload["conversation_id"] = conversation_id
        return self.client.post("/chat", headers=auth(token), json=payload)

    def test_auth_register_login_logout_login(self) -> None:
        registered = register(self.client, "alice@example.com", "Alice")
        self.assertEqual(registered["user"]["email"], "alice@example.com")
        self.assertEqual(registered["user"]["name"], "Alice")

        duplicate = self.client.post(
            "/auth/register",
            json={"email": "ALICE@example.com", "name": "Other", "password": "password123"},
        )
        self.assertEqual(duplicate.status_code, 409)

        bad_login = self.client.post(
            "/auth/login",
            json={"email": "alice@example.com", "password": "wrong-password"},
        )
        self.assertEqual(bad_login.status_code, 401)

        logged_out = self.client.post("/auth/logout", headers=auth(registered["token"]))
        self.assertEqual(logged_out.status_code, 204)
        me_after_logout = self.client.get("/auth/me", headers=auth(registered["token"]))
        self.assertEqual(me_after_logout.status_code, 401)

        logged_in = self.client.post(
            "/auth/login",
            json={"email": "alice@example.com", "password": "password123"},
        )
        self.assertEqual(logged_in.status_code, 200)
        me = self.client.get("/auth/me", headers=auth(logged_in.json()["token"]))
        self.assertEqual(me.status_code, 200)
        self.assertEqual(me.json()["name"], "Alice")

        updated = self.client.patch(
            "/auth/me",
            headers=auth(logged_in.json()["token"]),
            json={"name": "Alice Updated"},
        )
        self.assertEqual(updated.status_code, 200)
        self.assertEqual(updated.json()["name"], "Alice Updated")

    def test_requires_authentication_for_protected_routes(self) -> None:
        self.assertEqual(self.client.get("/repositories").status_code, 401)
        self.assertEqual(self.client.get("/conversations/1").status_code, 401)
        self.assertEqual(
            self.client.post("/chat", json={"repository_id": 1, "question": "hi"}).status_code,
            401,
        )

    def test_data_and_conversation_survive_backend_restart(self) -> None:
        alice = register(self.client, "alice@example.com", "Alice")
        token = alice["token"]
        repo = self.index_repo(token)
        first = self.ask(token, repo["id"], "Where is the health route?")
        self.assertEqual(first.status_code, 200, first.text)
        first_body = first.json()
        conversation_id = first_body["conversation_id"]

        second = self.ask(
            token,
            repo["id"],
            "Which file returns an Ok status?",
            conversation_id=conversation_id,
        )
        self.assertEqual(second.status_code, 200, second.text)
        self.assertEqual(second.json()["conversation_id"], conversation_id)
        # Follow-up prompts include recent conversation history.
        self.assertIn("Conversation so far", self.generator.prompts[-1])
        self.assertIn("Where is the health route?", self.generator.prompts[-1])

        # Simulate a Render restart: new app/engine, same persistent database.
        self.client.close()
        self.app.state.engine.dispose()
        self.generator = RecordingGenerator()
        self.app = create_app(generator=self.generator, settings=self.settings)
        self.client = TestClient(self.app)

        repos = self.client.get("/repositories", headers=auth(token))
        self.assertEqual(repos.status_code, 200)
        self.assertEqual(len(repos.json()), 1)
        self.assertEqual(repos.json()[0]["status"], "ready")

        conversations = self.client.get(
            f"/repositories/{repo['id']}/conversations",
            headers=auth(token),
        )
        self.assertEqual(conversations.status_code, 200)
        self.assertEqual(len(conversations.json()), 1)
        self.assertEqual(len(conversations.json()[0]["messages"]), 4)

        loaded = self.client.get(
            f"/conversations/{conversation_id}",
            headers=auth(token),
        )
        self.assertEqual(loaded.status_code, 200)
        messages = loaded.json()["messages"]
        self.assertEqual([m["role"] for m in messages], ["user", "assistant"] * 2)
        self.assertGreaterEqual(len(messages[1]["sources"]), 1)

        continued = self.ask(
            token,
            repo["id"],
            "Explain the health check return value again.",
            conversation_id=conversation_id,
        )
        self.assertEqual(continued.status_code, 200)
        reloaded = self.client.get(
            f"/conversations/{conversation_id}",
            headers=auth(token),
        ).json()
        self.assertEqual(len(reloaded["messages"]), 6)

    def test_user_isolation_for_repositories_conversations_and_sources(self) -> None:
        alice = register(self.client, "alice@example.com", "Alice")
        bob = register(self.client, "bob@example.com", "Bob")
        alice_token, bob_token = alice["token"], bob["token"]

        repo = self.index_repo(alice_token)
        first = self.ask(alice_token, repo["id"], "Where is the health route?").json()
        conversation_id = first["conversation_id"]
        source = first["sources"][0]

        self.assertEqual(self.client.get("/repositories", headers=auth(bob_token)).json(), [])
        self.assertEqual(
            self.client.get(f"/repositories/{repo['id']}", headers=auth(bob_token)).status_code,
            404,
        )
        self.assertEqual(
            self.client.delete(f"/repositories/{repo['id']}", headers=auth(bob_token)).status_code,
            404,
        )
        self.assertEqual(
            self.client.get(
                f"/repositories/{repo['id']}/conversations", headers=auth(bob_token)
            ).status_code,
            404,
        )
        self.assertEqual(
            self.client.get(f"/conversations/{conversation_id}", headers=auth(bob_token)).status_code,
            404,
        )
        self.assertEqual(
            self.client.delete(
                f"/conversations/{conversation_id}", headers=auth(bob_token)
            ).status_code,
            404,
        )
        self.assertEqual(self.ask(bob_token, repo["id"], "Where is health?").status_code, 404)
        before_bob = len(self.generator.prompts)
        cross_conversation = self.ask(
            bob_token,
            repo["id"],
            "Tell me about health",
            conversation_id=conversation_id,
        )
        self.assertEqual(cross_conversation.status_code, 404)
        self.assertEqual(len(self.generator.prompts), before_bob)

        source_response = self.client.get(
            f"/repositories/{repo['id']}/source",
            headers=auth(bob_token),
            params={
                "path": source["path"],
                "start_line": source["start_line"],
                "end_line": source["end_line"],
            },
        )
        self.assertEqual(source_response.status_code, 404)

        # Alice still owns and can read everything.
        self.assertEqual(len(self.client.get("/repositories", headers=auth(alice_token)).json()), 1)
        self.assertEqual(
            self.client.get(f"/conversations/{conversation_id}", headers=auth(alice_token)).status_code,
            200,
        )

    def test_source_viewer_returns_saved_code_and_highlights_lines(self) -> None:
        alice = register(self.client, "alice@example.com", "Alice")
        token = alice["token"]
        repo = self.index_repo(token)
        chat = self.ask(token, repo["id"], "Where is the health route?").json()
        source = chat["sources"][0]
        self.assertEqual(source["path"], "app/health.py")

        response = self.client.get(
            f"/repositories/{repo['id']}/source",
            headers=auth(token),
            params={
                "path": source["path"],
                "start_line": source["start_line"],
                "end_line": source["end_line"],
            },
        )
        self.assertEqual(response.status_code, 200, response.text)
        body = response.json()
        self.assertEqual(body["path"], "app/health.py")
        self.assertEqual(body["repository_id"], repo["id"])
        self.assertGreaterEqual(len(body["chunks"]), 1)
        joined = "\n".join(chunk["text"] for chunk in body["chunks"])
        self.assertIn("def health_check", joined)
        self.assertTrue(any(chunk["highlighted"] for chunk in body["chunks"]))
        self.assertGreaterEqual(
            min(chunk["start_line"] for chunk in body["chunks"]),
            1,
        )

        missing_path = self.client.get(
            f"/repositories/{repo['id']}/source",
            headers=auth(token),
            params={"path": "../secret.py", "start_line": 1, "end_line": 2},
        )
        self.assertEqual(missing_path.status_code, 404)

        invalid_range = self.client.get(
            f"/repositories/{repo['id']}/source",
            headers=auth(token),
            params={"path": "app/health.py", "start_line": 5, "end_line": 2},
        )
        self.assertEqual(invalid_range.status_code, 404)

    def test_delete_conversation_removes_messages_and_can_create_new_one(self) -> None:
        alice = register(self.client, "alice@example.com", "Alice")
        token = alice["token"]
        repo = self.index_repo(token)
        first = self.ask(token, repo["id"], "Where is the health route?").json()

        deleted = self.client.delete(
            f"/conversations/{first['conversation_id']}",
            headers=auth(token),
        )
        self.assertEqual(deleted.status_code, 204)
        self.assertEqual(
            self.client.get(
                f"/conversations/{first['conversation_id']}", headers=auth(token)
            ).status_code,
            404,
        )
        listed = self.client.get(
            f"/repositories/{repo['id']}/conversations", headers=auth(token)
        ).json()
        self.assertEqual(listed, [])

        new_chat = self.ask(token, repo["id"], "Where is invoice payment?")
        self.assertEqual(new_chat.status_code, 200)
        self.assertGreaterEqual(new_chat.json()["conversation_id"], 1)
        self.assertEqual(
            len(
                self.client.get(
                    f"/repositories/{repo['id']}/conversations", headers=auth(token)
                ).json()
            ),
            1,
        )

    def test_local_paths_can_be_disabled_for_public_deployment(self) -> None:
        settings = Settings(
            database_url=f"sqlite:///{self.root / 'cloud-disabled.db'}",
            embedding_provider="hashing",
            embedding_dim=64,
            allow_local_repositories=False,
        )
        app = create_app(generator=RecordingGenerator(), settings=settings)
        client = TestClient(app)
        try:
            registered = register(client, "alice@example.com", "Alice")
            response = client.post(
                "/repositories",
                headers=auth(registered["token"]),
                json={"local_path": str(self.repo_dir)},
            )
            self.assertEqual(response.status_code, 403)
            self.assertIn("disabled", response.json()["detail"])
        finally:
            client.close()
            app.state.engine.dispose()

    def test_repository_size_limits_are_enforced(self) -> None:
        settings = Settings(
            database_url=f"sqlite:///{self.root / 'limits.db'}",
            embedding_provider="hashing",
            embedding_dim=64,
            max_repository_files=1,
        )
        app = create_app(generator=RecordingGenerator(), settings=settings)
        client = TestClient(app)
        try:
            registered = register(client, "alice@example.com", "Alice")
            response = client.post(
                "/repositories",
                headers=auth(registered["token"]),
                json={"local_path": str(self.repo_dir)},
            )
            self.assertEqual(response.status_code, 400)
            self.assertIn("too many source files", response.json()["detail"])
        finally:
            client.close()
            app.state.engine.dispose()


if __name__ == "__main__":
    unittest.main()
