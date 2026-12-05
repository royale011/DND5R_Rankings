"""Read two public publications from Git (or an explicit WORKTREE) without running a simulation."""

from __future__ import annotations

import argparse
import csv
import difflib
import hashlib
import io
import json
import math
import re
import subprocess
from collections import Counter, defaultdict
from pathlib import Path, PurePosixPath

from ..storage import ROOT

PUBLICATION = "data/strength/formal-publication.json"
TABLE = "docs/work-notes/overall-percentiles/清单/公开全部分数.csv"
NOTES = "strength/reviews/formal-notes/"
ROUTES = ("身份", "路线", "Tier", "采用或对照")
CATEGORIES = {
    "score": "综合分",
    "band": "主档",
    "percentile": "百分位",
    "environment": "采用环境",
    "coverage": "阶段或路线增减",
    "measurements": "分项、两批分数或证据",
    "batch": "两批复核读数或分类",
    "review": "评语或设计",
    "sources": "名称、来源或路径",
    "other": "其他正文待核",
    "display": "仅展示或排版",
}
BOARDS = (
    "Rankings/README.md",
    "Rankings/构筑/README.md",
    "Rankings/法师/神圣奇术/README.md",
    "Rankings/血猎手/渎魂圣约（血猎手）.md",
    *(f"Rankings/Tier-{t}.md" for t in range(1, 5)),
    *(f"docs/work-notes/overall-percentiles/清单/T{t}-子职.md" for t in range(1, 5)),
    "docs/work-notes/overall-percentiles/清单/README.md",
    "docs/work-notes/overall-percentiles/清单/其他路线.md",
    "docs/weight-preview/index.html",
)


def git(*args):
    return subprocess.check_output(["git", "-C", str(ROOT), *args])


def resolve(ref):
    if ref == "WORKTREE":
        return ref
    return git("rev-parse", "--verify", "--end-of-options", f"{ref}^{{commit}}").decode().strip()


def safe(path):
    if (
        not path.startswith(
            (
                "Rankings/",
                NOTES,
                "docs/work-notes/overall-percentiles/清单/",
                "docs/weight-preview/",
                "data/strength/",
            )
        )
        or any(c in path for c in "\x00\r\n\\:")
        or ".." in PurePosixPath(path).parts
    ):
        raise ValueError(f"Non-public input path {path!r}")
    return path


def files(rev, names):
    """Read an explicit list, never an untracked directory or a private score bank."""
    if rev == "WORKTREE":
        for name in names:
            p = (ROOT / safe(name)).resolve()
            if not p.is_relative_to((ROOT / PurePosixPath(name).parts[0]).resolve()):
                raise ValueError("File leaves its public root")
            yield name, p.read_bytes().decode("utf-8-sig")
        return
    with subprocess.Popen(
        ["git", "-C", str(ROOT), "cat-file", "--batch"], stdin=subprocess.PIPE, stdout=subprocess.PIPE
    ) as proc:
        try:
            for name in names:
                proc.stdin.write(f"{rev}:{safe(name)}\n".encode())
                proc.stdin.flush()
                header = proc.stdout.readline().split()
                if len(header) != 3 or header[1] != b"blob":
                    raise ValueError(f"Missing public file at {rev}: {name}")
                raw = proc.stdout.read(int(header[2]))
                if proc.stdout.read(1) != b"\n":
                    raise ValueError(f"Incomplete Git object for {name}")
                yield name, raw.decode("utf-8-sig")
        finally:
            proc.stdin.close()
        if proc.wait():
            raise ValueError(f"Cannot read {rev}")


def number(value):
    n = float(value)
    if not math.isfinite(n):
        raise ValueError("Non-finite score")
    return n


def read_scores(text):
    rows = {}
    for r in csv.DictReader(io.StringIO(text)):
        key = tuple(r[k] for k in ROUTES)
        if key in rows:
            raise ValueError(("Duplicate score row", key))
        rows[key] = {
            "score": number(r["未舍入综合分"]),
            "band": r["综合档位"].partition("（")[0],
            "percentile": tuple(
                number(r[c]) for c in ("官方同阶P", "公开同阶P", "超出官方边界的有符号分差")
            ),
            "environment": r["环境"],
        }
    if not rows:
        raise ValueError("No score rows")
    return rows


