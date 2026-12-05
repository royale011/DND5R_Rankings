"""Price the exact subcases whose transfer, action budget or language permission changed."""

from __future__ import annotations
import argparse, gzip, os
from pathlib import Path
from collections import Counter
from dataclasses import replace
from .core import tier, packed, sha, LINKED
from .store import FunctionStore
from .route_trials import BASE, PARENT
from strength.storage import atomic_bytes


def tasks(f):
    for lv in range(1, 21):
        for co, actor in f.shards[tier(lv)].execute(
            "select cohort,actor from controlled where mode=0 and lv=? order by cohort,actor", (lv,)
        ):
            k = f._auditor_names[actor]
            cls = f.names[k]["class_name"]
            if k.startswith("base:@shelf/"):
                cls = k.split("/")[1]
            cols = []
            if cls == "Monk" and lv >= 10:
                cols = [(1, 1), (5, 1)]
            if cls in ("Champion", "Treasure Hunter") and (cls == "Champion" or lv >= 2):
                cols = [(1, 0), (5, 0), (5, 3), (10, 1), (-1, 2), (-1, 3)]
            if cls == "Expert Sidekick" and lv >= 2 or cls == "Ranger (Revised)" and lv >= 8:
                cols = [(-1, 2), (-1, 3)]
            if cls in ("Psion", "Illrigger") or k == "Rogue/Soulknife/XPHB" and lv >= 3:
                cols = [(7, 3)]
            if cols:
                yield k, co, lv, cols


def run(after):
    os.environ["DND5R_SOURCE_ONLY_ROSTER"] = "1"
    from strength.resources.cold_cards import modules

    modules()
    import legacy_checks as deck, combat, civil_trials
    from book_parents import register

    register()
    from parity_probe_cards import install

    install("on")
    combat.ROUTE_RULES = after
    from official_paid_controls import panel, source, Subject, available_cards, paid_card
    from official_paid_choices import SHARES
    from trial import adjust
    from characters import PublishedCard
    from recon_cards import WINDOWS
    from gear import PRIMARY, weights

    with FunctionStore(BASE) as f:
        out = []
        for key, co, lv, cols in tasks(f):
            cls = f.names[key]["class_name"]
            if co == 0:

                def samples():
                    for w, orig in source.variants_of(key, lv):
                        for win in WINDOWS:
                            for stock, pw in zip(PRIMARY, weights(tier(lv)), strict=True):
                                c = replace(orig, window=win, stock=stock)
                                other = paid_card(c) if cls in SHARES else c
                                share = SHARES.get(cls, 0) if other is not c else 0
                                for card, frac in ((c, 1 - share), (other, share)):
                                    if frac:
                                        yield (
                                            float(w) * float(pw) * frac / len(WINDOWS),
                                            available_cards(card) if isinstance(card, Subject) else (card,),
                                        )
            else:

                def samples():
                    for w, base in deck.counterfactual(key.removesuffix(LINKED), lv, key.endswith(LINKED)):
                        for win in WINDOWS:
                            for stock, pw in zip(PRIMARY, weights(tier(lv)), strict=True):
                                yield (
                                    float(w) * float(pw) / len(WINDOWS),
                                    (replace(base, window=win, stock=stock),),
                                )

            cols = [(i, j) for i, j in cols if i != 10 or lv <= 4]

            def value(c, i):
                if i < 0:
                    return [
                        0.0,
                        0.0,
                        *(civil_trials.relay(civil_trials.transport_signature(c), n) for n in (0, 1)),
                    ]
                if co == 0:
                    return panel(c, i)
                vals = deck.PANEL[i](c)
                if isinstance(c, PublishedCard):
                    vals = adjust(c, i, vals)
                return tuple(float(v.p) for v in vals)

            bag = Counter()
            total = 0.0
            for w, opts in samples():
                total += w
                for i in sorted(set(i for i, j in cols)):
                    attempts = [value(c, i) for c in opts]
                    for a, j in cols:
                        if a == i:
                            bag[a, j] += w * max(v[j] for v in attempts)
            if abs(total - 1) > 1e-9:
                raise ValueError((key, lv, total))
            old = f._data(co, key, lv, "standard", 2)[2]
            for i, j in cols:
                prior = old["civil"][j] if i < 0 else old["panel"][i][j]
                out.append([key, co, lv, i, j, prior, bag[i, j]])
            if len(out) % 300 < 2:
                print("checked", lv, key, len(out), flush=True)
        return out


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("output", type=Path)
    parser.add_argument("--after", action="store_true")
    a = parser.parse_args()
    rows = run(a.after)
    diff = [r for r in rows if abs(r[-2] - r[-1]) > 1e-8]
    print("rows", len(rows), "differences", len(diff), diff[:4])
    atomic_bytes(
        a.output,
        gzip.compress(
            packed(dict(edition=PARENT, after=a.after, rows=rows, method=sha(Path(__file__)))).encode(), mtime=0
        ),
    )


if __name__ == "__main__":
    main()
