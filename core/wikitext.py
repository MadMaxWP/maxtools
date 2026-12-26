import re
from urllib.parse import quote

import mwparserfromhell
from mwparserfromhell.nodes import Comment, ExternalLink, HTMLEntity, Tag, Template, Text, Wikilink

from core.wiki import enwiki, page_url

# people often write WP:GNG without a link
shortcut = re.compile(r"\b((?:WP|MOS|Wikipedia):[A-Za-z0-9_:/#-]*[A-Za-z0-9])")


# wikitext as [text, link] pieces, the link is empty for plain text
def pieces(text, page=""):
    found = []

    def add(words, url=""):
        if words:
            if found and not url and not found[-1][1]:
                found[-1][0] += words
            else:
                found.append([words, url])

    def link(title):
        title = title.strip().lstrip(":")
        name, hash_, part = title.partition("#")
        return page_url(enwiki, name or page) + hash_ + quote(part.replace(" ", "_"))

    def plain(words):
        for i, part in enumerate(shortcut.split(words)):
            add(part, link(part) if i % 2 else "")

    def walk(code):
        for node in code.nodes:
            if isinstance(node, Text):
                plain(str(node))
            elif isinstance(node, Wikilink):
                title = str(node.title).strip()
                add(mwparserfromhell.parse(str(node.text)).strip_code() if node.text else title.lstrip(":"), link(title))
            elif isinstance(node, ExternalLink):
                url = str(node.url).strip()
                words = node.title.strip_code() if node.title else url
                add(words, url if url.startswith(("http://", "https://")) else "https:" + url if url.startswith("//") else "")
            elif isinstance(node, HTMLEntity):
                add(node.normalize())
            elif isinstance(node, Template):
                name = str(node.name).strip()
                first = str(node.get(1).value).strip() if node.has(1) else ""
                if name.lower() in ("u", "user", "ul", "noping", "ping") and first:
                    add(first, link("User:" + first))
                elif name.lower() in ("tl", "tlx") and first:
                    add("{{" + first + "}}", link("Template:" + first))
                elif name.lower() == "pb":
                    add(" ")
                else:
                    add("{{" + name + "}}", link("Template:" + name))
            elif isinstance(node, Tag):
                if str(node.tag).lower() == "br":
                    add(" ")
                elif node.contents:
                    walk(node.contents)
            elif not isinstance(node, Comment):
                add(str(node))

    walk(mwparserfromhell.parse(re.sub(r"\s+", " ", text).strip()))
    return found
