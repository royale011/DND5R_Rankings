"""Independent custody and ability audit. No provisional results are ranking inputs."""

from . import museum_outfit as kit
from . import night_depart as depart
from . import night_edition as ed
from . import night_grid as g
from . import night_owl as owl
from . import night_song as song
from .chain_catalog import read, require
from .museum_floor import die
from .validation import digest

ED = {
    "nearby": "f29f7b21e09838a3e07647e9ae9fc6c764f6abf3238b042ca7a4a2680919d4b9",
    "escort": "2bc92efd4d1cc0af000fa07b52cfd59bbe4251dff626be5529e91629d77a5571",
    "withdraw": "966bef490aa35bc8f1124b871d13a09c73368cc2eb50d66403d7e4bf74f50e98",
    "recall": "b85dfef8cc82da23036bcc998fce8a26f5e67ff5aad1f84dce3d0b4bbbe51f0c",
    "encourage": "a725cec708fbefb3d011ace3c74ac55457c6f67a3813cdac794f9aff1937cd88",
    "pet": "dc4a7ed02c60e43759598e7f0250e5bf15ac6361c37b930e35b7f913c0cd5970",
}
ED["retry"] = ED["escort"]
DRIVERS = {
    k: digest(
        {
            "withdraw": depart.driver,
            "recall": depart.driver,
            "encourage": song.driver,
            "pet": owl.driver,
        }.get(k, lambda: ed.driver(k == "nearby"))()
    )
    for k in ED
}
EGG = "murkmire-egg"


def refs():
    from . import ruling_examples

    base = kit.DATA
    refs = {
        kit.CH: [
            base + "/" + z
            for z in (
                "6/entries/4/entries/4",
                "6/entries/4/entries/5",
                "6/entries/4/entries/6",
                "6/entries/4/entries/7",
                "6/entries/4/entries/8",
                "6/entries/4/entries/9",
                "7/entries/1",
                "7/entries/2",
                "8",
                "9",
            )
        ],
        "book/book-xphb.json": [
            "/bookData/0/data/7/entries/3/entries/8/entries/1/entries/1",
            "/bookData/0/data/1/entries/16/entries/3/entries/9",
        ],
        "book/book-xdmg.json": ["/bookData/0/data/2/entries/3"],
        "actions.json": ["/action/" + str(i) for i in (6, 9, 28, 35, 46)],
        "conditionsdiseases.json": ["/condition/7", "/condition/11"],
        "spells/spells-xphb.json": ["/spell/135"],
        "variantrules.json": [
            "/variantrule/" + str(i) for i in (24, 29, 114, 115, 117, 195, 225)
        ],
        "items.json": ["/item/" + str(i) for i in (167, 764, 958, 1938, 2383)],
        "class/class-bard.json": ["/classFeature/28"],
        "bestiary/bestiary-mm.json": ["/monster/211"],
        "bestiary/bestiary-xmm.json": ["/monster/332"],
    }
    for f, paths in ruling_examples.REFS.items():
        if f.startswith("adventure/"):
            refs.setdefault(f, []).extend(paths)
    require(
        read("items.json", "/item/1938/value") == 100
        and "30 feet" in str(read("spells/spells-xphb.json", "/spell/135"))
        and read("class/class-bard.json", "/classFeature/28")["name"]
        == "Bardic Inspiration",
        "equipment drift",
    )
    return {f + "#" + p: digest(read(f, p)) for f, ps in refs.items() for p in ps}


