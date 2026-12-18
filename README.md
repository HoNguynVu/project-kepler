# Project Kepler

Kepler answers OptiSigns support questions with Gemini File Search and cites the original guides. [Full setup and troubleshooting](docs/setup.md) · [Scraper](docs/scraper.md) · [CI and images](docs/setup.md#contributing-and-ci)

## 1. Install and test locally

Use Bash (WSL, Linux or macOS) and Python 3.11+. After installation, the checks below run offline.

```bash
git clone https://github.com/HoNguynVu/project-kepler.git
cd project-kepler
python3 -m venv .venv && source .venv/bin/activate
python -m pip install -r requirements.txt
python -m pip check
cp -n .env.sample .env
python -m src.kepler check             # 35 files, 80 chunks
python -m unittest discover -s tests -v
```

## 2. Create a store, index the guides and ask

Set `API_KEY` in your private `.env` to a [Google AI Studio key](https://aistudio.google.com/apikey). For a new store, leave `VECTOR_STORE_ID` blank. To reuse one, set its full `fileSearchStores/...` name before running `init`.

```bash
python -m src.kepler init
```

Copy the printed `VECTOR_STORE_ID=...` line into `.env`, replacing the blank entry. Run `upload` once to seed an empty store from [content/](content/). If the store is already indexed, go straight to `ask`.

```bash
python -m src.kepler upload
python -m src.kepler ask    # Verify the YouTube citation
python -m src.kepler ask --question "How do I use a YouTube playlist?"
```

## 3. Run the daily job

The job runs at 19:17 UTC (02:17 in Vietnam). [Daily logs and artifacts](https://github.com/HoNguynVu/project-kepler/actions/workflows/daily-sync.yml) · [Configuration](docs/daily-sync.md)

```bash
docker build -t main.py .
docker run --rm --env-file .env main.py --dry-run
docker run --rm --env-file .env main.py    # Apply reviewed changes once
```

<a href="docs/screenshots/assistant-youtube.png"><img align="right" src="docs/screenshots/assistant-youtube.png" width="315" alt="OptiBot answers the YouTube question with a citation"></a>

**How do I add a YouTube video?** The [AI Studio preview](docs/ai-studio-build.txt) retrieved two passages from the [YouTube guide](https://support.optisigns.com/hc/en-us/articles/360051014713-How-to-Use-YouTube-with-OptiSigns). Click the screenshot to inspect the citation.

**Indexing.** Each chunk contains at most 450 words including the title and URL. Paragraphs and code blocks stay intact with zero body overlap. Daily sync compares IDs and chunk hashes, uploads missing chunks and retires old versions once replacements are active.
