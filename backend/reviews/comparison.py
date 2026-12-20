"""Pure comparison of verified, zero-based, half-open Markdown sections."""
from collections import Counter, defaultdict
from dataclasses import dataclass

from .markdown import normalize, parser, prefix


@dataclass(frozen=True)
class Unit:
    key: tuple
    hierarchy: tuple
    text: str


class Structure:
    def __init__(self, source, ranges):
        lines = normalize(source).split("\n")
        tokens = parser.parse(source)
        headings = {}
        parents = []
        self.paragraphs = {}
        self.by_section = defaultdict(dict)
        starts = {a for a, _ in ranges}
        for i, token in enumerate(tokens):
            if token.type == "paragraph_open" and token.map:
                a, b = token.map
                self.paragraphs[a] = (b, "\n".join(lines[a:b]))
            if token.type != "heading_open" or token.level or not token.map:
                continue
            a = token.map[0]
            level = int(token.tag[1])
            name = tokens[i + 1].content.strip()
            # A leading document title is separate metadata, not a review unit.
            if a < ranges[0][0]:
                continue
            while parents and parents[-1][0] >= level:
                parents.pop()
            if a in starts:
                match = prefix.match(name)
                path = tuple(parents) + ((level, name),)
                key = ("id", match[1]) if match else ("path", path)
                headings[a] = key, (tuple(parents), level)
            parents.append((level, name))

        self.units = []
        self.context = {}
        for index, (a, b) in enumerate(ranges):
            key, hierarchy = headings.get(a, (("prefix",), ()))
            # Include original line terminators, in particular the final newline.
            text = "\n".join(lines[a:b]) + ("\n" if b < len(lines) else "")
            self.units.append(Unit(key, hierarchy, text))
            for line in range(a, b):
                if line not in self.paragraphs:
                    continue
                end, paragraph = self.paragraphs[line]
                self.by_section[index][line] = paragraph
                before = next((lines[j] for j in range(line - 1, a - 1, -1) if lines[j].strip()), None)
                after = next((lines[j] for j in range(end, b) if lines[j].strip()), None)
                self.context[line] = (before, after)

    def locate(self, section, original, line):
        """A quotation can survive inside a paragraph that gained more text."""
        if line not in original.context:
            return None
        quote = original.paragraphs[line][1][:500]
        candidates = []
        for start, paragraph in self.by_section[section].items():
            offset = paragraph.find(quote)
            if offset < 0:
                continue
            if paragraph.find(quote, offset + 1) >= 0:
                return None
            candidates.append(start)
        if len(candidates) > 1:
            before, after = original.context[line]
            candidates = [j for j in candidates if
                          (before is None or self.context[j][0] == before) and
                          (after is None or self.context[j][1] == after)]
        return candidates[0] if len(candidates) == 1 else None


def reversals(indices):
    """Flag both sides of every inversion among matched units in linear time."""
    moved = set()
    largest = -1
    for i in indices:
        if i < largest:
            moved.add(i)
        largest = max(largest, i)
    smallest = float("inf")
    for i in reversed(indices):
        if i > smallest:
            moved.add(i)
        smallest = min(smallest, i)
    return moved


def compare(old, new, previous_title, title, approved):
    counts = [Counter(unit.key for unit in doc.units) for doc in (old, new)]
    unique = {unit.key: i for i, unit in enumerate(old.units)
              if all(group[unit.key] == 1 for group in counts)}
    ambiguous = {key for group in counts for key, n in group.items() if n > 1}
    matches = [unique.get(u.key) for u in new.units]
    shared = [i for i in matches if i is not None]
    moved = reversals(shared)
    changes = []
    for unit, i in zip(new.units, matches):
        changed = i is not None and old.units[i].text != unit.text
        relocated = i is not None and (i in moved or unit.hierarchy != old.units[i].hierarchy)
        changes.append({
            "previous": i, "changed": changed, "moved": relocated,
            "inherited": i in approved and not changed and not relocated,
        })
    return {
        "sections": changes, "removed": sorted(set(range(len(old.units))) - set(shared)),
        "title_changed": previous_title != title,
        "duplicate_ids": sorted(key[1] for key in ambiguous if key[0] == "id"),
        "ambiguous_paths": any(key[0] == "path" for key in ambiguous),
    }


def analyze(base, data):
    sections = list(base.sections.all())
    old = Structure(base.source, [(s.start, s.end) for s in sections])
    new = Structure(data["source"], [(a, b) for _, a, b in data["sections"]])
    report = compare(old, new, base.title, data["title"], {s.ordinal for s in sections if s.reviewed})
    return report, sections, old, new