def proof(q, v, tag):
    require(
        v["q"] == q
        and v["edition"] == ED[tag]
        and v["driver"] == DRIVERS[tag]
        and not v["dead"]
        and not v["rankEligible"],
        "foreign trial",
    )
    e = q["expedition"]
    b = e["bird"]
    j = e["night"]
    a = v["award"]
    done = j["response"] in ("clear", "submitted")
    m = e["prep"]
    owner = m["runner"]
    agent = m["agent"]
    receiver = m["street"]
    require(
        (owner, agent, receiver)
        == (
            ("examined", "one", "two")
            if b
            else ("three", "one" if q["subject"] == "Wizard" else "examined", "two")
        ),
        "seat swap",
    )
    res = m["resources"]
    require(
        res == kit.budget(q, "class", b)
        and res["spent"] + j["cost"] <= res["cash"]
        and j["cost"] == 300
        and j["line"] >= 130
        and m["status"] == "open",
        "roof kit",
    )
    record = v["night"]
    body = {r[0]: r for r in v["body"]}
    require(
        set(body) == {"examined", "one", "two", "three"}
        and len(v["body"]) == len(record["party"]) == 4
        and all(x["at"] == body[x["id"]][1] for x in record["party"])
        and record["downline"]
        and record["knotCount"] == 3
        and record["steps"] == j["steps"]
        and v["gate"]["fixed"]
        and v["gate"]["clearance"]
        and record["areaMeasured"] == b,
        "missing crew",
    )
    require(record["terminal"] == done == (v["at"] == 21600), "premature close")
    events = v["transitions"]

    def named(k):
        return [r for r in events if r[2] == k]

    require(
        [a[0] for a in named("prepare-exit")] == [a[0] for a in m["actions"]]
        and m["at"] == m["actions"][-1][0],
        "invalid timing",
    )
    if b:
        require(
            len(named("survey-stall")) == 1
            and named("survey-stall")[0][0] <= 3600
            and len(named("short-rest")) == 1
            and named("short-rest")[0][:2] == [7200, owner]
            and v["gate"]["admission"]["remaining"] == 0
            and v["gate"]["study"]["used"]
            and body[owner][3][0] == 1
            and j["feet"] == 20
            and j["vacant"]
            and g.lane.span(g.WC, g.STAND, q["alternate"]) <= 30,
            "missing wizard staging",
        )
    if tag == "encourage":
        x = e["song"]
        gift = v["gift"]
        r = x["roll"]
        require(
            gift["target"] == owner
            and (gift["before"], gift["after"], gift["die"]) == (3, 2, 6)
            and gift["spent"] == r
            and gift["given"] == x["start"] + 6
            and gift["until"] == gift["given"] + 3600
            and named("recap") == [[gift["given"], "one", "recap", []]]
            and len(named("split-after-survey")) == 4
            and all(gift["given"] < z[0] < 7200 for z in named("split-after-survey"))
            and len(named("augment")) == int(bool(r)),
            "grant failure",
        )
        if r:
            when, _, label, face, mod, dc, extra, ok = r
            require(
                gift["given"] < when < gift["until"]
                and named("augment")[0][0] == when
                and face == die(q["seed"], q["repeat"], label)
                and extra == die(q["seed"], q["repeat"], "night/bardic/three", 6)
                and face + mod < dc
                and (face + mod + extra >= dc) == ok,
                "wrong roll",
            )
    if tag == "pet":
        s = v["song"]
        require(
            s["start"] == 7212
            and s["target"] == "owl"
            and s["remaining"] == 2
            and named("bring-out")
            == [[7206, owner, "bring-out", [["owl", "V15", None]]]]
            and named("return-to-pocket")
            == [[7218, owner, "return-to-pocket", [["owl", "pocket", None]]]]
            and named("inspire-owl") == [[7212, agent, "inspire-owl", []]]
            and m["actions"][0][0] == 7224
            and len(named("resist-hold")) == int(bool(s["spent"])),
            "early buff",
        )
        if s["spent"]:
            at, face, d, ok = s["spent"]
            require(
                at == named("resist-hold")[0][0] < s["until"]
                and ok
                and face == die(q["seed"], q["repeat"], "owl/hold")
                and d == die(q["seed"], q["repeat"], "night/bardic/owl", 6)
                and face < 10 <= face + d,
                "changed attack instead of save",
            )
    knot = set()
    deployed = None
    last = 0
    for step, entry in zip(j["steps"], named("night-step"), strict=True):
        t, id, k, z, *args = step
        require(entry[:3] == [t, None, "night-step"] and t >= last, "out of order")
        last = t
        if k == "move":
            require(
                [id, z, None] in entry[3]
                and (z != "line" or deployed is not None and deployed < t),
                "missing movement",
            )
        elif k == "unpack":
            require(
                id == agent and [f"outer-{z + 1}", "roof", agent] in entry[3],
                "missing rope",
            )
        elif k == "knot":
            face, mod = args
            if face + mod >= 10:
                require(
                    z not in knot and entry[3] == [[f"outer-{z + 1}", "roof", None]],
                    "wrong line",
                )
                knot.add(z)
            else:
                require(not entry[3], "failed knot")
        elif k == "lower":
            require(knot == {0, 1, 2} and id == agent, "incomplete line")
            deployed = t
        else:
            require(
                k == "give-up" and j["response"] == "submitted" and id == owner,
                "unwitnessed surrender",
            )
    require(
        deployed and deployed <= 7506 and body[agent][1] == "street", "guide trapped"
    )
    have = False
    lost = False
    for (t, k, z), event in zip(e["path"], named("roof-step"), strict=True):
        changes = event[3]
        require(event[0] == t, "wrong handoff time")
        carrier = "owl" if b else owner
        if k == "take":
            require(not have and [EGG, "gallery", carrier] in changes, "pickup")
            have = True
        elif k == "step":
            require(have and [EGG, z, carrier] in changes, "missing load")
        elif k == "release":
            require(have and [EGG, "street", None] in changes, "release")
            have = False
        elif k in ("lose", "recall"):
            lost = True
            require(
                have
                and ["owl", "pocket" if k == "recall" else "vanished", None] in changes
                and any(row[0] == EGG and row[2] is None for row in changes),
                "item in pocket",
            )
            have = False
        elif k == "secure":
            require(
                lost and [EGG, v["stone"]["at"], z] in changes,
                "guard did not recover the egg",
            )
        else:
            require(k in ("launch", "eyes"), "unknown event")
    if tag in ("withdraw", "recall"):
        require(
            not have
            and lost
            and not named("receipt")
            and e["recovery"]["who"] == v["stone"]["holder"]
            and v["pulses"] == list(range(16200, 21600, 600))
            and done,
            "unsettled branch",
        )
        if tag == "recall":
            require(
                v["gate"]["owl"]["at"] == "pocket"
                and e["path"][1] == [7506, "eyes", None]
                and e["path"][-2] == [7512, "recall", None],
                "missed timing",
            )
    else:
        t = e["cut"]
        require(
            not have
            and not lost
            and named("recover-egg")
            == [[t + 6, receiver, "recover-egg", [[EGG, "street", receiver]]]]
            and named("receipt")
            == [[t + 54, receiver, "receipt", [[EGG, "quill-room", "recipient"]]]]
            and t + 54 <= v["at"]
            and v["stone"]["holder"] == v["box"]["holder"] == "recipient"
            and v["receiver"]["at"] == "quill-room",
            "no actual receipt",
        )
    gave_up = j["response"] == "submitted"
    require(
        record["held"] == ([owner] if gave_up else [])
        and (not gave_up or record["guard"]["at"] == body[owner][1])
        and (
            not done
            or all(
                det in record["held"] or x[1] in ("street", "side", "quill-room")
                for det, x in body.items()
            )
        ),
        "unverified detention",
    )
    expected = 0 if lost else 75
    free = (0 if gave_up else 25) if done else None
    require(
        not a["rankEligible"]
        and a["handoff"] == expected
        and bool(a["event"]) == (not lost)
        and a["free"] == free
        and a["total"] == (None if not done else expected + free),
        "score inferred",
    )
    return dict(
        group=tag,
        subject=q["subject"],
        mode=g.grid.MODES[int(q["alternate"])],
        seed=q["seed"],
        repeat=q["repeat"],
        policy=e.get("song", {}).get("plan", ""),
        grant=e.get("song", {}).get("start"),
        response=j["response"],
        handoff=expected,
        free=free,
        total=a["total"],
    )
