import shutil
import tempfile
import unittest
from pathlib import Path

from sqlalchemy import func, select

from app.database.connection import create_session_factory, init_db
from app.database.models import CodeChunkRecord, Message
from app.rag.embeddings import HashingEmbedder
from app.rag.vector_store import InMemoryVectorStore
from app.services.repository_service import (
    RepositoryNotReadyError,
    RepositoryService,
)


class FakeGenerator:
    def generate(self, prompt: str) -> str:
        return "Answer with source [1]."


def write_file(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


class PersistenceTest(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = Path(tempfile.mkdtemp(prefix="codebase-assistant-db-"))
        self.repo_dir = self.temp_dir / "repo"
        write_file(
            self.repo_dir / "health.py",
            '@router.get("/health")\ndef health_check():\n    return "Ok"\n',
        )
        self.database_url = f"sqlite:///{self.temp_dir / 'test.db'}"
        self.engine, self.session_factory = create_session_factory(
            self.database_url
        )
        init_db(self.engine)

    def tearDown(self) -> None:
        self.engine.dispose()
        shutil.rmtree(self.temp_dir, ignore_errors=True)

    def make_service(self) -> RepositoryService:
        return RepositoryService(
            session_factory=self.session_factory,
            embedder=HashingEmbedder(dimension=64),
            vector_store=InMemoryVectorStore(),
            generator=FakeGenerator(),
        )

    def test_index_and_chat_survive_service_restart(self) -> None:
        service = self.make_service()
        created = service.create_repository(local_path=str(self.repo_dir))
        self.assertEqual(created.status, "ready")

        first_answer = service.ask(created.id, "where is the health endpoint?")
        self.assertEqual(len(first_answer.sources), 1)

        # Simulate a restart: new engine/session/service using the same DB.
        self.engine.dispose()
        engine, session_factory = create_session_factory(self.database_url)
        self.engine = engine
        restarted = RepositoryService(
            session_factory=session_factory,
            embedder=HashingEmbedder(dimension=64),
            vector_store=InMemoryVectorStore(),
            generator=FakeGenerator(),
        )

        repositories = restarted.list_repositories()
        self.assertEqual(len(repositories), 1)
        self.assertEqual(repositories[0].status, "ready")

        answer = restarted.ask(
            created.id,
            "where is the health endpoint?",
            conversation_id=first_answer.conversation_id,
        )
        self.assertEqual(answer.sources[0].path, "health.py")

        conversation = restarted.get_conversation(first_answer.conversation_id)
        self.assertEqual(len(conversation.messages), 4)

    def test_deferred_repository_is_pending_until_indexed(self) -> None:
        service = self.make_service()
        pending = service.create_repository(
            local_path=str(self.repo_dir),
            defer=True,
        )
        self.assertEqual(pending.status, "pending")

        with self.assertRaises(RepositoryNotReadyError):
            service.ask(pending.id, "where is health?")

        ready = service.index_repository(pending.id)
        self.assertEqual(ready.status, "ready")
        self.assertEqual(ready.files_count, 1)

    def test_delete_removes_chunks_and_messages(self) -> None:
        service = self.make_service()
        created = service.create_repository(local_path=str(self.repo_dir))
        service.ask(created.id, "where is the health endpoint?")

        with self.session_factory() as session:
            self.assertGreater(
                session.scalar(select(func.count()).select_from(CodeChunkRecord)),
                0,
            )
            self.assertGreater(
                session.scalar(select(func.count()).select_from(Message)),
                0,
            )

        service.delete_repository(created.id)

        with self.session_factory() as session:
            self.assertEqual(
                session.scalar(select(func.count()).select_from(CodeChunkRecord)),
                0,
            )
            self.assertEqual(
                session.scalar(select(func.count()).select_from(Message)),
                0,
            )


if __name__ == "__main__":
    unittest.main()
