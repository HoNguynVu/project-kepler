"""Run one synchronization. The scheduler, not this process, controls frequency."""
import argparse
from datetime import datetime, timezone
import json
import os
import sys

from dotenv import load_dotenv
from google import genai
from google.genai import errors, types
import requests

from src.articles import ROOT
from src.daily import prepare, sync
from src.kepler import STORE_FILE, get_store
from src.scraper import download


def resolve_store(client, dry_run):
    if os.getenv("VECTOR_STORE_ID", "").strip() or STORE_FILE.is_file():
        return get_store(client)
    # Allow a fresh Docker container to run with just API_KEY.
    matches = [s.name for s in client.file_search_stores.list()
               if s.display_name == "kepler-help-center"]
    if len(matches) == 1:
        return matches[0]
    if matches or dry_run:
        raise ValueError("Set VECTOR_STORE_ID to select one existing store.")
    return get_store(client, create=True)


def run():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--check", action="store_true", help="Fetch and validate without Gemini")
    group.add_argument("--dry-run", action="store_true", help="Compare with Gemini without writes")
    args = parser.parse_args()
    load_dotenv(ROOT / ".env")
    key = os.getenv("GEMINI_API_KEY") or os.getenv("API_KEY")
    if not args.check and not key:
        parser.error("Set GEMINI_API_KEY or API_KEY, or use --check.")
    mode = "check" if args.check else "dry-run" if args.dry_run else "sync"
    print(f"started={datetime.now(timezone.utc).isoformat()} mode={mode} source=live")
    rows = download()
    parts = prepare(rows)
    if args.check:
        result = dict(articles=len({p.article_id for p in parts}), prepared_chunks=len(parts))
    else:
        options = types.HttpOptions(api_version="v1beta", timeout=90000)
        with genai.Client(api_key=key, http_options=options) as client:
            store = resolve_store(client, args.dry_run)
            result = sync(client, store, parts, dry_run=args.dry_run)
    print(" ".join(f"{k}={v}" for k, v in result.items()))
    print(json.dumps(dict(mode=mode, finished_utc=datetime.now(timezone.utc).isoformat(),
                          status="ok", fetched=len(rows), **result)))


if __name__ == "__main__":
    try:
        run()
    except errors.APIError as exc:
        sys.exit(f"status=failed Gemini HTTP {exc.code}. Check project, store, quota and API access.")
    except requests.RequestException as exc:
        code = exc.response.status_code if exc.response is not None else "connection"
        sys.exit(f"status=failed Help Center {code} ({type(exc).__name__}).")
    except (OSError, ValueError, KeyError, RuntimeError) as exc:
        message = str(exc).splitlines()[0] if str(exc) else type(exc).__name__
        for name in ("GEMINI_API_KEY", "API_KEY", "VECTOR_STORE_ID"):
            if os.getenv(name):
                message = message.replace(os.environ[name], "***")
        sys.exit(f"status=failed {type(exc).__name__}: {message[:240]}")