def read_measurements(text):
    columns = (
        "A 批重算分",
        "B 批重算分",
        "冒险日 A 贡献pp",
        "冒险日 B 贡献pp",
        "岗位 A 贡献pp",
        "岗位 B 贡献pp",
        "固定伤害贡献pp",
        "固定受控题贡献pp",
        "实测等级数",
    )
    rows = {}
    for row in csv.DictReader(io.StringIO(text)):
        # A related book or build variant is a route, not an extra identity.
        identity, route = row["身份"], row["书目"]
        if route == "related":
            identity = identity.removesuffix(" [关联出版物]")
        elif route == "selective":
            identity = identity.removesuffix(" [选择性开放]")
        elif identity.startswith("["):
            identity, variant = json.loads(identity)
            if variant != route:
                raise ValueError("Mismatched build variant")
        key = (identity, route, row["Tier"])
        if key in rows:
            raise ValueError(("Duplicate paired evidence", key))
        rows[key] = {k: number(row[k]) for k in columns}
        rows[key]["不可替代性证据"] = row.get("不可替代性证据")
        rows[key]["review"] = {
            k: row.get(k)
            for k in (
                "A 批档位",
                "B 批档位",
                "两批复核",
                "同批 A 未舍入 P",
                "同批 A 档位",
                "同批 B 未舍入 P",
                "同批 B 档位",
            )
        }
    if not rows:
        raise ValueError("No paired evidence")
    return rows


def prose(text, edition=None):
    """Strip only known generated fields. Keep unrecognized text for manual review."""
    text = text.replace("\r\n", "\n")
    if edition:
        # Only the signed release directory in a relative score-table link is generated.
        # Keep the path, filename, anchor, caption and links to any other edition visible.
        text = re.sub(
            r"(\]\((?:\.\./)+data/strength/score-tables/)" + re.escape(edition) + r"/",
            r"\1@edition/",
            text,
        )
    text = re.sub(
        r"(?ms)^<!-- strength_leaderboards:start -->.*?^<!-- strength_leaderboards:end -->", "", text
    )
    text = re.sub(r"(?ms)^## 目录\n.*?(?=^## |\Z)", "", text)
    text = re.sub(r"(?ms)^## 两批复核\n.*?(?=^<!-- (?:overall_bands|percentile_reference):)", "", text)
    text = re.sub(
        r"(?m)^<!-- (?:strength_edition|scale_version|overall_bands|percentile_reference|published_tier_count): [^>\n]+-->\n",
        "",
        text,
    )
    text = re.sub(
        r"(?m)^(\| Tier [1-4]（[^）]+） \| )[^|\n]+ \| \d+\.\d{3} \| P\d+\.\d \| [^|\n]+ \|", r"\1", text
    )
    text = re.sub(
        r"(?<=\| )(?:EX|[DSABC][+-]?)(?:（[^）\n]+）)? · \d+\.\d{3} · P\d+\.\d(?:（[^）\n]*）)?(?= \|)",
        "<score>",
        text,
    )
    sections = defaultdict(list)
    title = "前言"
    for line in text.splitlines():
        if line.startswith("## "):
            title = line[3:].strip()
        elif line.strip():
            sections[title].append(line.rstrip())
    return dict(sections)


def check_display(documents, scores, expected):
    """A stale displayed score must not pass as a harmless template change."""
    pattern = re.compile(r"^\| Tier ([1-4])（[^）]+） \| ([^|]+) \| (\d+\.\d{3}) \| P(\d+\.\d) \|", re.M)
    seen = set()
    for identity, text in documents.items():
        for t, grade, value, position in pattern.findall(text):
            key = (identity, "原稿主线" if identity.startswith("build:") else "原书", t, "采用")
            row = scores[key]
            actual = (grade.partition("（")[0], value, position)
            wanted = (row["band"], f"{row['score']:.3f}", f"{row['percentile'][0]:.1f}")
            if key in seen or actual != wanted:
                raise ValueError(("Duplicate or stale displayed rating", key, actual, wanted))
            seen.add(key)
    if len(seen) != expected:
        raise ValueError(("Incomplete signed tier tables", len(seen), expected))


