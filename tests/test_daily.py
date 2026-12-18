import unittest
from contextlib import redirect_stdout
from io import StringIO
from unittest.mock import Mock, patch

from google.genai import types

from src.articles import Part
from src.daily import sync

STORE = "fileSearchStores/example"


def part(aid, char):
    return Part("example.md", aid, "https://example.org", f"kepler-{aid}-{char * 20}.md", char)


def doc(p, state="STATE_ACTIVE"):
    return types.Document(display_name=p.name, state=state,
                          name=f"{STORE}/documents/{p.article_id}-{p.text}")


class DailyTests(unittest.TestCase):
    def setUp(self):
        self.client = Mock()
        self.docs = self.client.file_search_stores.documents
        self.old, self.replacement = part("10", "a"), part("10", "b")
        self.same, self.extra = part("20", "c"), part("30", "d")
        self.wanted = [self.replacement, self.same, self.extra]
        foreign = types.Document(display_name="notes.md", state="STATE_ACTIVE")
        self.docs.list.return_value = [doc(self.old), doc(self.same), doc(part("50", "f")), foreign]
        output = redirect_stdout(StringIO())
        output.__enter__()
        self.addCleanup(output.__exit__, None, None, None)

    @patch("src.daily.upload_part")
    def test_delta_respects_ownership_and_uploads_first(self, upload):
        events = []
        upload.side_effect = lambda *args: events.append("upload")
        self.docs.delete.side_effect = lambda **kw: events.append("retire")
        result = sync(self.client, STORE, self.wanted)
        self.assertEqual([result[k] for k in ("added", "updated", "skipped")], [1, 1, 1])
        self.assertEqual(events, ["upload", "upload", "retire"])
        self.docs.delete.assert_called_once_with(name=doc(self.old).name, config={"force": True})

    @patch("src.daily.upload_part")
    def test_second_container_skips_every_active_part(self, upload):
        self.docs.list.return_value = [doc(p) for p in self.wanted]
        result = sync(self.client, STORE, self.wanted)
        self.assertEqual(result["skipped"], 3)
        upload.assert_not_called()
        self.docs.delete.assert_not_called()

    @patch("src.daily.upload_part")
    def test_dry_run_has_no_mutations(self, upload):
        result = sync(self.client, STORE, self.wanted, dry_run=True)
        self.assertEqual(result["planned_uploads"], 2)
        self.assertEqual(result["uploaded"], 0)
        upload.assert_not_called()
        self.docs.delete.assert_not_called()

    @patch("src.daily.upload_part", side_effect=[None, TimeoutError()])
    def test_failed_upload_prevents_cleanup(self, upload):
        with self.assertRaises(TimeoutError):
            sync(self.client, STORE, self.wanted)
        self.docs.delete.assert_not_called()

    @patch("src.daily.upload_part")
    def test_retry_after_cleanup_failure(self, upload):
        self.docs.list.return_value = [doc(self.old), doc(self.replacement)]
        result = sync(self.client, STORE, [self.replacement])
        self.assertEqual(result["retired"], 1)
        upload.assert_not_called()

    @patch("src.daily.upload_part")
    def test_failed_document_is_replaced(self, upload):
        self.docs.list.return_value = [doc(self.same, "STATE_FAILED")]
        result = sync(self.client, STORE, [self.same])
        self.assertEqual(result["uploaded"], 1)
        self.assertEqual(result["retired"], 1)

    @patch("src.daily.wait_for_active")
    @patch("src.daily.upload_part")
    def test_pending_document_waits_without_duplicate_upload(self, upload, wait):
        self.docs.list.return_value = [doc(self.same, "STATE_PENDING")]
        sync(self.client, STORE, [self.same])
        wait.assert_called_once()
        upload.assert_not_called()
