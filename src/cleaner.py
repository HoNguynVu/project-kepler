"""Turn the public article body into the Markdown format used by Kepler."""
import re
from html import escape
from urllib.parse import unquote
from uuid import uuid4

from bs4 import BeautifulSoup
from markdownify import MarkdownConverter


class Converter(MarkdownConverter):
    def convert_pre(self, el, text, parent_tags):
        for br in el.find_all("br"):
            br.replace_with("\n")
        code = el.get_text().strip("\n")
        lang = ""
        if code.lstrip().startswith(("mutation", "query")):
            lang = "graphql"
        elif code.lstrip().startswith("<"):
            lang = "html"
        elif el.code:
            for cls in el.code.get("class", []):
                if re.fullmatch(r"language-[a-zA-Z0-9_+-]+", cls):
                    lang = cls.removeprefix("language-")
                    break
        fence = "`" * max(3, 1 + max(map(len, re.findall(r"`+", code)), default=0))
        self.fences.append(f"{fence}{lang}\n{code}\n{fence}")
        return f"\n\n{self.token}{len(self.fences)-1}END\n\n"

    def convert_img(self, el, text, parent_tags):
        if not el.get("src"):
            return el.get("alt", "")
        alt = " ".join(el.get("alt", "").split()).replace("[", r"\[").replace("]", r"\]")
        return f"![{alt}]({el['src']})"

    def convert_a(self, el, text, parent_tags):
        if el.get("name") and not el.get("href"):
            return f'<a id="{escape(unquote(el["name"]), quote=True)}"></a>' + text
        return super().convert_a(el, text, parent_tags)


def convert(article):
    soup = BeautifulSoup(article["body"], "html.parser")
    for el in soup.select("script,style,nav,footer,form,aside.ad,.advertisement,[role=navigation],.ads,.ad"):
        el.decompose()
    for el in soup.select("iframe[src],video[src]"):
        link = soup.new_tag("a", href=el["src"])
        link.string = el.get("title") or "Watch the video"
        el.replace_with(link)
    for table in soup.select("table"):
        if table.tr and len(table.tr.select("td,th")) == 1:
            note = soup.new_tag("blockquote")
            for cell in table.select("td"):
                part = soup.new_tag("div")
                part.extend(list(cell.contents))
                note.append(part)
            table.replace_with(note)
    # Preserve named targets linked from an article's table of contents.
    for ref in soup.select('a[href^="#"]'):
        name = unquote(ref["href"][1:])
        target = soup.find(id=name) if name else None
        if target and not soup.find("a", attrs={"name": name}):
            target.insert_before(soup.new_tag("a", attrs={"name": name}))
    for anchor in soup.select("a[name]"):
        heading = anchor.find_parent(["h2", "h3", "h4"])
        if heading:
            heading.insert_before(anchor.extract())
    for tag in soup.select("p,li,h2,h3,h4,h5,h6"):
        if not tag.get_text(strip=True) and not tag.select("img,a,code,pre"):
            tag.decompose()
    renderer = Converter(heading_style="ATX", bullets="-", table_infer_header=True,
                         autolinks=False, escape_underscores=False)
    # Protect blank lines inside code while collapsing layout whitespace.
    renderer.fences = []
    renderer.token = "KEPLER" + uuid4().hex
    md = renderer.convert_soup(soup)
    md = re.sub(r"\n{3,}", "\n\n", md.strip())
    for index, value in enumerate(renderer.fences):
        md = md.replace(f"{renderer.token}{index}END", value)
    if not md:
        raise ValueError(f"Empty article body for {article['id']}")
    return f"# {article['title'].strip()}\n\nArticle URL: {article['html_url']}\n\n{md}\n"