def snapshot(ref):
    rev = resolve(ref)
    info = json.loads(dict(files(rev, [PUBLICATION]))[PUBLICATION])
    paths = info["verified_files"]
    if (
        not info.get("complete")
        or not paths
        or len(paths) != len(set(paths.values()))
        or len(paths) != info["roster"]
    ):
        raise ValueError(("Incomplete publication", rev))
    if any(not p.startswith("Rankings/") or not p.endswith(".md") for p in paths.values()):
        raise ValueError("Unexpected review path")
    note_list = (
        git("ls-files", "--cached", "--others", "--exclude-standard", "-z", "--", NOTES)
        if rev == "WORKTREE"
        else git("ls-tree", "-r", "--name-only", "-z", rev, "--", NOTES)
    )
    names = [p for p in note_list.decode().split("\0") if p.endswith(".json")]
    observations = "data/strength/repeatability/" + info["edition"] + "/两批复算.csv"
    content = dict(files(rev, [TABLE, observations, *names, *paths.values(), *BOARDS]))
    notes = {}
    for name in names:
        for row in json.loads(content[name]):
            k = row["identity"]
            if k in notes:
                raise ValueError(("Duplicate author record", k))
            notes[k] = row
    scores = read_scores(content[TABLE])
    measurements = read_measurements(content[observations])
    if not (set(paths) == set(notes) == {k[0] for k in scores} == {k[0] for k in measurements}):
        raise ValueError(("Unmatched identities", rev))
    if len(scores) != 2 * (info["stage_scores"] + info["alternate_shelf_stages"]) or len(
        measurements
    ) * 2 != len(scores):
        raise ValueError(("Incomplete stage data", rev))
    # Both environments must exist once per route. Never silently lose one side.
    for key in scores:
        k, route, t, side = key
        if (
            side not in {"采用", "对照"}
            or (k, route, t, "采用" if side == "对照" else "对照") not in scores
        ):
            raise ValueError(("Missing score counterpart", rev, key))
    documents = {k: content[v] for k, v in paths.items()}
    check_display(documents, scores, info["stage_scores"])
    return dict(
        rev=rev,
        version={k: info.get(k) for k in ("edition", "score_format", "band_policy", "reference")},
        paths=paths,
        notes=notes,
        scores=scores,
        measurements=measurements,
        documents=documents,
        boards={n: hashlib.sha256(content[n].replace("\r\n", "\n").encode()).hexdigest() for n in BOARDS},
    )


def compare(a, b):
    """Changes can overlap. Display-only is reserved for otherwise unchanged identities."""
    changes = defaultdict(lambda: defaultdict(list))
    paths = [set(x["paths"]) for x in (a, b)]
    for field, fields in (
        ("scores", ("score", "band", "percentile", "environment")),
        ("measurements", None),
    ):
        left, right = a[field], b[field]
        for key in sorted(left.keys() | right.keys()):
            k = key[0]
            if key not in left or key not in right:
                changes[k]["coverage"].append([field, *key[1:], "新增" if key in right else "移除"])
                continue
            x, y = left[key], right[key]
            if fields:
                for name in fields:
                    if x[name] != y[name]:
                        changes[k][name].append([*key[1:], x[name], y[name]])
            elif x != y:
                if x["review"] != y["review"]:
                    changes[k]["batch"].append([*key[1:], x["review"], y["review"]])
                delta = {f: [x[f], y[f]] for f in x if f != "review" and x[f] != y[f]}
                if delta:
                    changes[k]["measurements"].append([*key[1:], delta])
    rewritten = 0
    for k in sorted(paths[0] & paths[1]):
        if a["paths"][k] != b["paths"][k]:
            changes[k]["sources"].append(["path", a["paths"][k], b["paths"][k]])
        u, v = a["notes"][k], b["notes"][k]
        for f in sorted(u.keys() | v.keys()):
            if u.get(f) == v.get(f):
                continue
            category = "sources" if f in ("sources", "title", "path") else "review"
            if f == "tiers":
                for t in sorted(u[f].keys() | v[f].keys()):
                    if u[f].get(t) != v[f].get(t):
                        changes[k][category].append(["T" + t, u[f].get(t), v[f].get(t)])
            else:
                changes[k][category].append([f, u.get(f), v.get(f)])
        old, new = a["documents"][k], b["documents"][k]
        if old == new:
            continue
        rewritten += 1
        x, y = prose(old, a["version"].get("edition")), prose(new, b["version"].get("edition"))
        for title in sorted(x.keys() | y.keys()):
            if x.get(title) == y.get(title):
                continue
            delta = list(difflib.unified_diff(x.get(title, []), y.get(title, []), n=1, lineterm=""))
            category = (
                "review"
                if title
                in {
                    "详细评价",
                    "定位与规则依据",
                    "队伍定位摘要",
                    "综合评分",
                    "设计相关评分",
                    "开放改进问题",
                }
                else "other"
            )
            changes[k][category].append([title, delta])
        if not changes.get(k):
            changes[k]["display"].append(b["paths"][k])
    counts = Counter(c for group in changes.values() for c in group)
    return dict(
        before=a["rev"],
        after=b["rev"],
        versions=[a["version"], b["version"]],
        added=sorted(paths[1] - paths[0]),
        removed=sorted(paths[0] - paths[1]),
        changed_documents=rewritten,
        counts={k: counts[k] for k in CATEGORIES},
        boards=sorted(k for k in BOARDS if a["boards"][k] != b["boards"][k]),
        changes=dict(sorted(changes.items())),
    )


