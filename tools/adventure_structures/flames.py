"""Collect sampled stacks only. Do not export source locations or command lines."""

import json
import lzma
import sys
from collections import Counter
from pathlib import Path

from flame import name
from strength.adventure.chain_catalog import require
from strength.adventure.validation import encode
from strength.storage import ROOT


def profile(path, count):
    samples = Counter()
    files = list(path.glob("*.cpuprofile"))
    require(len(files) == count, "missing process")
    for f in files:
        d = json.loads(f.read_bytes())
        names = {n["id"]: name(n["callFrame"]) for n in d["nodes"]}
        parents = {k: n["id"] for n in d["nodes"] for k in n.get("children", [])}
        for leaf, n in Counter(d["samples"]).items():
            stack = []
            while leaf:
                value = names[leaf]
                if value != "(root)":
                    stack.append(value)
                leaf = parents.get(leaf)
            samples[tuple(reversed(stack)) or ("system",)] += n
    ids = sorted({t for s in samples for t in s})
    index = {x: i for i, x in enumerate(ids)}
    own = Counter()
    total = Counter()
    for stack, n in samples.items():
        own[stack[-1]] += n
        for h in set(stack):
            total[h] += n
    print(
        path.name,
        len(samples),
        samples.total(),
        [(k, round(v * 100 / samples.total(), 2)) for k, v in total.most_common(6)],
        flush=True,
    )
    return {
        "functions": ids,
        "paths": [
            [n, *[index[t] for t in stack]] for stack, n in sorted(samples.items())
        ],
        "total": samples.total(),
        "profiles": count,
    }


def collect(root, out):
    data = [
        {
            "4C": profile(root / "gate" / ("second-" + mode), 3),
            "2E": profile(root / location, 52),
        }
        for mode, location in [("base", "prof/2E"), ("sparse", "field/samples-viewpro")]
    ]
    # Context only. There is no matched after profile for these two trials.
    other = {k: profile(root / "field" / ("profile-" + k), 16) for k in ("2A", "3A")}
    (out / "stacks.json.xz").write_bytes(
        lzma.compress(encode({"compare": data, "others": other}), preset=2)
    )


def render(out):
    data = json.loads(lzma.decompress((out / "stacks.json.xz").read_bytes()))
    for group in [*data["compare"], data["others"]]:
        for k, item in group.items():
            require(
                sum(r[0] for r in item["paths"]) == item["total"]
                and all(
                    0 <= i < len(item["functions"])
                    for row in item["paths"]
                    for i in row[1:]
                ),
                k,
            )
    template = (ROOT / "tools/adventure_sight/flame.html.in").read_text(
        encoding="utf-8"
    )
    template = (
        template.replace(
            "两道冒险日　·　16 个物理核心　·　固定队友",
            "两段实际任务　·　V8 调用栈采样",
        )
        .replace("处理一次行动的时间花在哪里", "更新位置和读取情报花了多少时间")
        .replace("2A　城镇", "4C　千人撤离")
        .replace("3A　巨人据点", "2E　地城")
        .replace('value="2A"', 'value="4C"')
        .replace('value="3A"', 'value="2E"')
        .replace("剪枝后", "改动前")
        .replace("进一步优化后", "改动后")
    )
    left = template.index('<div class="foot">')
    right = template.index("</main>", left)
    template = (
        template[:left]
        + '<div class="foot"><p>4C 对照 3 组开局的原记录和位置变更记录，每 400 微秒请求一次采样。2E 两次各测 52 个位置，共用仍然有效的角色情报，每 600 微秒请求一次。图中包含内存回收。采样占比不能换算成整篇用时，另见<a href="wall.csv">无采样计时表</a>。</p></div>'
        + template[right:]
    )
    import base64
    import gzip

    packed = base64.b64encode(
        gzip.compress(encode(data["compare"]), compresslevel=6, mtime=0)
    ).decode()
    loader = """const bytes=Uint8Array.from(atob('__BODY__'),v=>v.charCodeAt(0));
const stream=new Blob([bytes]).stream().pipeThrough(new DecompressionStream('gzip'));
const sets=await new Response(stream).json()"""
    template = template.replace("<script>", '<script type="module">').replace(
        "const sets=__STACKS__", loader.replace("__BODY__", packed)
    )
    (out / "flame.html").write_text(template, encoding="utf-8")


if __name__ == "__main__":
    out = Path(sys.argv[1])
    if len(sys.argv) > 2:
        collect(Path(sys.argv[2]), out)
    render(out)
