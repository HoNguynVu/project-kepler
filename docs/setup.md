# Kepler setup and command reference

Start with the [quick start](../README.md). The checked-in [Markdown guides](../content/) let you run the tests and prepare the assistant even when your network blocks the Help Center. A Gemini key is needed for store operations and questions. Docker is optional for local Python commands.

## Install the packages

Use Git, Bash and Python 3.11 or newer. CI and the Docker image use Python 3.12. On Windows, open a WSL terminal in VS Code. If you already cloned the project, start in its root directory and skip the first two commands.

```bash
git clone https://github.com/HoNguynVu/project-kepler.git
cd project-kepler
python3 --version
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m pip check
cp -n .env.sample .env
```

Run `source .venv/bin/activate` again when opening a new shell. The copy command preserves any existing `.env`. If Python cannot create the environment on Ubuntu or WSL, install the matching venv package, for example `sudo apt install python3-venv` for the default Python.

| File | Packages and purpose |
| --- | --- |
| [requirements.txt](../requirements.txt) | Installs both groups below and `socksio` for SOCKS proxy support. Use this file for the full project and test suite. |
| [requirements-scraper.txt](../requirements-scraper.txt) | `requests` fetches articles, `beautifulsoup4` cleans HTML and `markdownify` renders Markdown. |
| [requirements-task2.txt](../requirements-task2.txt) | `google-genai` calls Gemini and `python-dotenv` reads local configuration. |

## Check the snapshot and run tests

After installing packages, these commands use local files and test doubles. They need no key or network access.

```bash
python -m src.kepler check
python -m src.kepler check --youtube-only
python -m unittest discover -s tests -v
```

The bundled snapshot should print `source_files=35 prepared_chunks=80`. The YouTube subset should print `source_files=1 prepared_chunks=4`. The full suite currently runs 17 tests and ends with `OK`. The checks validate the Markdown and chunk boundaries locally. Only the API upload can report indexed documents.

To isolate one component, run the relevant command.

```bash
python -m unittest discover -s tests -p 'test_scraper.py' -v
python -m unittest discover -s tests -p 'test_task2.py' -v
python -m unittest discover -s tests -p 'test_daily.py' -v
```

## Configure Gemini

