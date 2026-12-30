"""Retain all pre-existing language assignments and a separate, reproducible random-table scenario."""

import json
from collections import Counter, defaultdict

from . import interpret_census as census
from . import interpret_languages as lang
from . import interpret_results as results
from .chain_catalog import require
from .grid_policy import MODES
from .validation import digest

MASKS = tuple(range(16))


def label(env, mask):
    return env + "-" + str(mask)


def speaker_table(folder, prior, tables):
    probabilities = tuple(lang.mass(x, lang.chance()) for x in MASKS)
    require(sum(probabilities) == 1, "missing speaker assignment")
    check = {m: {} for m in MODES}
    totals = defaultdict(Counter)
    manifest = dict(json.loads((folder / "sums.json").read_bytes()))
    source = json.loads((prior / "sums.json").read_bytes())
    require(
        len(manifest) == 572 and digest(source) == results.old.public()["confirmation"]["runs"],
        "missing input",
    )
    for (s, seats, _), (s0, hero, rows) in zip(results.fresh.schedule(), source, strict=True):
        require(s == s0 and seats.index(0) == hero, "changed opening")
        _, data = census.member_data(folder, s, manifest[s])
        batches = {(n, m): records for n, m, records in data}
        require(len(batches) == len(data), "repeated speaker")
        for name, m, states, notes in rows:
            raw = batches.pop((name, m), None)
            require(bool(raw) == ("call" in notes.get("scene", {})), "wrong exposure")
            if raw:
                require(
                    len(raw) == 2
                    and all(len(values) == 16 for values in raw)
                    and all(item[3:] == raw[0][0][3:] for values in raw for item in values),
                    "anticipated information",
                )
            else:
                z = dict(zip(results.fresh.experiment.FIELDS, states[2][:-1], strict=True))
                fixed = Counter(results.audit.old.profile(z, hero))
                fixed.update(
                    ezSafe=int(bool(z["patrol"] & 4)),
                    ezDead=int(bool(z["patrolDead"] & 4)),
                    laterSlot=z["laterSlot"],
                    laterScroll=z["laterScroll"],
                )
            errors = []
            for i, env in enumerate(lang.ENVS):
                for mask in MASKS:
                    if raw:
                        v, fault = results.audit.checked(
                            m, raw[i][mask], env, hero, fluent=lang.translate(mask, seats)
                        )
                        if fault:
                            errors.append(fault)
                    else:
                        v = fixed
                    results.add(totals, name, label(env, mask), m, s // 10000, v, core=True)
            check[m][s, name] = next(iter(errors), None)
        require(not batches, "unpaired roles")
    pairs = [(label("common", i), label("either", i)) for i in MASKS[1:-1]]
    pairs.extend((label(env, mask), label(env, mask + 1)) for env in lang.ENVS for mask in MASKS[::2])
    results.publish(tables, "assignments", totals, results.fresh.SEEDS, pairs)
    previous = {(q["identity"], q["mode"], q["arm"]): q for q in tables["languages"]}
    for row in tables["assignments"]:
        env, a = row["arm"].split("-")
        mask = int(a)
        if mask in (0, 15):
            target = env if not mask else "direct"
            ref = previous[row["identity"], row["mode"], target]
            require(all(row[k] == ref[k] for k in results.METRICS), "missing endpoint")
    dist = {(q["identity"], q["mode"], q["arm"]): q for q in tables["assignments"]}
    for (name, m, arm), row in sorted(dist.items()):
        for env in lang.ENVS:
            if arm != label(env, 0):
                continue
            measures = (
                "team",
                "dead",
                "patrol",
                "patrolDead",
                "ezSafe",
                "full",
                "joined",
                "sent",
                "relayed",
                "ezAboard",
                "teamNet",
                "patrolNet",
                "ezSafeNet",
            )
            values = {
                k: sum(p * dist[name, m, label(env, i)][k] for i, p in enumerate(probabilities))
                for k in measures
            }
            n = row["n"]
            tables["random"].append(
                {
                    "identity": name,
                    "arm": env,
                    "mode": m,
                    "n": n,
                    **{k: round(float(x), 6) for k, x in values.items()},
                    "teamPP": round(float(values["teamNet"] * 25 / n), 6),
                    "patrolPP": round(float(values["patrolNet"] * 100 / n / 3), 6),
                    "ezPP": round(float(values["ezSafeNet"] * 100 / n), 6),
                }
            )
    return {
        "source": digest(sorted(manifest.items())),
        "primary": results.ruling(check),
        "perPlayer": str(lang.chance()),
        "weights": list(map(str, probabilities)),
    }
