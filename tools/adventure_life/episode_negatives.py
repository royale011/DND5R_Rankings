"""Fail closed for mistaken freshness, ownership, eligibility, or witness order."""

import gzip
import json
from copy import deepcopy

from bell_check import check, read, require, root, verify_bundle
from history_forms import conditions, scenario


def reject(fn, label):
    try:
        fn()
    except ValueError:
        return
    raise AssertionError("invalid receipt passed: " + label)


def main():
    names = read(root / "check-e/made.json")
    bundle = root / "check-e" / names["chapter"]
    verify_bundle(bundle, bundle.name)
    plan = read(root / "permissions.json")["cards"]
    bank = read(bundle / "packet.json")
    q = read(root / "bell/cases.json")[3]
    ready, cooling, *others = json.loads(
        gzip.decompress((root / "chapter-react/3.gz").read_bytes())
    )

    def authorize(x):
        return check(x, q, "chapter", plan, bank)

    def note(x, name):
        return next(z for z in x["seen"] if z["kind"] == name)

    for z in (ready, cooling, others[-1]):
        authorize(z)
    assert ready["report"]["won"] is False and cooling["report"]["won"] is True
    assert (
        note(ready, "companion-touch")["left"] == 77
        and note(ready, "companion-touch")["hp"] == 27
    )
    assert any(
        a["kind"] == "field-care"
        and any(y[0] == "Paladin" and y[1] == 0 and y[3] == 82 for y in a["credits"])
        for a in cooling["seen"]
    )
    tests = [
        ("prior turn", ready, lambda z: z["tags"].update(behind=1)),
        ("wrong payer", ready, lambda z: note(z, "expended").update(id="Bard")),
        ("missing spell use", ready, lambda z: z["final"]["Bard"].update(di=True)),
        ("lost cooldown", ready, lambda z: z["final"]["Bard"].update(diLongRests=0)),
        (
            "wrong split",
            ready,
            lambda z: z["window"]["window"].update(
                touch=z["window"]["window"]["payer"]
            ),
        ),
        (
            "missed next turn",
            ready,
            lambda z: z["window"]["window"].update(
                deadline=z["window"]["window"]["payAt"]
            ),
        ),
        ("wrong amount", ready, lambda z: note(z, "companion-touch").update(amount=49)),
        ("no evidence", ready, lambda z: z["seen"].remove(note(z, "wound-cleared"))),
        (
            "blindly blocked",
            ready,
            lambda z: z["seen"].remove(note(z, "observed-no-recovery")),
        ),
        (
            "spent twice",
            ready,
            lambda z: z["final"]["Paladin"]["resources"].update(lay=1),
        ),
        ("out of order", ready, lambda z: note(z, "personal-short-rest").update(at=0)),
        (
            "wrong source",
            ready,
            lambda z: z["window"]["roster"][1].__setitem__(
                2, z["window"]["roster"][0][2]
            ),
        ),
        (
            "lost slot",
            cooling,
            lambda z: z["final"]["Wizard"]["slots"].__setitem__(6, 2),
        ),
        ("unfunded chime", cooling, lambda z: z["report"].update(uses=1)),
        ("unknown tag", cooling, lambda z: z.update(id="Ref")),
    ]
    for label, original, mutate in tests:
        x = deepcopy(original)
        mutate(x)
        require(x != original, label)
        reject(lambda x=x: authorize(x), label)
    reject(lambda: conditions(first_twenty=True, known=2), "early greater intervention")
    reject(lambda: conditions(known=True), "boolean as cooldown")
    for n in range(9):
        for i in range(10):
            assert conditions(known=n, elapsed=i) == (max(0, n - i),)
            assert scenario(n, i) == ("ready" if n <= i else "cooling")
    print("accepted 3 correct, rejected", len(tests) + 2, "and checked 90 transitions")


if __name__ == "__main__":
    main()
