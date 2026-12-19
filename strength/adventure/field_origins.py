"""Trace paid published options back to their generating branches, never backfill a spell."""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter, defaultdict
from dataclasses import replace
from functools import lru_cache
from pathlib import Path

from . import feat_evidence as ev
from . import inputs, mapped_access
from . import supplemental_grants as rules
from .field_profiles import _pin, physical_set, require
from .live_pilot import ROOT, encode, sha, write
from .source_access import stamp

EDITION = "field-published-feat-receipts-v1"
FEY = ("Guidance", "Druidcraft")


def branches(modules, key, level, published):
    _, exp, prepare, _, annotate, normalize, adjust, *_ = modules
    import casting_book

    v = prepare.inputs
    if published:
        for weight, card in exp.cards(key, level, False):
            c = replace(card, window=v.WINDOWS[0], stock=v.PRIMARY[0])
            raw = prepare.raw_profile(c)
            if c.source.mapped:
                selected = casting_book.branches(c.source)[c.branch]
                raw["publication"]["sourceGrantedAtThisBranch"] = [
                    n
                    for l, t, n in casting_book.grant_rows(key, selected)
                    if l <= level and t in ("always", "free", "list", "onceSlot")
                ]
            yield weight, [(c, raw, normalize(annotate(adjust(raw), 0), "on"))]
    else:
        for weight, base in v.variants_of(key, level):
            c = replace(base, window=v.WINDOWS[0], stock=v.PRIMARY[0])
            options = v.available_cards(c) if isinstance(c, v.Subject) else (c,)
            values = []
            for item in options:
                raw = v.profile(item)
                values.append((item, raw, normalize(annotate(raw, 0), "on")))
            yield weight, values


def bind(original, fresh):
    weights = Counter()
    paths = defaultdict(list)
    signed = {}
    for w, members in fresh:
        # The generator groups by sorted signature but signs the last emitted
        # body (insertion order). Numeric scale keys become strings on disk.
        sig = tuple(dict.fromkeys(ev.pack(profile) for _, _, profile in members))
        weights[sig] += float(w)
        for c, raw, item in members:
            code = ev.pack(item)
            signed[code] = stamp(item)
            paths[sig, code].append((c, raw))
    groups = defaultdict(list)
    for old in original:
        groups[old["f"]].append(old)
    require(len(weights) == len(groups), "different family count")
    for f, (sig, w) in enumerate(weights.items()):
        rows = groups[f]
        require(
            len(rows) == len(sig)
            and all(
                r["a"] == n
                and r["weight"] == w
                and r["digest"] == signed[code]
                and encode(r["profile"]) == encode(json.loads(code))
                for n, (r, code) in enumerate(zip(rows, sig))
            ),
            "wrong current profile " + original[0]["key"],
        )
        for r, code in zip(rows, sig):
            yield r, paths[sig, code]


def _evidence(card, raw, profile, origin, slots, casting, opportunities, level, exp):
    require(
        card.cls == profile["cls"]
        and card.lv == level
        and bool(card.feat_at) == profile["evocation"]
        and getattr(card, "paid", "") == profile.get("paidFeat", ""),
        "costed branch mismatch",
    )
    hit = ev.Return(card, raw, frozenset())
    if origin == ev.FEY_BASIS:
        # Reconstruct this exact paired choice. Re-selecting it must return the
        # original subclass, book investment and feats, not just the two names.
        from dataclasses import fields

        if not isinstance(card, exp.PurchasedPublication):
            raise ev.BindingGap("no published background exchange")
        prior = exp.PublishedCard(**{f.name: getattr(card, f.name) for f in fields(exp.PublishedCard)})
        if not any(w > 0 and type(x) is type(card) and x == card for w, x in exp.paid_options(prior)):
            raise ev.BindingGap("unwitnessed paid alternative")
        hit.paid_from = prior
        hit.fey_choices = frozenset(n for n in FEY if card.base_access(n) == "契约戏法")
    if origin == rules.BASIS:
        if card.feat_at == 4 and getattr(card, "book_feat", ""):
            raise ev.BindingGap("publication also uses fourth level feat opportunity")
        given = tuple(profile["slots"])
        printed = slots[level][0]
        if card.cls == "Warlock" and 0 < len(given) < 5 and len(printed) == 5 and given[-1]:
            given += (0,) * (5 - len(given))
        if given != printed:
            raise ev.BindingGap("different real slot progression")
    return ev._paid_history(hit, origin, level, slots, casting, opportunities)