def markdown(report):
    lines = [
        "## 公开评测版本差异",
        "",
        f"比较 {report['before'][:12]} → {report['after'][:12]}。",
        f"新增身份 {len(report['added'])}，移除身份 {len(report['removed'])}，原有评测文件变动 {report['changed_documents']} 篇，独立榜页及预览变动 {len(report['boards'])} 份。",
        "",
        "| 变化 | 身份数 |",
        "|---|---:|",
    ]
    lines += [f"| {title} | {report['counts'][key]} |" for key, title in CATEGORIES.items()]
    lines += ["", "各类按身份去重，可能重叠。仅展示或排版与其他类别互斥。"]
    for field in ("edition", "score_format", "band_policy", "reference"):
        before, after = (v.get(field) for v in report["versions"])
        if before != after:
            lines.extend(["", f"- {field}　{escape(before or '未登记')} → {escape(after or '未登记')}"])
    for k in ("score", "band", "percentile", "environment"):
        delta = [(identity, x) for identity, fields in report["changes"].items() for x in fields.get(k, [])]
        if not delta:
            continue
        adopted = sum(x[2] == "采用" for _, x in delta)
        lines.extend(
            ["", f"### {CATEGORIES[k]}变化 · 采用 {adopted} 行，分环境对照 {len(delta) - adopted} 行", ""]
        )
        for identity, (route, t, role, old, new) in delta[:8]:
            if k == "percentile":
                old, new = (f"官方 {p:.6g} / 公开 {q:.6g} / 越界 {g:.6g}" for p, q, g in (old, new))
            lines.append(
                f"- {escape(identity)} · {escape(route)} T{escape(t)} {escape(role)}，{escape(old)} → {escape(new)}"
            )
    for k in ("added", "removed"):
        if report[k]:
            lines += [
                "",
                ("新增" if k == "added" else "移除") + "身份示例　" + "、".join(map(escape, report[k][:8])),
            ]
    for k in ("review", "sources", "coverage", "measurements", "batch", "other"):
        examples = [escape(identity) for identity, x in report["changes"].items() if k in x]
        if examples:
            lines += ["", CATEGORIES[k] + "示例　" + "、".join(examples[:8])]
    if report["boards"]:
        lines += ["", "### 独立榜页与调权预览", "", *["- " + escape(name) for name in report["boards"]]]
    lines += ["", "每类最多列八个身份或行示例。完整的新旧值和评语差异可用命令的 --json 选项导出。"]
    return "\n".join(lines)


def escape(x):
    import html

    return (
        html.escape(str(x).replace("\n", " ").replace("\r", " "))
        .replace("|", "&#124;")
        .replace("[", "&#91;")
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base", help="Earlier published Git revision")
    parser.add_argument("target", nargs="?", default="HEAD", help="Git revision or WORKTREE")
    parser.add_argument("--json", type=Path, help="Save the complete per-identity comparison")
    opts = parser.parse_args()
    report = compare(snapshot(opts.base), snapshot(opts.target))
    if opts.json:
        opts.json.parent.mkdir(exist_ok=True, parents=True)
        opts.json.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf8")
    print(markdown(report))


if __name__ == "__main__":
    main()
