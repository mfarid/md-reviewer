"""Line coverage is derived from the current Markdown and saved placements."""
from django.core.cache import cache
from django.db.models import F, Prefetch

from .markdown import normalize, parser
from .models import Comment, Section, Snapshot


def line_counts(source, sections, placements):
    """Count each nonblank reviewable source line once, including multiline paragraphs."""
    lines = normalize(source).split("\n")
    # Bits represent eligible, reviewed, and commented lines respectively.
    flags = bytearray(len(lines))
    for start, end, reviewed in sections:
        for i in range(start, end):
            if lines[i].strip():
                flags[i] = 3 if reviewed else 1
    anchors = {line for line in placements if line is not None}
    if anchors:
        for token in parser.parse(source):
            if token.type == "paragraph_open" and token.map and token.map[0] in anchors:
                for i in range(*token.map):
                    if flags[i]:
                        flags[i] |= 4
    both = flags.count(7)
    covered = flags.count(3) + flags.count(5) + both
    return {
        "total": covered + flags.count(1),
        "reviewed": flags.count(3) + both,
        "commented": flags.count(5) + both,
        "covered": covered,
    }


def attach_coverage(documents):
    # Only derived counts are cached. Decisions, comments and revisions bump
    # the document counter. Drafts and navigation never affect coverage.
    keys = {d.pk: f"coverage:{d.pk}:{d.counter}" for d in documents}
    found = cache.get_many(keys.values())
    missing = [pk for pk, key in keys.items() if key not in found]
    if missing:
        versions = Snapshot.objects.filter(
            document_id__in=missing, number=F("document__active_number")
        ).only("source", "document_id").prefetch_related(
            Prefetch("sections", queryset=Section.objects.only("snapshot_id", "start", "end", "reviewed")),
            Prefetch("comments", queryset=Comment.objects.only("snapshot_id", "placed_line")),
        )
        for version in versions.iterator(chunk_size=12):
            key = keys[version.document_id]
            found[key] = line_counts(
                version.source,
                ((s.start, s.end, s.reviewed) for s in version.sections.all()),
                (c.placed_line for c in version.comments.all()),
            )
            cache.set(key, found[key])
    for doc in documents:
        doc.coverage = found.get(keys[doc.pk])
