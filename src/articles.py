"""Prepare reproducible Markdown chunks and preserve their source lines."""
import hashlib
import re
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
YOUTUBE = "360051014713"
LIMIT = 450
URL_RE = re.compile(r"https://support\.optisigns\.com/hc/en-us/articles/(\d+)(?:-[^\s<>]*)?")


@dataclass(frozen=True)
class Part:
    source: str
    article_id: str
    url: str
    name: str
    text: str


def blocks(body):
    """Keep blank lines inside fenced code blocks."""
    lines, fence = [], None
    for line in body.splitlines():
        if not line.strip() and not fence:
            if lines:
                yield "\n".join(lines)
                lines = []
            continue
        if fence and line.strip() == fence:
            fence = None
        elif not fence and (match := re.match(r"^\s*(`{3,}|~{3,})", line)):
            fence = match[1]
        lines.append(line)
    if fence:
        raise ValueError("Unclosed code fence")
    if lines:
        yield "\n".join(lines)


def split_article(path):
    raw = path.read_text(encoding="utf-8-sig").strip()
    title, source, body = raw.split("\n\n", 2)
    url = source.removeprefix("Article URL: ").strip()
    match = URL_RE.fullmatch(url)
    if not title.startswith("# ") or source != "Article URL: " + url or not match or not body.strip():
        raise ValueError(f"Invalid title, source or body in {path.name}")
    header = f"{title}\n\n{source}\n\n"
    budget = LIMIT - len(header.split())
    group, size = [], 0
    for block in blocks(body):
        words = len(block.split())
        if words > budget:
            raise ValueError(f"Split the oversized Markdown block in {path.name} before upload")
        if group and size + words > budget:
            yield make_part(path, match[1], url, header, group)
            group, size = [], 0
        group.append(block)
        size += words
    if group:
        yield make_part(path, match[1], url, header, group)


def make_part(path, article_id, url, header, group):
    text = header + "\n\n".join(group) + "\n"
    digest = hashlib.sha256(text.encode()).hexdigest()[:20]
    return Part(path.name, article_id, url, f"kepler-{article_id}-{digest}.md", text)


def load_parts(folder=ROOT / "content"):
    parts, seen = [], set()
    for path in sorted(folder.glob("*.md")):
        chunks = list(split_article(path))
        if not chunks or chunks[0].article_id in seen:
            raise ValueError(f"Empty or duplicate article in {path.name}")
        seen.add(chunks[0].article_id)
        parts.extend(chunks)
    if len(seen) < 30 or YOUTUBE not in seen:
        raise ValueError("Expected at least 30 different articles including the YouTube guide.")
    if len({p.name for p in parts}) != len(parts):
        raise ValueError("Duplicate chunks detected. Review the source Markdown.")
    return parts
