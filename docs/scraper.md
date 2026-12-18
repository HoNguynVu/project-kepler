# Refreshing the Help Center snapshot

Run from the repository root with Python 3.11+ and the virtual environment active.
The scraper reuses the Markdown parser in `src/articles.py`. It needs no Gemini key.

```bash
python -m pip install -r requirements-scraper.txt
python -m src.scraper
python -m src.scraper --write
git status --short -- content/
git diff -- content/
python -m src.kepler check
python -m unittest discover -s tests -v
```

The default command previews changes. Each run fetches a fresh copy of the public
[English article list](https://support.optisigns.com/api/v2/help_center/en-us/articles.json?per_page=100).
It follows pagination until the last page and retries transient failures.
The scraper reads the article body, title and public URL. It skips drafts,
outdated records and other locales.

## Selection and conversion

The 35 IDs in `config/articles.json` identify the original collection even if Zendesk
changes the list order. An article keeps its filename across title changes.
Use `--include-new` on both the preview and write commands to also include English
articles created after the snapshot. These get stable `article-<id>.md` filenames.
Older articles outside the selection stay out of scope.

The converter preserves headings, relative links, named anchors, images and fenced
code. It converts embedded videos to links and single-column notes to blockquotes.
Each file starts with a title and an `Article URL:` line for citations.

The scraper stages Markdown in a temporary directory and runs the Task 2 parser
before writing. A missing seed article or invalid Markdown stops the run before
changes are applied. It compares SHA-256 hashes of the Markdown bytes against
local files. Only `--write` adds or replaces files. It never deletes files.
`added`, `updated` and `skipped` count articles. `prepared_chunks` counts local
chunks for the selected articles. These metrics describe local processing only.

## Offline verification

If a network blocks the API, replay a saved JSON array of article bodies.

```bash
python -m src.scraper --offline data/kepler-offline/articles.json
```

Replay is read-only and cannot check for changes on the website. The JSON snapshot
is an optional local input. Exclude `data/` from Git. The scraper does not call
Gemini, schedule a job, or remove outdated documents from the vector store.
