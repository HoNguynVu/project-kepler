# Daily synchronization

The job has one writer and one dedicated Gemini File Search store. Its source of truth for indexing is the remote document list. A new runner needs no cache, local database or previous logs. The repository keeps a reproducible sample of the articles. The job builds fresh Markdown in a temporary folder and does not commit changes to the repository.

## Configure GitHub Actions

1. Open [repository secrets](https://github.com/HoNguynVu/project-kepler/settings/secrets/actions). Set `GEMINI_API_KEY` to the value used as `API_KEY` or `GEMINI_API_KEY` locally. Set `VECTOR_STORE_ID` to the full name of the **same** store used by AI Studio. Look in the local `.env` or `data/kepler-store.txt`. Do not paste the variable names, quotes or credentials into Git.
2. The [workflow](../.github/workflows/daily-sync.yml) runs on the default branch. Use a pull request for workflow changes. GitHub schedules it at 19:17 UTC daily (02:17 the following morning in Vietnam). Actual starts may be delayed. Scheduled runs apply changes. A concurrency group serializes workflow runs. Avoid running a separate local sync at the same time.
3. Open [Kepler daily sync](https://github.com/HoNguynVu/project-kepler/actions/workflows/daily-sync.yml). Use **Run workflow** on main with the preview option checked. Review the document counts and planned changes. An unexpectedly empty store is a reason to check the store ID.
4. Run it again with the preview option unchecked. Check the summary for `mode=sync`, a successful exit and the article totals. The job uploads `sync.log` and, on success, `summary.json` in an artifact retained for 30 days. For submission, share the successful run URL. Use a real sync even if there were no changes.
5. Run again with unchanged input to check idempotence. Expect zero uploads and retirements. The partial failure log can include uploads completed before a later error. Only a successful run emits the final JSON summary.

## Commands

- `python main.py --check` reads the live Help Center and validates all selected Markdown without a Gemini call.
- `python main.py --dry-run` reads the store and reports the proposed delta without uploading or deleting documents.
- `python main.py` applies that delta once. The exit code is zero on success. Use the same flags after the Docker image name.
- To create a new dedicated store, run `python -m src.kepler init` once and copy its resource name into `.env`. A container has no local store file. For a key-only run, export `API_KEY`, build with `docker build -t main.py .`, then use `docker run --rm -e API_KEY main.py`. Without an explicit ID the job reuses the unique store named `kepler-help-center`, creates it if absent in write mode, or stops on ambiguity. The workflow always requires a store ID.
- `python -m src.scraper --include-new --write` is a separate way to refresh local copies. See [the scraper guide](scraper.md).

## Delta and failure handling

1. Fetch the English listing with pagination. Select the configured IDs and newer public English articles using their creation time. A missing seed article, invalid source or oversized Markdown block stops the run before any Gemini writes.
2. Group the expected chunk names by article ID. Each name contains the first 20 hex digits of the chunk's SHA-256 digest. A missing article is added, a changed document set is updated, and a fully active match is skipped. An update can require removing an old chunk without uploading a new one.
3. Wait for pending documents. Send only missing or failed chunks with the Task 2 Python uploader. Confirm active status for all replacements before deleting old documents. Cleanup targets only Kepler names for article IDs in the validated batch. It leaves unrelated documents and articles absent from the batch alone. Removed source articles require manual review.
4. If upload fails, previous active documents stay in the store. A retry sees successful uploads and resumes the remaining work. If cleanup fails, old and new versions can temporarily coexist. Retry to remove superseded versions. Keep one writer per store.

## Troubleshooting

If the API rejects a request, verify the key, project, store and quota. A blocked Help Center request fails the job. It never substitutes offline data. If Docker builds locally but cannot reach the Help Center, compare connectivity from the GitHub runner using a manual preview.
