"""Network-free checks for article collection and Markdown conversion."""
import io
import json
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock

from src.cleaner import convert
from src.scraper import CONFIG, ENDPOINT, fetch, refresh, select


def article(aid="42", **overrides):
    return dict({
        "id": int(aid), "locale": "en-us", "title": "Example",
        "html_url": f"https://support.optisigns.com/hc/en-us/articles/{aid}-Example",
        "created_at": "2026-01-01T00:00:00Z", "body": "<p>Sample content</p>",
    }, **overrides)


def response(rows, next_page=None):
    result = Mock(status_code=200, headers={"Content-Type": "application/json"})
    result.json.return_value = {"articles": rows, "next_page": next_page}
    return result


class ScraperTests(unittest.TestCase):
    def test_pagination(self):
        session = Mock()
        url = ENDPOINT + "?page=2"
        session.get.side_effect = [response([article()], url), response([article("54")])]
        with redirect_stdout(io.StringIO()):
            self.assertEqual([a["id"] for a in fetch(session)], [42, 54])
        self.assertEqual(session.get.call_args.args[0], url)

    def test_reject_non_json_response(self):
        session = Mock()
        session.get.return_value = Mock(status_code=200, headers={"Content-Type": "text/html"})
        with self.assertRaisesRegex(ValueError, "JSON"):
            list(fetch(session))

    def test_markdown_structure(self):
        row = article(body=(
            '<nav>Menu</nav><h2 id="help">Details</h2><a href="#help">Jump</a>'
            '<a href="../setup">Guide</a><div class="ad">Ad text</div>'
            '<pre><code class="language-python">a = 1\n\n\nprint(a)</code></pre>'
            '<footer>Footer</footer>'))
        text = convert(row)
        self.assertTrue(text.startswith("# Example\n\nArticle URL: " + row["html_url"]))
        for value in ["## Details", "[Guide](../setup)", "[Jump](#help)", '<a id="help"></a>',
                      "```python\na = 1\n\n\nprint(a)\n```"]:
            self.assertIn(value, text)
        for unwanted in ["Menu", "Ad text", "Footer"]:
            self.assertNotIn(unwanted, text)

    def test_choose_new_public_english_articles(self):
        config = {"articles": {"42": "example.md"}, "snapshot_at": "2026-06-01T00:00:00Z"}
        date = "2026-07-01T00:00:00Z"
        rows = [article(), article("50"), article("51", created_at=date),
                article("52", created_at=date, draft=True), article("53", locale="vi")]
        self.assertEqual(set(select(rows, config, False)), {"42"})
        self.assertEqual(set(select(rows, config, True)), {"42", "51"})

    def test_preview_write_repeat_update_and_missing_source(self):
        config = json.loads(CONFIG.read_text(encoding="utf-8"))
        rows = [article(aid) for aid in config["articles"]]
        with TemporaryDirectory() as tmp, redirect_stdout(io.StringIO()):
            folder = Path(tmp) / "content"
            self.assertEqual(refresh(rows, folder)["added"], len(rows))
            self.assertFalse(folder.exists())
            refresh(rows, folder, write=True)
            self.assertEqual(refresh(rows, folder)["skipped"], len(rows))
            rows[0]["body"] = "<p>Changed</p>"
            self.assertEqual(refresh(rows, folder)["updated"], 1)
            with self.assertRaisesRegex(ValueError, "Unavailable"):
                refresh(rows[:-1], folder, write=True)
            self.assertEqual(refresh(rows, folder, write=True)["updated"], 1)
            self.assertEqual(refresh(rows, folder)["skipped"], len(rows))
