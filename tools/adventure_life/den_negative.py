"""Challenge movement, casualty and pause evidence on in-memory copies."""

import gzip
import json
from copy import deepcopy

from den_care_check import verify
from den_check import entrance, stage
from west_check import home, packet, require, source


def main():
    count = []

    def check(verified, did, why):
        fn, data = verified
        fn(data)
        altered = deepcopy(data)
        did(altered)
        try:
            fn(altered)
        except ValueError as error:
            require(why in str(error), f"{error}, expected {why}")
            count.append(why)
        else:
            raise ValueError("accepted: " + why)
        fn(data)

    def row(j, i=0):
        return json.loads(
            gzip.decompress((source / "road-2" / f"{j}.gz").read_bytes())
        )["rows"][i]

    def select(k, j, i=0):
        return packet(home, k, "ranged", j)[i]

    def game(j, label="den-view", i=0):
        raw = row(j, i)
        before = select("den-ready", j, i)
        return lambda b: stage(raw, before, dict(**before, fight=b), label), select(
            label, j, i
        )["fight"]

    def aid(j, tag="den-rescue"):
        raw = row(j)
        parent = select("den-talk" if tag.endswith("talk") else "den-view", j)
        return lambda a: verify(raw, parent, a), select(tag, j)

    def event(b, tag):
        return next(e for e in b["events"] if e[3] == tag)

    def action(b, tag):
        return next(e for e in b["care"]["rows"] if e[4] == tag)

    request = game(116, "den-talk")
    check(
        request, lambda b: event(b, "petition").__setitem__(6, 99), "wrong persuasion"
    )
    check(
        request,
        lambda b: b["offer"].update(responded=b["offer"]["at"]),
        "unconfirmed reply",
    )
    check(request, lambda b: b.update(reason="parley"), "unpaid or unpaired")
    first = game(3)
    check(first, lambda b: event(b, "drag").__setitem__(8, 0), "invalid hostage drag")
    check(
        first,
        lambda b: b["signal"].update(observed=["den-goblin-1"] * 2),
        "imagined defeat",
    )
    check(
        first, lambda b: b["signal"].update(answered=b["at"] + 6), "impossible answer"
    )
    check(first, lambda b: b["prisoner"].update(bound=False), "wrong custody")
    check(first, lambda b: event(b, "cover").__setitem__(8, 7), "rays mismatch")
    check(first, lambda b: event(b, "cover")[-1].append("phantom"), "phantom cover")
    check(first, lambda b: b["events"][0].__setitem__(1, b["at"] + 7), "turn clock")
    check(first, lambda b: b["draws"].append(b["draws"][0]), "changed throw")
    check(first, lambda b: b["resources"][0].__setitem__(1, "seat3"), "wrong source")
    quick = game(348)
    check(quick, lambda b: event(b, "area")[4].update(aim=[0, 0, 0]), "intersection")
    check(quick, lambda b: event(b, "area").__setitem__(5, 99), "bad area")
    jr = 348
    before = select("torches-rested", jr)
    next_leg = select("shared-rested", jr)
    raw = row(jr)
    gate = lambda door: entrance(raw, before, next_leg, door)
    at = select("den-ready", jr)
    check((gate, at), lambda o: o["roster"].pop(5), "unsupported roster")
    check((gate, at), lambda o: o["roster"][5].update(hp=77), "new messenger")
    check((gate, at), lambda o: o["line"][0].update(hp=77), "restored from fresh card")
    wounded = aid(3)
    check(
        wounded,
        lambda s: action(s, "dying").__setitem__(2, s["care"]["at"] + 6),
        "wrong turn",
    )
    check(wounded, lambda s: action(s, "dying").__setitem__(7, 1), "wrong death result")
    treatment = aid(20)
    check(treatment, lambda s: s["care"]["paid"].clear(), "missing invoice")
    check(treatment, lambda s: action(s, "walk").__setitem__(6, 0), "unpaid approach")
    check(treatment, lambda s: action(s, "restore").__setitem__(9, 60), "bad reach")
    check(treatment, lambda s: action(s, "restore").__setitem__(7, 999), "care roll")
    check(
        treatment,
        lambda s: s["care"]["after"][0].update(hp=0),
        "changed rescue balance",
    )
    print(len(count), count)


if __name__ == "__main__":
    main()
