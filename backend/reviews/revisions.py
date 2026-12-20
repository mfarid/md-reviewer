"""Compute one trusted plan for both read-only preview and atomic commit."""
import uuid
from functools import lru_cache

from .comparison import Structure, analyze
from .models import Comment, ReviewItem, Snapshot


def plan(base, data):
    report, previous, old, new = analyze(base, data)
    destinations = {previous[m["previous"]].id: i for i, m in enumerate(report["sections"])
                    if m["previous"] is not None}

    @lru_cache(maxsize=4)
    def original(version_id):
        if version_id == base.pk:
            return old
        version = Snapshot.objects.get(document_id=base.document_id, pk=version_id)
        return Structure(version.source, list(version.sections.values_list("start", "end")))

    placements = []
    # A section-level comment has no exact quote. Preserve it for manual placement.
    for c in base.comments.filter(resolved=False).select_related("origin"):
        target = destinations.get(c.section_id)
        removed = c.removed_from_id
        line = None
        if target is None:
            removed = c.section_id or removed
        elif c.line is not None and c.quote:
            line = new.locate(target, original(c.origin.snapshot_id), c.line)
        placements.append((c, target if line is not None else None, line, removed))
    report["unplaced"] = sum(i is None for _, i, _, _ in placements)
    report["reattached"] = len(placements) - report["unplaced"]
    return report, previous, placements


def carry_forward(base, version, sections, report, previous, placements):
    version.comparison = report
    inherited = []
    focus = []
    for i, match in enumerate(report["sections"]):
        if match["inherited"]:
            inherited.append(i)
        if match["changed"] or match["moved"] or match["previous"] is None:
            focus.append(i)
    if focus:
        version.position = {"index": focus[0], "filter": "changed"}
    elif len(inherited) < len(sections):
        version.position = {"index": next(i for i, m in enumerate(report["sections"]) if not m["inherited"]),
                            "filter": "all"}
    version.save(update_fields=["comparison", "position"])
    version.sections.filter(ordinal__in=inherited).update(reviewed=True)
    Comment.objects.bulk_create([
        Comment(snapshot=version, origin_id=c.origin_id, body=c.body, kind=c.kind,
                request_id=uuid.uuid4(), quote=c.quote, line=c.line, placed_line=line,
                section=sections[i] if i is not None else None, removed_from_id=removed)
        for c, i, line, removed in placements
    ])
    # Advancing again must not hide a deletion that nobody has checked yet.
    items = [ReviewItem(snapshot=version, previous_id=item.previous_id, old_section_id=item.old_section_id)
             for item in base.review_items.filter(acknowledged=False)]
    items.extend(ReviewItem(snapshot=version, previous=base, old_section=previous[i])
                 for i in report["removed"])
    if report["title_changed"]:
        items.append(ReviewItem(snapshot=version, previous=base))
    ReviewItem.objects.bulk_create(items)
