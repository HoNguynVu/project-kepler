# Project Kepler

Kepler answers OptiSigns support questions with Gemini File Search. The daily job refreshes [35 English guides](content/) and discovers new articles published after the [initial snapshot](config/articles.json).

## Run locally

Use Bash and Python 3.11+. Set `API_KEY` in the private `.env` file to a [Gemini key](https://aistudio.google.com/apikey). For an existing store, set `VECTOR_STORE_ID` to its full `fileSearchStores/...` name.

```bash
python3 -m venv .venv && source .venv/bin/activate
python -m pip install -r requirements.txt
cp -n .env.sample .env       # Fill in credentials before init
python -m unittest discover -s tests -v
python -m src.kepler init    # Reuse a store or create one
python main.py               # Refresh and sync once
python -m src.kepler ask     # Test the YouTube question
```

## Daily sync · [Job logs and artifacts](https://github.com/HoNguynVu/project-kepler/actions/workflows/daily-sync.yml)

[GitHub Actions](.github/workflows/daily-sync.yml) schedules a Docker run at 02:17 Vietnam time. [Setup and recovery](docs/daily-sync.md) covers secrets, manual runs and logs.

```bash
docker build -t kepler .
docker run --rm --env-file .env kepler --dry-run
docker run --rm --env-file .env kepler
```

Python groups whole paragraphs into **450 words or fewer** with zero overlap, keeping code blocks intact. Each chunk repeats the title and source URL. The original 35 files yield 80 chunks. The job compares article IDs and SHA-256 hashes with Gemini, uploads missing chunks, then retires superseded ones after replacements are active. Logs count articles added, updated and skipped.

## How do I add a YouTube video?

The [AI Studio preview](docs/ai-studio-build.txt) retrieved two passages from the [YouTube guide](https://support.optisigns.com/hc/en-us/articles/360051014713-How-to-Use-YouTube-with-OptiSigns).

<a href="docs/screenshots/assistant-youtube.png"><img src="docs/screenshots/assistant-youtube.png" width="395" alt="AI Studio response showing four steps, a source URL and two retrieved chunks"></a>

## CI and Docker images

Open a pull request from a separate branch into `main`. [Kepler CI](.github/workflows/ci.yml) checks the branch, compiles the Python code, runs the unit tests, builds Docker and tests the image offline. Pull requests use read-only permissions and need no Gemini credentials.

After a merge, CI verifies that the new commit SHA matches a merged PR into this repository's `main`. An unverified push fails before the build. The publish job alone has package write access. It pushes the tested image to `ghcr.io/honguynvu/project-kepler:sha-<full-commit-sha>` and updates `latest` if the commit is still the tip of `main`.

**One-time setup for maintainers.** A push event arrives after the branch changes. To reject direct pushes at GitHub, import [the main ruleset](.github/rulesets/main.json) under **Settings → Rules → Rulesets → New ruleset → Import a ruleset** and save it as Active. Committing the JSON alone does not enable it. The rule requires a PR with passing **Require pull request** and **Build and test** checks. A solo maintainer can merge their own PR.
