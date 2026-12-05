"""One Markdown layout for tier lists, including optional local comparisons."""
from .bands import ORDER


def split_bands(rows, grade):
    """Keep the caller's score order within each tier band."""
    groups = {mark: [] for mark in reversed(ORDER)}
    for row in rows:
        groups[grade(row).partition("（")[0]].append(row)
    return groups


def anchor(prefix, mark):
    suffix = mark.lower().replace("-", "-minus").replace("+", "-plus")
    return f"{prefix}-{suffix}"


def navigation(groups, prefix, page=""):
    labels = []
    for mark, group in groups.items():
        label = f"{mark} {len(group)}"
        labels.append(f"[{label}]({page}#{anchor(prefix, mark)})" if group else label)
    return "　·　".join(labels)


def sections(groups, render, *, prefix=None):
    lines = []
    if prefix:
        lines.extend([navigation(groups, prefix), ""])
    for mark, group in groups.items():
        if not group:
            continue
        if prefix:
            lines.extend([f'<a name="{anchor(prefix, mark)}"></a>', ""])
        lines.extend([f"#### {mark} 档（{len(group)} 项）", "", *render(group), ""])
    return lines[:-1]
