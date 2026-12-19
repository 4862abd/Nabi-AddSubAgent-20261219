import os
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from fastapi.testclient import TestClient

from app.core.config import RagSettings
from app.main import app
from app.rag.pdf_parser import ParsedPolicyPdf, PdfSection


class RagChunkSizeTests(TestCase):
    def setUp(self):
        directory = self.enterContext(TemporaryDirectory())
        self.env = Path(directory) / ".env"
        self.enterContext(patch.dict(RagSettings.model_config, env_file=self.env))
        self.enterContext(patch.dict(os.environ))
        os.environ.pop("RAG_CHUNK_SIZE", None)
        self.client = self.enterContext(TestClient(app))
        self.parse = self.enterContext(patch("app.rag.indexer.parse_policy_pdf"))
        self.embed = self.enterContext(patch("app.rag.indexer.embed_texts"))
        self.chroma = self.enterContext(patch("app.rag.indexer.chromadb.PersistentClient"))

    def upload(self, text):
        self.parse.return_value = ParsedPolicyPdf("규정", text, (PdfSection("1페이지", text),), 1)
        return self.client.post(
            "/api/policies/documents",
            data={"session_id": "test"},
            files={"file": ("policy.pdf", b"%PDF-test", "application/pdf")},
        )

    def test_default_limit_when_unset(self):
        response = self.upload("가" * 121)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["chunk_count"], 2)
        self.embed.assert_called_once_with(["가" * 120, "가"])

    def test_each_upload_reads_dotenv_in_characters(self):
        for size, chunks in [(3, ["가나다", "라마"]), (5, ["가나다라마"])]:
            with self.subTest(size=size):
                self.env.write_text(f"RAG_CHUNK_SIZE={size}\n", encoding="utf-8")
                response = self.upload("가나다라마")
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response.json()["chunk_count"], len(chunks))
                self.embed.assert_called_with(chunks)
                collection = self.chroma.return_value.create_collection.return_value
                self.assertEqual(collection.add.call_args.kwargs["documents"], chunks)

    def test_invalid_limit_stops_before_embedding_or_index_replacement(self):
        for value in ("", "0", "-1", "abc", "1.5"):
            with self.subTest(value=value):
                self.env.write_text(f"RAG_CHUNK_SIZE={value}\n", encoding="utf-8")
                response = self.upload("규정")
                self.assertEqual(response.status_code, 422)
                self.assertIn("RAG_CHUNK_SIZE", response.json()["detail"])
        self.embed.assert_not_called()
        self.chroma.assert_not_called()
