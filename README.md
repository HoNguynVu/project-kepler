# Project Kepler

Kepler uses Gemini File Search to answer support questions and cite the original [OptiSigns guides](https://support.optisigns.com/). The [snapshot](content/) contains 35 English articles collected via the Zendesk Help Center API on 18 December 2026.

## Run locally

From the repository root, use Python 3.11+ and Bash. The checks run offline.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-task2.txt
python -m src.kepler check
python -m unittest discover -s tests -v
cp -n .env.sample .env
```

Set `GEMINI_API_KEY` in `.env` using a [Google AI Studio key](https://aistudio.google.com/apikey). Keep `.env` private. Leave `VECTOR_STORE_ID` blank to create a store or supply an existing `fileSearchStores/...` name from the same project.

```bash
python -m src.kepler init     # Create or reuse a store
python -m src.kepler upload   # Index Markdown through the Gemini API
python -m src.kepler ask      # Ask the YouTube question below
```

## How indexing works

The [splitter](src/articles.py) prepares **80 chunks from 35 files**. Each chunk keeps paragraphs and fenced code intact, includes the title and `Article URL:` for citations, and fits within 450 words. Zero overlap avoids duplicating body text.

The [uploader](src/kepler.py) sends one document per chunk and skips matches by article ID and SHA-256 hash. It verifies active status before logging file and chunk counts. Older revisions remain in the store.

## How do I add a YouTube video?

In the [AI Studio preview](docs/ai-studio-build.txt), Gemini 3.1 Flash-Lite retrieved two passages from the [YouTube guide](https://support.optisigns.com/hc/en-us/articles/360051014713-How-to-Use-YouTube-with-OptiSigns). The [system prompt](src/system_prompt.txt) limits answers to uploaded material, five bullets and three sources.

<a href="docs/screenshots/assistant-youtube.png"><img src="docs/screenshots/assistant-youtube.png" width="440" alt="AI Studio shows four steps, one source URL and two retrieved chunks"></a>
