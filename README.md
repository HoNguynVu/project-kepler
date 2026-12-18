# Project Kepler

Kepler answers OptiSigns questions with Gemini File Search. [Full setup and troubleshooting](docs/setup.md) · [Scraper](docs/scraper.md) · [CI and images](docs/setup.md#contributing-and-ci)

## 1. Install and test locally

Use Bash and Python 3.11+ on WSL, Linux or macOS. The checks run offline.

```bash
git clone https://github.com/HoNguynVu/project-kepler.git && cd project-kepler
python3 -m venv .venv && source .venv/bin/activate
python -m pip install -r requirements.txt && python -m pip check
cp -n .env.sample .env
python -m src.kepler check             # 35 files, 80 chunks
python -m unittest discover -s tests -v
```

## 2. Create a store, index the guides and ask

Set `API_KEY` in a private `.env` with an [AI Studio key](https://aistudio.google.com/apikey). To reuse a store, set `VECTOR_STORE_ID` before `init`.

```bash
python -m src.kepler init   # Copy the printed VECTOR_STORE_ID=... line into .env
python -m src.kepler upload # Seed an empty store from content/ once
python -m src.kepler ask    # Verify the YouTube citation
python -m src.kepler ask --question "How do I use a YouTube playlist?"
```

## 3. Build the OptiBot interface in Google AI Studio

<a href="docs/screenshots/assistant-youtube.png"><img align="right" src="docs/screenshots/assistant-youtube.png" width="240" alt="OptiBot answers the YouTube question with a source and two retrieved passages"></a>

1. Open [AI Studio Build](https://aistudio.google.com/apps), select **Web app**, paste the entire [build prompt](docs/ai-studio-build.txt) and run it.
2. In **Settings → Secrets**, verify `GEMINI_API_KEY` can access the store. Set `VECTOR_STORE_ID` to the full `fileSearchStores/...` value from step 2.
3. In **Preview**, ask **How do I add a YouTube video?** Check the [YouTube citation](https://support.optisigns.com/hc/en-us/articles/360051014713-How-to-Use-YouTube-with-OptiSigns) and **Retrieval Details**. [Setup and verification](docs/setup.md#build-the-optibot-interface)

<br clear="right">

## 4. Run the daily job

[Daily logs](https://github.com/HoNguynVu/project-kepler/actions/workflows/daily-sync.yml) · [Configuration](docs/daily-sync.md) · 19:17 UTC daily (02:17 in Vietnam).

```bash
docker build -t main.py .
docker run --rm --env-file .env main.py --dry-run
docker run --rm --env-file .env main.py    # Apply reviewed changes once
```

**Indexing.** Chunks keep paragraphs and code blocks intact, with at most 450 words including the repeated title and URL and no body overlap. Daily sync compares IDs and chunk hashes, uploads missing chunks and retires old versions once replacements are active.