def review_level(root, output, level):
    from .field_profiles import EDITION as inputs_version

    manifest = json.loads((root / "manifest.json").read_bytes())
    require(manifest["edition"] == inputs_version, "unrecognized choice inputs")
    (row,) = [z for z in manifest["levels"] if z["level"] == level]
    raw = (root / str(level) / "cards.jsonl").read_bytes()
    require(sha(raw) == row["sha256"], "wrong original cards")
    groups = defaultdict(list)
    for record in map(json.loads, raw.splitlines()):
        groups[record["key"]].append(record)
    out = []
    with inputs.full_vocabulary() as modules:
        import casting_book

        registry, exp, prep = modules[:3]
        public = ev.AccessSources(None)
        rows = {rules.BASIS: ev._adept_rows(public), ev.FEY_BASIS: ev._fey_rows(public)}
        prints = {}
        for kind, spells in rows.items():
            for name, source, rank, refs in spells:
                s = prep.inputs.SPELL[name]
                sp, ref = public.spell(s)
                require(
                    (s["source"], s["level"]) == (source, rank)
                    and sp == s
                    and (name != "Guidance" or s["school"] in ("D", "E")),
                    "unreviewed spell",
                )
                prints[name] = dict(origin=kind, rank=rank, spell=ref, **refs)

        @lru_cache(None)
        def base(cls):
            item = public.subject(casting_book.base_subject(cls))
            src = "EFA" if cls == "Artificer" else "XPHB"
            if item.steps or (item.value["name"], item.value["source"]) != (cls, src):
                raise ev.BindingGap("unverified current chassis")
            features = [(x, ref) for x, ref in rules._feature_rows(public, item) if x["source"] == src]
            spell = [(x["level"], ref) for x, ref in features if x["name"] in ("Spellcasting", "Pact Magic")]
            opportunities = [
                (x["level"], ref)
                for x, ref in features
                if x["name"] == "Ability Score Improvement"
                and "of your choice for which you qualify" in str(x["entries"])
            ]
            slots = {i: ev._slots(public, item, i, False) for i in range(1, level + 1)}
            return item, slots, spell, opportunities

        for key, choices in groups.items():
            subject = registry.get(key)
            if not subject or subject.cls not in exp.CORE or subject.base:
                continue
            if not any(
                z["profile"].get("evocation") or z["profile"].get("paidFeat") == ev.FEY for z in choices
            ):
                continue
            published = any("publication" in z["profile"] for z in choices)
            if not published and subject.cls != "Artificer":
                continue
            if published and level < 3:
                continue
            try:
                chassis, slots, casting, opportunities = base(subject.cls)
                if subject.mapped:
                    mapping = (
                        mapped_access.bind(public, subject, registry) if subject.cls == "Wizard" else None
                    )
                    if not mapping or mapping["domainIdentity"] != subject.mapped:
                        raise ev.BindingGap("unreviewed domain mapping")
                    # The paid feat is on the Wizard chassis, not a grant of the domain.
                    source = {
                        k: mapping[k] for k in ("domainRef", "ruleRef", "ruleBodySha256", "originalUARef")
                    }
                else:
                    subj = public.subject(subject)
                    parents = {chassis.value["source"]}
                    if "XPHB" in parents:
                        parents.add("PHB")
                    if (
                        subj.value != subject.obj
                        or subj.value.get("className") != subject.cls
                        or subj.value.get("classSource") not in parents
                        or subj.value.get("source") != subject.source
                    ):
                        raise ev.BindingGap("unreviewed base printing")
                    source = dict(
                        subclass=subj.raw_ref,
                        adoptedParent=chassis.raw_ref,
                        printedParent=subj.value["classSource"],
                        composition=subj.evidence(),
                    )
            except ev.SOURCE_ERROR as exc:
                out.append(dict(key=key, level=level, gap=str(exc)))
                continue
            for z, histories in bind(choices, branches(modules, key, level, published)):
                profile = z["profile"]
                proof = dict(
                    key=key,
                    level=level,
                    f=z["f"],
                    a=z["a"],
                    profile=z["digest"],
                    input=z["source"],
                    source=source,
                    base=chassis.raw_ref,
                    registered=len(histories),
                    found={},
                    gaps={},
                )
                for flag, origin in [
                    (profile.get("evocation"), rules.BASIS),
                    (profile.get("paidFeat") == ev.FEY, ev.FEY_BASIS),
                ]:
                    if not flag:
                        continue
                    try:
                        ledgers = []
                        for c, pre in histories:
                            require(
                                c.key == key
                                and c.window == prep.inputs.WINDOWS[0]
                                and c.stock == prep.inputs.PRIMARY[0],
                                "missing branch identity",
                            )
                            ledgers.append(
                                _evidence(c, pre, profile, origin, slots, casting, opportunities, level, exp)
                            )
                    except ev.SOURCE_ERROR as exc:
                        proof["gaps"][origin] = str(exc)
                        continue
                    for name, _, rank, refs in rows[origin]:
                        if name not in profile["known"]:
                            continue
                        if not all(name in pre["known"] for _, pre in histories):
                            proof["gaps"][name] = "absent before normalization"
                            continue
                        opens = []
                        for receipt in ledgers:
                            at = receipt["acquiredAt"]
                            opens.append(
                                at
                                if rank == 0
                                else next(
                                    (l for l in range(at, level + 1) if any(slots[l][0][rank - 1 :])), None
                                )
                            )
                        if None in opens:
                            proof["gaps"][name] = "unknown eligibility"
                            continue
                        proof["found"][name] = dict(origin=origin, opens=opens)
                    proof[origin] = ledgers
                if proof["found"] or proof["gaps"]:
                    out.append(proof)
        producers = {
            m.__name__: sha(Path(m.__file__).read_bytes())
            for m in (
                inputs,
                ev,
                ev.cold_cards,
                ev.rules,
                exp,
                prep,
                prep.inputs,
                mapped_access,
                sys.modules[prep.inputs.Card.__module__],
                modules[3],
                *(sys.modules[f.__module__] for f in modules[4:7]),
            )
        }
        data = encode(
            dict(
                level=level,
                edition=EDITION,
                rows=out,
                prints=prints,
                producers=producers,
                rankingEligible=False,
                paymentAuthority=False,
            )
        )
        write(output / (str(level) + ".json"), data)
        counts = Counter(err for r in out for err in ([r["gap"]] if "gap" in r else r["gaps"].values()))
        print(level, len(out), sum(len(r.get("found", [])) for r in out), counts.most_common(3), flush=True)
        return sha(data)


def main():
    import multiprocessing
    from concurrent.futures import ProcessPoolExecutor

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cards", type=Path, required=True)
    parser.add_argument("--work", type=Path, required=True)
    parser.add_argument("--workers", type=int, default=1)
    parser.add_argument("--levels", type=int, nargs="+", default=list(range(1, 21)))
    args = parser.parse_args()
    output = args.work.resolve()
    require(
        not output.exists()
        and not output.is_relative_to(ROOT)
        and not output.is_relative_to(args.cards.resolve()),
        "new external work required",
    )
    require(
        len(set(args.levels)) == len(args.levels) and all(1 <= x <= 20 for x in args.levels), "bad levels"
    )
    cpus = physical_set(args.workers)
    output.mkdir(parents=True)
    with ProcessPoolExecutor(
        args.workers, mp_context=multiprocessing.get_context("spawn"), initializer=_pin, initargs=(cpus,)
    ) as pool:
        jobs = {i: pool.submit(review_level, args.cards, output, i) for i in args.levels}
        files = {i: j.result() for i, j in jobs.items()}
    write(
        output / "manifest.json",
        encode(dict(edition=EDITION, files=files, program=sha(Path(__file__).read_bytes()))),
    )


if __name__ == "__main__":
    main()
