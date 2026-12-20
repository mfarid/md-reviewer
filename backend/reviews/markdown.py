"""Validate the browser's zero-based, half-open ranges against top-level tokens."""
import re

from markdown_it import MarkdownIt
from rest_framework.exceptions import ValidationError

parser = MarkdownIt("commonmark", {"html": False, "maxNesting": 20}).enable(["table", "strikethrough"])
prefix = re.compile(r"^\[([A-Za-z0-9_-]+)\]\s+")


def index_source(source, filename):
    lines = source.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    tokens = parser.parse(source)
    headings = [
        (int(t.tag[1]), t.map[0], t.map[1], tokens[i + 1].content.strip())
        for i, t in enumerate(tokens)
        if t.type == "heading_open" and t.level == 0
    ]
    first_line = next(line.strip() for line in lines if line.strip())
    title, start = "", 0
    if headings and headings[0][0] == 1 and not any(line.strip() for line in lines[:headings[0][1]]):
        _, _, start, title = headings.pop(0)
        if not any(line.strip() for line in lines[start:]):
            # A title alone is still commentable.
            return (title or filename or first_line)[:240], [("Document", 0, len(lines))]
    title = (title or filename or first_line)[:240]
    level = 2 if any(h[0] == 2 for h in headings) else min((h[0] for h in headings), default=0)
    units = [(a, prefix.sub("", label) or "Untitled section")
             for depth, a, _, label in headings if depth == level]
    if not units or any(line.strip() for line in lines[start:units[0][0]]):
        units.insert(0, (start, "Introduction" if units else "Document"))
    if len(units) > 5000:
        raise ValidationError("Use a document with 5,000 sections or fewer.")
    ends = [a for a, _ in units[1:]] + [len(lines)]
    return title, [(label, a, b) for (a, label), b in zip(units, ends)]


def normalize(source):
    return source.replace("\r\n", "\n").replace("\r", "\n")


def paragraphs(source, limit=500):
    lines = normalize(source).split("\n")
    return {
        token.map[0]: "\n".join(lines[token.map[0]:token.map[1]])[:limit]
        for token in parser.parse(source)
        if token.type == "paragraph_open" and token.map
    }
