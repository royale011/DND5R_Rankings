"""Build review entry guardrails and complete, reproducible reading copies.

Only maintained skill instructions are bundled. Rules corpora, private reviews,
historical notes, executable code and measured data remain external evidence.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import sys
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parents[1]
SKILLS = Path(".codex/skills")
OFFICIAL = "official-dnd-ranking-review"
PROFILES = (
    OFFICIAL,
    "homebrew-dnd-ranking-review",
    "strixhaven-ua-ranking-review",
    "theurgy-ua-ranking-review",
)
CORE = SKILLS / OFFICIAL / "references/review-core.md"
START = "<!-- review-core:start -->"
END = "<!-- review-core:end -->"
LINK = re.compile(r"(?<!!)\[([^\]\n]+)\]\(([^\s)]+)\)")


def rebase_links(text: str, source: Path, destination: Path) -> str:
    """Keep links tied to their authoritative source when moving prose."""
    def replace(match: re.Match[str]) -> str:
        label, href = match.groups()
        parts = urlsplit(href)
        if parts.scheme or parts.netloc or href.startswith("/"):
            return match.group(0)
        target = source if not parts.path else source.parent / unquote(parts.path)
        relative = Path(os.path.relpath(target, destination.parent)).as_posix()
        suffix = ("?" + parts.query if parts.query else "")
        suffix += ("#" + parts.fragment if parts.fragment else "")
        return f"[{label}]({relative.replace(' ', '%20')}{suffix})"

    # Code examples retain their original spelling and working-directory meaning.
    fence = None
    output = []
    for line in text.splitlines(keepends=True):
        marker = re.match(r"\s*(`{3,}|~{3,})", line)
        if marker:
            token = marker.group(1)
            if fence is None:
                fence = token
            elif token[0] == fence[0] and len(token) >= len(fence):
                fence = None
            output.append(line)
        else:
            output.append(line if fence else LINK.sub(replace, line))
    return "".join(output)


def entry_text(root: Path, profile: str) -> str:
    path = SKILLS / profile / "SKILL.md"
    text = (root / path).read_text(encoding="utf-8")
    if text.count(START) != 1 or text.count(END) != 1:
        raise ValueError(f"{path}: expected one core marker pair")
    before, rest = text.split(START)
    _, after = rest.split(END)
    core = (root / CORE).read_text(encoding="utf-8").rstrip()
    core = re.sub(r"^# ", "## ", core, count=1)
    return before + START + "\n" + rebase_links(core, CORE, path) + "\n" + END + after


def sources(root: Path, profile: str) -> list[Path]:
    """Explicit skill ownership avoids following public/private routing links."""
    result = [SKILLS / profile / "SKILL.md"]
    owners = [profile]
    if profile != OFFICIAL:
        owners.append(OFFICIAL)
        if profile != "homebrew-dnd-ranking-review":
            result.append(SKILLS / OFFICIAL / "SKILL.md")
    for owner in owners:
        directory = SKILLS / owner / "references"
        # Historical/nested archives are not active instructions. Fail if a new
        # nested normative link would silently escape the explicit bundle scope.
        result.extend(sorted(p.relative_to(root) for p in (root / directory).iterdir()
                             if p.is_file() and p.suffix in {".md", ".json"}
                             and p.relative_to(root) != CORE))
    return list(dict.fromkeys(result))


def checked_sources(root: Path, paths: list[Path], entries: dict[Path, str]) -> dict[Path, str]:
    """Validate the exact text that will be hashed and bundled, including the new core."""
    included = set(paths) | {CORE}
    for path in included:
        if (root / path).resolve() != root.resolve() / path:
            raise ValueError(f"{path}: normative sources must not redirect through symlinks")
    texts = {p: entries[p] if p in entries else (root / p).read_text(encoding="utf-8") for p in paths}
    for source, text in texts.items():
        if source.suffix != ".md":
            continue
        for _, href in LINK.findall(text):
            parts = urlsplit(href)
            if parts.scheme or parts.netloc or not parts.path:
                continue
            resolved = (root / source.parent / unquote(parts.path)).resolve()
            try:
                relative = resolved.relative_to(root.resolve())
            except ValueError:
                raise ValueError(f"{source}: link outside repository: {href}")
            # Raw documents outside skills are external evidence, not bundled.
            if not relative.is_relative_to(SKILLS):
                continue
            if not resolved.is_file():
                raise ValueError(f"{source}: missing skill reference: {href}")
            if relative.name == "SKILL.md":
                continue  # A route to a different review mode is not a dependency.
            if relative not in included:
                raise ValueError(f"{source}: unbundled skill reference: {href}")
    return texts


def source_title(path: Path, text: str) -> str:
    if path.name == "ranking-scale.json":
        return "量尺版本与顺序"
    heading = re.search(r"^# (.+)$", text, re.MULTILINE)
    title = heading.group(1).strip() if heading else path.name
    return title.replace("[", r"\[").replace("]", r"\]")


def bundle(root: Path, profile: str, output: Path, entries: dict[Path, str]) -> tuple[str, dict]:
    texts = checked_sources(root, sources(root, profile), entries)
    inputs = []
    inputs_by_path = {CORE: (root / CORE).read_text(encoding="utf-8"), **texts}
    for path, text in inputs_by_path.items():
        inputs.append({"path": path.as_posix(), "sha256": hashlib.sha256(text.encode()).hexdigest()})
    fingerprint = hashlib.sha256(json.dumps(inputs, ensure_ascii=False, sort_keys=True).encode()).hexdigest()
    result = [
        f"# {profile}：完整展开版\n\n",
        "<!-- Generated by tools/build_review_skill_bundles.py; do not edit. -->\n\n",
        f"规范指纹：`{fingerprint}`。这是现行入口与所需规范的阅读副本，不是另一套量尺。\n\n",
        "按本文件的入口确定任务范围，再读取对应原始规则与数据。后文保留各规范的适用条件；"
        "公开榜单与发布要求不适用于私有作品，只评设计不自动增加强度测算。"
        "文件中的规则语料、工作记录、程序和测量链接仍需按任务打开，未在此复制。\n\n",
        "本文件较长。确认工具已返回全部所需段落；截断时分段续读，不把加载文件名当作读取全文。"
        "全文装不进上下文时改用模块入口分步处理，不以省略证据来补齐评分。\n\n",
        "## 来源目录\n\n",
    ]
    for i, (path, text) in enumerate(texts.items(), 1):
        result.append(f"- [{source_title(path, text)}](#source-{i}) `{path.as_posix()}`\n")
    for i, (path, text) in enumerate(texts.items(), 1):
        if path.name == "SKILL.md" and text.startswith("---\n"):
            text = text.split("---\n", 2)[2]
        result.append(f'\n<a id="source-{i}"></a>\n\n---\n\n')
        source_link = Path(os.path.relpath(path, output.parent)).as_posix()
        result.append(f"来源：[{path.as_posix()}]({source_link})\n\n")
        if path.suffix == ".json":
            json.loads(text)
            result.append("```json\n" + text.rstrip() + "\n```\n")
        else:
            result.append(rebase_links(text, path, output).rstrip() + "\n")
    content = "".join(result)
    return content, {"profile": profile, "path": output.as_posix(), "inputs": inputs,
                     "source_fingerprint": fingerprint, "bytes": len(content.encode()),
                     "sha256": hashlib.sha256(content.encode()).hexdigest()}


def build(root: Path = ROOT) -> dict[Path, str]:
    entries = {SKILLS / p / "SKILL.md": entry_text(root, p) for p in PROFILES}
    artifacts = dict(entries)
    manifest = {"format": "review-skill-bundles-v1", "bundles": []}
    for profile in PROFILES:
        output = Path("docs/skill-bundles") / f"{profile}.md"
        content, record = bundle(root, profile, output, entries)
        artifacts[output] = content
        manifest["bundles"].append(record)
    artifacts[Path("docs/skill-bundles/manifest.json")] = json.dumps(manifest, ensure_ascii=False, indent=2) + "\n"
    return artifacts


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="fail if an entry or bundle is stale; write nothing")
    args = parser.parse_args()
    try:
        artifacts = build()
    except (OSError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    stale = []
    for path, text in artifacts.items():
        destination = ROOT / path
        if destination.is_file() and destination.read_text(encoding="utf-8") == text:
            continue
        stale.append(path)
        if not args.check:
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_text(text, encoding="utf-8", newline="\n")
    if args.check and stale:
        print("Outdated review skill artifacts:\n" + "\n".join(str(p) for p in stale), file=sys.stderr)
        return 1
    print(f"Review skill bundles: {'checked' if args.check else 'updated'} {len(PROFILES)} profiles; {len(stale)} changed files")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
