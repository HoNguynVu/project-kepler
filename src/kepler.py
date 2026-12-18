"""Gemini File Search CLI for the initial article snapshot."""
import argparse
import os
import re
import time
from io import BytesIO

from dotenv import load_dotenv
from google import genai
from google.genai import errors, types

from .articles import ROOT, YOUTUBE, load_parts

STORE_FILE = ROOT / "data/kepler-store.txt"
PROMPT = (ROOT / "src/system_prompt.txt").read_text(encoding="utf-8").strip()
QUESTION = "How do I add a YouTube video?"
ACTIVE = types.DocumentState.STATE_ACTIVE
FAILED = types.DocumentState.STATE_FAILED


def get_store(client, create=False):
    name = os.getenv("VECTOR_STORE_ID", "").strip()
    if not name and STORE_FILE.exists():
        name = STORE_FILE.read_text(encoding="utf-8").strip()
    stores = client.file_search_stores
    if name:
        if not re.fullmatch(r"fileSearchStores/[a-zA-Z0-9_-]+", name):
            raise ValueError("Use the complete fileSearchStores/... resource name.")
        return stores.get(name=name).name
    if not create:
        raise ValueError("Run init first, or set VECTOR_STORE_ID in .env.")
    STORE_FILE.parent.mkdir(parents=True, exist_ok=True)
    store = stores.create(config=types.CreateFileSearchStoreConfig(
        display_name="kepler-help-center", embedding_model="models/gemini-embedding-2"))
    print(f"Created {store.name}", flush=True)
    STORE_FILE.write_text(store.name + "\n", encoding="utf-8")
    return store.name


def wait_for_active(client, name):
    end = time.monotonic() + 180
    while time.monotonic() < end:
        doc = client.file_search_stores.documents.get(name=name)
        if doc.state == ACTIVE:
            return
        if doc.state == FAILED:
            raise RuntimeError(f"Indexing failed for {name}")
        time.sleep(3)
    raise TimeoutError(f"Indexing still pending for {name}. Retry later.")


def upload_part(client, store, part):
    config = types.UploadToFileSearchStoreConfig(
        display_name=part.name,
        mime_type="text/plain",  # Preserve Markdown bytes as UTF-8 text.
        chunking_config=types.ChunkingConfig(white_space_config=types.WhiteSpaceConfig(
            max_tokens_per_chunk=512, max_overlap_tokens=0)))
    op = client.file_search_stores.upload_to_file_search_store(
        file_search_store_name=store, file=BytesIO(part.text.encode()), config=config)
    end = time.monotonic() + 180
    while not op.done:
        if time.monotonic() >= end:
            raise TimeoutError(f"Upload pending for {part.name}. Retry later.")
        time.sleep(3)
        op = client.operations.get(op)
    if op.error or not op.response or not op.response.document_name:
        raise RuntimeError(f"Upload failed for {part.name}: {op.error}")
    wait_for_active(client, op.response.document_name)


def upload(client, store, parts):
    docs = client.file_search_stores.documents.list(parent=store)
    existing = {d.display_name: d for d in docs if d.display_name}
    wanted = {p.name for p in parts}
    stale = [n for n in existing if n.startswith("kepler-") and n not in wanted]
    if stale:
        print(f"Warning: {len(stale)} other Kepler chunks are present. No deletions performed.")
    uploaded = skipped = 0
    for i, part in enumerate(parts, 1):
        old = existing.get(part.name)
        if old:
            if old.state != ACTIVE:
                wait_for_active(client, old.name)
            skipped += 1
        else:
            upload_part(client, store, part)
            uploaded += 1
        print(f"[{i}/{len(parts)}] {'skipped' if old else 'indexed'} {part.name}", flush=True)
    print(f"files_indexed={len({p.source for p in parts})} chunks_active={uploaded + skipped} "
          f"chunks_new={uploaded} chunks_skipped={skipped}")


def ask(client, store, parts, question):
    response = client.models.generate_content(
        model=os.getenv("GEMINI_MODEL") or "gemini-3.1-flash-lite",
        contents=question,
        config=types.GenerateContentConfig(
            system_instruction=PROMPT,
            tools=[types.Tool(file_search=types.FileSearch(file_search_store_names=[store]))]))
    answer = response.text or ""
    print(f"\n{question}\n\n{answer}")
    meta = response.candidates[0].grounding_metadata if response.candidates else None
    contexts = [g.retrieved_context for g in (meta.grounding_chunks or []) if g.retrieved_context] if meta else []
    known = {p.name: p.url for p in parts}
    supported = {known[c.title] for c in contexts if c.title in known}
    for c in contexts:
        supported.update(url for url in known.values() if url in (c.text or ""))
    print(f"\nretrieved_contexts={len(contexts)} matched_sources={len(supported)}")
    if not contexts:
        raise RuntimeError("Missing File Search evidence. Do not treat this as a grounded answer.")
    if question == QUESTION:
        urls = re.findall(r"https?://[^\s<>()\]]+", answer)
        urls = {url.rstrip('.,*;') for url in urls}
        expected = next(p.url for p in parts if p.article_id == YOUTUBE)
        if (expected not in urls or not urls.issubset(supported)
                or not 1 <= answer.count("Article URL:") <= 3 or len(urls) > 3):
            raise RuntimeError("Check citations against the retrieved guide. No sources were added by the CLI.")
        print("YouTube source verified. Review the steps and bullet count manually.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["check", "init", "upload", "ask"])
    parser.add_argument("--youtube-only", action="store_true", help="Upload only the sample article")
    parser.add_argument("--question", default=QUESTION)
    args = parser.parse_args()
    load_dotenv(ROOT / ".env")
    parts = load_parts()
    if args.youtube_only:
        parts = [p for p in parts if p.article_id == YOUTUBE]
    print(f"source_files={len({p.source for p in parts})} prepared_chunks={len(parts)}")
    if args.action == "check":
        return
    key = os.getenv("GEMINI_API_KEY") or os.getenv("API_KEY")
    if not key:
        parser.error("Set GEMINI_API_KEY in the project .env file.")
    with genai.Client(api_key=key, http_options=types.HttpOptions(api_version="v1beta", timeout=90000)) as client:
        store = get_store(client, create=args.action == "init")
        print(f"VECTOR_STORE_ID={store}", flush=True)
        if args.action == "upload":
            upload(client, store, parts)
        elif args.action == "ask":
            ask(client, store, parts, args.question)


if __name__ == "__main__":
    try:
        main()
    except errors.APIError as exc:
        raise SystemExit(f"Gemini API error {exc.code} ({exc.status}). See the troubleshooting guide.") from None
    except (RuntimeError, ValueError, TimeoutError) as exc:
        raise SystemExit(str(exc)) from None
