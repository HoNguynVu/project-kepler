"""Refresh the selected Help Center articles. Default to a read-only comparison."""
import argparse
import hashlib
import json
import re
from collections import Counter
from datetime import datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import urlsplit

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from .articles import ROOT, URL_RE, load_parts
from .cleaner import convert

ENDPOINT = "https://support.optisigns.com/api/v2/help_center/en-us/articles.json"
CONFIG = ROOT / "config/articles.json"


def fetch(session):
    """Follow the public English listing. Never silently accept a partial run."""
    url = ENDPOINT + "?per_page=100"
    seen = set()
    while url:
        if url in seen or urlsplit(url)._replace(query="").geturl() != ENDPOINT:
            raise ValueError("Repeated or unexpected pagination URL")
        seen.add(url)
        response = session.get(url, timeout=(8, 40), allow_redirects=False)
        response.raise_for_status()
        if response.status_code != 200 or "json" not in response.headers.get("Content-Type", ""):
            raise ValueError("Expected a public JSON response. Check network access or use --offline.")
        page = response.json()
        if not isinstance(page.get("articles"), list) or "next_page" not in page:
            raise ValueError("Incomplete Help Center response")
        print(f"page={len(seen)} articles={len(page['articles'])}", flush=True)
        yield from page["articles"]
        url = page["next_page"]


def download():
    retry = Retry(total=3, backoff_factor=1, status_forcelist=(429, 500, 502, 503, 504))
    with requests.Session() as session:
        session.mount("https://", HTTPAdapter(max_retries=retry))
        return list(fetch(session))


def select(rows, config, include_new):
    names = config["articles"]
    cutoff = datetime.fromisoformat(config["snapshot_at"])
    selected = {}
    for row in rows:
        if row.get("locale") != "en-us" or row.get("draft") or row.get("outdated"):
            continue
        aid = str(row["id"])
        if aid not in names:
            if not include_new or datetime.fromisoformat(row["created_at"]) <= cutoff:
                continue
        url = URL_RE.fullmatch(row["html_url"])
        if not url or url[1] != aid or not row["title"].strip() or not row.get("body"):
            raise ValueError(f"Invalid article {aid}")
        if aid in selected and selected[aid] != row:
            raise ValueError(f"Conflicting versions for article {aid}. Retry.")
        selected[aid] = row
    missing = set(names) - selected.keys()
    if missing:
        raise ValueError(f"Unavailable configured IDs: {', '.join(sorted(missing))}. Check the source.")
    return selected


def digest(path):
    return hashlib.sha256(path.read_bytes()).digest()


def refresh(rows, folder, *, write=False, include_new=False):
    config = json.loads(CONFIG.read_text(encoding="utf-8"))
    selected = select(rows, config, include_new)
    counts = Counter()
    changes = []
    # Stage all candidates and validate with the exact Task 2 parser before writing.
    with TemporaryDirectory(dir=folder.parent) as work:
        stage = Path(work)
        for aid, row in sorted(selected.items()):
            filename = config["articles"].get(aid, f"article-{aid}.md")
            if not re.fullmatch(r"[a-z0-9-]+\.md", filename) or (stage / filename).exists():
                raise ValueError(f"Invalid or duplicate filename for {aid}")
            target = folder / filename
            if target.is_symlink():
                raise ValueError(f"Refusing to replace symlink {filename}")
            new = stage / filename
            new.write_bytes(convert(row).encode("utf-8"))
            if not target.exists():
                action = "added"
            elif digest(target) == digest(new):
                action = "skipped"
            else:
                action = "updated"
            counts[action] += 1
            if action != "skipped":
                print(f"{action}: {filename}")
                changes.append((new, target))
        parts = load_parts(stage)
        if write:
            folder.mkdir(exist_ok=True)
            for new, target in changes:
                new.replace(target)
    print(f"mode={'write' if write else 'preview'} selected={len(selected)} "
          f"prepared_chunks={len(parts)} added={counts['added']} "
          f"updated={counts['updated']} skipped={counts['skipped']}")
    return counts


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true", help="Apply changes to content/")
    parser.add_argument("--include-new", action="store_true",
                        help="Also select public English articles created after the seed snapshot")
    parser.add_argument("--offline", type=Path, metavar="JSON", help="Replay the 35-article source archive")
    args = parser.parse_args()
    if args.offline and (args.include_new or args.write):
        parser.error("Offline replay is preview-only. Use the live API to discover or write changes.")
    try:
        if args.offline:
            rows = json.loads(args.offline.read_text(encoding="utf-8"))
            print("source=offline (no freshness check)")
        else:
            print("source=live", flush=True)
            rows = download()
        refresh(rows, ROOT / "content", write=args.write, include_new=args.include_new)
    except (requests.RequestException, OSError, ValueError, KeyError, TypeError) as exc:
        parser.exit(1, f"Scraper stopped: {exc}\n")


if __name__ == "__main__":
    main()
