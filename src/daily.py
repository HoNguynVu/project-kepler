"""Reconcile fresh Markdown with Task 2 documents in a dedicated Gemini store."""
from collections import defaultdict
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
import re
from tempfile import TemporaryDirectory

from .articles import load_parts
from .kepler import ACTIVE, FAILED, upload_part, wait_for_active
from .scraper import refresh

MANAGED = re.compile(r"kepler-([0-9]+)-[0-9a-f]{20}\.md")


def prepare(rows):
    # Use the scraper's validated output, not the potentially old Git checkout.
    with TemporaryDirectory() as tmp:
        folder = Path(tmp) / "content"
        # Counts against an empty staging folder are not the remote delta.
        with redirect_stdout(StringIO()):
            refresh(rows, folder, write=True, include_new=True)
        return load_parts(folder)


def sync(client, store, parts, *, dry_run=False):
    """Compare article IDs and chunk hashes. Retire old chunks only after indexing."""
    current = defaultdict(dict)
    for part in parts:
        current[part.article_id][part.name] = part
    if not current:
        raise ValueError("Empty source batch")

    documents = client.file_search_stores.documents
    previous = defaultdict(list)
    for doc in documents.list(parent=store):
        match = MANAGED.fullmatch(doc.display_name or "")
        if match and match[1] in current:
            if not doc.name or not doc.name.startswith(store + "/documents/"):
                raise ValueError("Document outside the selected store")
            previous[match[1]].append(doc)

    new_parts, old_docs = [], []
    result = dict(added=0, updated=0, skipped=0)
    for aid, wanted in sorted(current.items()):
        active = set()
        obsolete = []
        for doc in previous[aid]:
            if doc.state not in (ACTIVE, FAILED):
                wait_for_active(client, doc.name)
            if doc.display_name in wanted and doc.state != FAILED:
                active.add(doc.display_name)
            else:
                obsolete.append(doc)
        missing = sorted(wanted.keys() - active)
        action = "added" if not previous[aid] else ("updated" if missing or obsolete else "skipped")
        result[action] += 1
        if action != "skipped":
            print(f"plan article={aid} action={action} upload={len(missing)} retire={len(obsolete)}")
        new_parts.extend(wanted[name] for name in missing)
        old_docs.extend(obsolete)

    result.update(articles=len(current), prepared_chunks=len(parts),
                  planned_uploads=len(new_parts), planned_retirements=len(old_docs),
                  uploaded=0, retired=0)
    if dry_run:
        return result

    # upload_part waits for STATE_ACTIVE. Any failure aborts before cleanup.
    for part in new_parts:
        upload_part(client, store, part)
        result["uploaded"] += 1
        print(f"indexed {part.name}")
    for doc in old_docs:
        documents.delete(name=doc.name, config={"force": True})
        result["retired"] += 1
        print(f"retired {doc.display_name}")
    return result
