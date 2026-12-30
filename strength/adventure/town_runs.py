"""1A: decisions reproducible from the scene, before any d4 or later encounter."""

import sys
from pathlib import Path

from strength.storage import ROOT

from . import return_checkpoint as sentry
from . import return_flood as flooded
from . import return_follow as follow
from . import return_report as previous
from .chain_catalog import require
from .continuity_edition import opened, seal
from .ritual_trials import load, record
from .validation import verify_bundle

HERE = Path(__file__).parent
start = follow.start
change = sentry.f.change
launch = sentry.ridge.control.launch
BOOK = "adventure/ambush.mjs"
TURNS = "adventure/ambush_turns.mjs"
LOG = "adventure/well_practice.mjs"
SLOTS = ("main", "1", "2")


def rebuild(seed, out):
    from . import advance_runs as adv
    from . import custody_bank as ba
    from . import custody_lane as la
    from . import custody_pool as po
    from . import duty_sight as si
    from . import duty_sound as so
    from . import fork_follow as ff
    from . import kennel_runs as ken
    from . import responder_aid as ai
    from . import responder_exact as ex
    from . import responder_passage as pa
    from . import responder_reserve as rv
    from . import responder_runs as sr

    for fn, arg, dest in [
        (adv.programmes, seed / "shade", "road"),
        (ken.programmes, out / "road", "watch"),
        (sr.programmes, out / "watch", "source"),
        (pa.programmes, out / "source", "passage"),
        (ai.programmes, out / "passage", "aid"),
        (ex.binding, out / "aid", "faces"),
        (rv.binding, out, "reserve"),
        (ff.versions, out, "care"),
        (so.binding, out, "sound"),
        (si.binding, out / "sound", "sight"),
        (ba.bind, out, "ledge"),
        (la.bind, out, "line"),
        (po.bind, out, "pool"),
    ]:
        fn(arg, out / dest)
    require(
        load(out / "pool", "links") == previous.public()["codes"]["original"],
        "changed ambush bundle",
    )


def edition(parent, out, fn):
    require(not out.resolve().is_relative_to(ROOT.resolve()), "external")
    folder = out / "programs"
    folder.mkdir(exist_ok=True, parents=True)
    codes = {}
    for key, h in load(parent, "links").items():
        base = parent / "programs" / h
        verify_bundle(base, h)
        files = opened(base)
        fn(files)
        codes[key] = seal(folder, files).name
    if not (out / "links.gz").exists():
        record(out, "links", codes)
    require(load(out, "links") == codes, "different equipment rules")
    return codes


def question(side, t):
    q = start.request(side, t["level"], t["grid"], t["seed"], "deliver")
    return dict(
        sentry.ridge.ask({"q": q}, "standard"),
        edge=24,
        pursuit="relief",
        assist=True,
        report="relay",
    )


def rows(work):
    for side in start.SIDES:
        data = load(work / "starts", side)
        require([x["q"] for x in data] == start.questions(side), "unbalanced roster")
        for x in data:
            yield start.old.key(side, x["q"]["level"]), side, x


def receipt(files):
    follow.patch(files)
    flooded.patch(files)
    change(
        files,
        BOOK,
        [
            (
                "    action(id,'wagon-'+id,o=>",
                "    action(id,id==='replace-arrows'?'wagon-shop':'wagon-'+id,o=>",
            ),
            (
                "  function prepareLastLeg(){",
                (HERE / "town_supplies.js.inc").read_text()
                + "  function prepareLastLeg(){",
            ),
            (
                "      paidRoad('ask-barthen');",
                "      paidRoad('ask-barthen');restock();",
            ),
        ],
    )
    change(
        files,
        LOG,
        [
            (
                "  return {q,",
                "  return {q,town:trip.town,news:trip.news,report:state.alarm,",
            )
        ],
    )


def base(prior, work):
    codes = sentry.bind(prior, work / "guard")
    require(codes == previous.public()["codes"]["second"], "different withdrawal")
    return edition(work / "guard" / "second", work / "together", receipt)


def extra(rows):
    return [q for x in rows for q in start.old.pool.complement(x)]


def requests(work):
    items = list(rows(work))
    return {
        key: [question(side, x["q"]) for k, side, x in items if k == key and x["won"]]
        for key in SLOTS
    }


def run(prior, work, n):
    codes = base(prior, work)
    folder = work / "together"
    qs = requests(work)
    for k in SLOTS:
        q = qs[k]
        for phase in ("aid", "faces"):
            tag = phase + "-" + k
            if not q:
                break
            done = launch(folder, folder, tag, codes[tag], q, n)
            if phase == "aid":
                require(
                    all(x["road"]["finished"] and not x["road"]["lost"] for x in done),
                    "changed first fight",
                )
                q = extra(done)


if __name__ == "__main__":
    if sys.argv[1] == "rebuild":
        rebuild(Path(sys.argv[2]), Path(sys.argv[3]))
    else:
        run(Path(sys.argv[2]), Path(sys.argv[3]), int(sys.argv[4]))