Create or select an API key in [Google AI Studio](https://aistudio.google.com/apikey). Use the same Google project as your File Search store. Open the private `.env` file in your editor. Keep [the sample](../.env.sample) free of credentials.

```dotenv
API_KEY=replace_with_your_own_key
GEMINI_MODEL=gemini-3.1-flash-lite
VECTOR_STORE_ID=
```

Kepler checks `GEMINI_API_KEY` first and falls back to `API_KEY`. Use one key variable to avoid selecting credentials from another project. An exported shell variable takes precedence over the same name in `.env`. Keep the key out of Git, shell history, screenshots and logs. Gemini calls may use project quota.

## Create or reuse the vector store

**New store.** On a fresh checkout, leave `VECTOR_STORE_ID` empty. Run the following command after setting the key.

```bash
python -m src.kepler init
```

When no store ID is available, [get_store](../src/kepler.py) creates a Gemini File Search store named `kepler-help-center`. The command prints a line like the example below. Your actual resource name will be different.

```text
VECTOR_STORE_ID=fileSearchStores/kepler-help-center-example123
```

Replace the empty line in `.env` with the complete line from your own output. Keep the `fileSearchStores/` prefix. Use only the value after the equals sign when creating a secret in AI Studio or GitHub Actions. The display name `kepler-help-center` alone cannot identify a specific store.

**Existing store.** Set `VECTOR_STORE_ID` in `.env` before running `init`. The command looks up that resource and prints its name. If the environment value is empty, the CLI checks `data/kepler-store.txt`, which it writes when creating a store. A new checkout or Docker container will not have this local file. If both references are missing, `init` can create another store even when a store with that display name already exists in the cloud.

## Index the Markdown through the API

For an empty store, run the uploader from the repository root. It uses the checked-in snapshot and does not need live Zendesk access.

```bash
python -m src.kepler upload
```

The [chunker](../src/articles.py) groups complete Markdown blocks, repeats the title and source URL and includes them in the 450-word budget. The [uploader](../src/kepler.py) sends each chunk as UTF-8 text through `upload_to_file_search_store`, waits for the operation and checks that the remote document becomes active. Names contain the article ID and the first 20 hex characters of the chunk's SHA-256 digest.

For the bundled snapshot, the first line shows the expected counts on a fresh store. The second shows the same upload repeated without changes.

```text
files_indexed=35 chunks_active=80 chunks_new=80 chunks_skipped=0
files_indexed=35 chunks_active=80 chunks_new=0 chunks_skipped=80
```

These counters describe the documents Kepler submits. Gemini may split them further internally. To try just the YouTube guide in an empty test store, use `python -m src.kepler upload --youtube-only`. A later full upload skips the four matching documents.

The uploader leaves older document versions in place. For a store maintained by the daily job, use the [synchronization commands](#preview-and-apply-live-changes) to avoid reintroducing outdated snapshot content.

## Ask a question and verify its source

```bash
python -m src.kepler ask
python -m src.kepler ask --question "How do I use a YouTube playlist?"
python -m src.kepler ask --question "Can I start a YouTube video at 1:30?"
```

The default question is **How do I add a YouTube video?** Look for **Files/Assets → Apps → YouTube**, the video URL field and instructions to assign the saved asset to a screen or playlist. Compare the reply with the [source guide](https://support.optisigns.com/hc/en-us/articles/360051014713-How-to-Use-YouTube-with-OptiSigns).

- `retrieved_contexts` counts retrieved passages. `matched_sources` counts distinct URLs the CLI could match to local documents. Two passages can come from a single article.
- The default question checks the cited URL against the retrieved sources and prints `YouTube source verified.` on success. Review the steps and the five-bullet limit yourself.
- A custom question requires retrieval evidence but does not run the YouTube-specific URL checks. Compare its answer with the cited article.

## Build the OptiBot interface

The Python CLI populates a Gemini File Search store. The private Google AI Studio web app queries that same store. This repository contains the build instructions and a sample screenshot. The generated React and Node.js code lives in your AI Studio app.

### Create the app

1. Finish the upload above and run `python -m src.kepler ask` to check the store. Keep the full `fileSearchStores/...` resource name handy.
2. Open [Google AI Studio Build](https://aistudio.google.com/apps) and choose the **Web app** platform. Copy the entire [OptiBot build prompt](ai-studio-build.txt) into the build input and run it. Include the server request and retrieval instructions. The shorter [system prompt](../src/system_prompt.txt) controls the assistant's replies and is already included in the build prompt.
3. Open **Settings → Secrets**. For new Gemini web apps, AI Studio normally supplies `GEMINI_API_KEY`. Verify that the key belongs to the project with access to the indexed store. Add `VECTOR_STORE_ID` with just the value after the equals sign in `.env`, including the `fileSearchStores/` prefix. Keep both values on the server. Never paste credentials into the build prompt or client code.
4. Open **Code** and check that the browser sends only the question to `POST /api/ask`. The Node.js handler should pass the system prompt, question and `tools[0].fileSearch.fileSearchStoreNames` containing the configured store name to Gemini. It should reuse the store without uploading the guides again.

### Verify the preview

In **Preview**, type **How do I add a YouTube video?** into **Ask a question...** and click **Send**. Keep the app private. The preview is enough for this test.

- Compare the instructions with the [YouTube guide](../content/how-to-use-youtube-with-optisigns.md) and open the cited URL. The article ID should be `360051014713`.
- Expand or inspect **Retrieval Details**. Count entries with `retrievedContext` in `candidates[0].groundingMetadata.groundingChunks`. Show distinct document titles under **Documents**. The [saved example](screenshots/assistant-youtube.png) has two passages from one article. Counts can vary.
- If the CLI succeeds but the app returns no context, check the app's project, server secrets and File Search tool configuration. Inspect the response metadata before treating the answer as grounded. Keep the actual response and citations visible in the screenshot.

See Google's [Build mode guide](https://ai.google.dev/gemini-api/docs/aistudio-build-mode) and [File Search overview](https://ai.google.dev/gemini-api/docs/file-search#how-it-works).

## Preview and apply live changes

Choose the command for the data you want to inspect. These commands need access to the live Help Center.

| Command | Effect |
| --- | --- |
| `python -m src.scraper` | Compare the configured articles with local Markdown. |
| `python -m src.scraper --include-new` | Also preview articles created after the [snapshot cutoff](../config/articles.json). |
| `python -m src.scraper --include-new --write` | Write the selected new and changed Markdown files to `content/`. |
| `python main.py --check` | Fetch and validate current articles without a Gemini call. |
| `python main.py --dry-run` | Read the store and report planned uploads and retirements without changing documents. |
| `python main.py` | Apply the live delta to the store once, then exit. |

The daily entry point builds fresh Markdown in a temporary directory. It leaves the Git snapshot unchanged. Review `added`, `updated` and `skipped` as article counts, then inspect `planned_uploads` and `planned_retirements` as document counts. Confirm the store ID before applying changes. A real sync may delete superseded Kepler documents after replacements become active.

### Run with Docker

Start Docker and set the store ID in `.env`. The image runs `python main.py` by default. The tag `main.py` below is the image name.

```bash
docker build -t main.py .
docker run --rm --network none --entrypoint python main.py -m src.kepler check
docker run --rm --env-file .env --entrypoint python main.py -m src.kepler ask
docker run --rm --env-file .env main.py --dry-run
```

To apply the reviewed changes once, run `docker run --rm --env-file .env main.py`. A successful run exits with code 0. For schedules, manual runs, logs and recovery see [daily synchronization](daily-sync.md).

## Troubleshooting

| Symptom | What to check |
| --- | --- |
| `No module named src` or missing packages | Run from the repository root, activate `.venv` and install `requirements.txt` with the same interpreter. |
| Missing key or inaccessible store | Check the variable names, project and complete resource name. Look for an old exported variable or cached store ID before creating a new one. |
| `Missing File Search evidence` | Verify that you indexed the same store and that the question is covered. Retry the default question and inspect the source URL. |
| Zendesk returns HTML, times out or is blocked | Run `python -m src.kepler check` and unit tests offline. You can still upload the local snapshot and ask if Gemini is reachable. See [scraper options](scraper.md). |
| Dry-run proposes uploading every document unexpectedly | Confirm the store ID and key before running sync. Check whether the store is empty or belongs to a different project. |

## Contributing and CI

Open a pull request from a separate branch into `main`. The [main ruleset](../.github/rulesets/main.json) requires a PR and the **Require pull request** and **Build and test** checks. To enforce the same policy in another repository, import the JSON under **Settings → Rules → Rulesets** and enable it. A workflow can flag a push only after GitHub has accepted it.

[Kepler CI](../.github/workflows/ci.yml) compiles Python, runs the unit tests, builds the Docker image and tests it offline. PRs do not publish. After a verified merge, the publish job pushes the tested image to `ghcr.io/honguynvu/project-kepler:sha-<full-commit-sha>`. It updates `latest` if that commit is still at the tip of `main`. Only the publish job has package write permission.
