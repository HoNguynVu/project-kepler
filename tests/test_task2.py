"""No credentials or network access required."""
import io
import unittest
from contextlib import redirect_stdout
from unittest.mock import Mock

from google.genai import types

from src.articles import LIMIT, YOUTUBE, blocks, load_parts
from src.kepler import QUESTION, ask, upload


class Task2Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.parts = load_parts()
        cls.video = next(p for p in cls.parts if p.article_id == YOUTUBE)

    def test_every_part_contains_source_and_fits(self):
        for p in self.parts:
            self.assertLessEqual(len(p.text.split()), LIMIT)
            self.assertEqual(p.text.splitlines()[2], "Article URL: " + p.url)

    def test_fenced_code_is_preserved(self):
        example = "```python\nprint(1)\n\nprint(2)\n```"
        self.assertEqual(list(blocks(example)), [example])

    def test_skip_existing(self):
        client = Mock()
        stores = client.file_search_stores
        stores.documents.list.return_value = [
            types.Document(display_name=self.video.name, state="STATE_ACTIVE")]
        with redirect_stdout(io.StringIO()) as out:
            upload(client, "fileSearchStores/example", [self.video])
        self.assertIn("chunks_skipped=1", out.getvalue())
        stores.upload_to_file_search_store.assert_not_called()

    def test_failed_index_is_not_success(self):
        client = Mock()
        stores = client.file_search_stores
        stores.documents.list.return_value = []
        stores.upload_to_file_search_store.return_value = types.UploadToFileSearchStoreOperation(
            done=True, response={"document_name": "fileSearchStores/example/documents/test"})
        stores.documents.get.return_value = types.Document(state="STATE_FAILED")
        with self.assertRaisesRegex(RuntimeError, "Indexing failed"):
            upload(client, "fileSearchStores/example", [self.video])

    def test_ungrounded_answer_rejected_even_with_a_url(self):
        client = Mock()
        response = client.models.generate_content.return_value
        response.candidates = []
        response.text = "Article URL: " + self.video.url
        with redirect_stdout(io.StringIO()), self.assertRaisesRegex(RuntimeError, "Missing File Search"):
            ask(client, "fileSearchStores/example", self.parts, QUESTION)
