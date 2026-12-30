"""Materialize H4 only from actual openings and verified previous visits."""

import gzip
import json
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from strength.adventure.chain_catalog import read, require
from strength.adventure.monster_editions import ordinary
from strength.adventure.validation import digest, encode, verify_bundle
from strength.physical_workers import physical_cpus


def inputs():
    sites = read(
        "adventure/adventure-pabtso.json",
        "/adventureData/0/data/1/entries/7/entries/4/entries",
    )
    require(
        sites[5]["id"]
        and "passive" in sites[5]["entries"][6]["entries"][0]
        and "giant poisonous snake" in sites[5]["entries"][6]["entries"][0]
        and "2d6" in sites[6]["entries"][3]["entries"][3],
        "wrong adventure",
    )
    kit = [
        x
        for x in read("items.json", "/item")
        if x.get("source") == "XPHB"
        and x["name"]
        in (
            "Torch",
            "Lamp",
            "Oil",
            "Tinderbox",
            "Hooded Lantern",
            "Burglar's Pack",
            "Scholar's Pack",
            "Dungeoneer's Pack",
            "Explorer's Pack",
        )
    ]
    require(len(kit) == 9, "missing light source")
    monsters = {}
    for edition in ("MM", "XMM"):
        snake = ordinary("Giant Poisonous Snake", edition, source="MM", variant=False)
        require(
            snake["name"]
            == ("Giant Venomous Snake" if edition == "XMM" else "Giant Poisonous Snake")
            and snake["hp"]["average"] == 11
            and snake["ac"] == [14]
            and snake["dex"] == 18,
            "snake conversion",
        )
        require(
            ("1d8" in str(snake["action"])) == (edition == "XMM"), "different toxin"
        )
        monsters[edition] = dict(
            name=snake["name"],
            hp=snake["hp"]["average"],
            ac=snake["ac"][0],
            dex=4,
            wis=(snake["wis"] - 10) // 2,
            stamp=digest(snake),
        )
    return dict(
        edition=monsters,
        chapter=digest(sites[5:7]),
        supplies=digest(kit),
        sight=digest(read("spells/spells-xphb.json", "/spell/209")),
        dance=digest(read("spells/spells-xphb.json", "/spell/87")),
    )


def supplies():
    selected = [
        i
        for i in read("items.json", "/item")
        if i.get("source") == "XPHB"
        and (
            i["name"].endswith("'s Pack")
            or i["name"] in ("Lamp", "Oil", "Tinderbox", "Bullseye Lantern")
        )
    ]
    require(
        any(
            q["name"] == "Entertainer's Pack" and "8 flasks" in str(q["entries"])
            for q in selected
        )
        and any(
            q["name"] == "Priest's Pack" and "Lamp" in str(q["entries"])
            for q in selected
        ),
        "unknown equipment",
    )
    return digest(selected)


def collect(label, script, first, last):
    require(
        script
        in (
            "west_arrival",
            "western_crossing",
            "west_cover",
            "west_again",
            "den_entry",
            "den_clash",
            "den_aid",
            "den_terms",
            "den_supply",
            "den_pools",
            "den_stairs",
            "den_escort",
        )
        and os.environ.get("WEST_PAUSE", "none") in ("none", "actual"),
        "unsupported run",
    )
    pooling = os.environ.get("WEST_POOL", "off")
    pickup = os.environ.get("WEST_PICKUP", "on")
    require(
        pooling in ("off", "on")
        and pickup in ("off", "on")
        and (
            script != "west_cover" or (not label.startswith("move-") or pickup == "on")
        ),
        "unknown gear handling",
    )
    origin = Path(os.environ["LC"])
    cfgdir = Path(os.environ["RIDGE"]).resolve()
    policy = os.environ.get("WEST_LIGHT", "restore")
    care = os.environ.get("WEST_TEND", "none")
    require(
        care in ("none", "before", "individual")
        and (script != "west_again" or policy == "restore"),
        "unrecognized treatment or light control",
    )
    require(
        policy in ("restore", "hold")
        and label not in ("", ".", "..")
        and (not label.startswith("torches-") or policy == "restore"),
        "mixed light policies or unknown job",
    )
    waves = Path(os.environ["WATCH_WORK"])
    chamber = script.startswith("den_")
    if chamber:
        require(
            pooling == "on"
            and policy == "restore"
            and care == "individual"
            and os.environ.get("WEST_PAUSE") == "actual",
            "must bind complete trial",
        )
    work = cfgdir / label
    require(
        0 <= first < last <= 572
        and cfgdir.is_absolute()
        and not cfgdir.is_relative_to(Path.cwd())
        and Path(label).name == label,
        "unsafe destination",
    )
    work.mkdir()
    data = inputs()
    if script in (
        "den_aid",
        "den_terms",
        "den_supply",
        "den_pools",
        "den_stairs",
        "den_escort",
    ):
        require(
            os.environ.get("H6_POLICY") in ("corners", "request"), "unsupported contact"
        )
    if script == "den_clash":
        require(
            os.environ.get("H6_POLICY", "corners") in ("center", "corners", "request"),
            "unreviewed chamber control",
        )
    if chamber:
        from den_inputs import floor

        data["den"] = floor()
        if script in ("den_pools", "den_stairs", "den_escort"):
            from den_bridge import bridge

            data["bridge"] = bridge()
            case = os.environ.get("POOL_CONTROL", "standard")
            require(case in ("standard", "far", "late", "both"), "unverified signal")
            if case in ("far", "both"):
                data["emissary"] = "pool-b"
            if case in ("late", "both"):
                data["awaitClash"] = True
            prior = json.loads((cfgdir / "route-inventory.json").read_bytes())
            if script in ("den_stairs", "den_escort"):
                from den_lair import lair

                require(
                    (
                        case == "standard"
                        or case in ("late", "far")
                        and os.environ.get("H6_POLICY") == "corners"
                    )
                    and os.environ.get("H6_POLICY") in ("corners", "request"),
                    "unverified staircase",
                )
                data["lair"] = lair()
                require(
                    os.environ.get("POOL_WAIT", "off") in ("on", "off"), "unknown watch"
                )
                data["waitForPatients"] = os.environ.get("POOL_WAIT") == "on"
                prior = json.loads(
                    (
                        cfgdir
                        / (
                            "pool-roles.json"
                            if case in ("late", "far")
                            else "pool-crossings.json"
                        )
                    ).read_bytes()
                )
                if script == "den_escort":
                    name = os.environ["RETURN_SOURCE"]
                    require(
                        name.isidentifier() and case in ("standard", "far", "late"),
                        "unsigned return",
                    )
                    prior = json.loads((cfgdir / (name + ".json")).read_bytes())
                    require(
                        prior["last"] == 572
                        and prior["first"] == 0
                        and prior["guarded"] == data["waitForPatients"]
                        and prior["route"]
                        == (
                            "pools-talk"
                            if os.environ["H6_POLICY"] == "request"
                            else "pools-" + case
                        )
                        and json.loads((cfgdir / name / "sources.json").read_bytes())
                        == data,
                        "other expedition",
                    )
            require(
                not prior["eligible"]
                and prior["primary"] == "square"
                and not prior["quarantined"],
                "unverified assembly",
            )
        upper = json.loads((cfgdir / "shelter-pooled.json").read_bytes())
        require(
            digest(inputs())
            == json.loads((cfgdir / "lantern-report.json").read_bytes())["printed"]
            and supplies() == upper["extra"]
            and upper["primary"] == "square"
            and not upper["quarantined"],
            "earlier route",
        )
    (work / "sources.json").write_bytes(encode(data))
    cpu = physical_cpus()
    require(cpu and len(cpu) <= min(16, last - first), "physical lanes")
    for variant, entry in (
        ("ranged", origin),
        ("close", origin / "history-first" / "near-travel"),
    ):
        path = work / variant
        path.mkdir()
        address = (entry / "level-one/address").read_text()
        verify_bundle(entry / "level-one" / address, address)

        def execute(i, entry=entry, variant=variant, path=path):
            lo, hi = (first + (last - first) * j // len(cpu) for j in (i, i + 1))
            cfg = {**os.environ, "LC": str(entry), "LIFE_FORK": variant}
            cmd = [
                "taskset",
                "-c",
                str(cpu[i]),
                "node",
                "--v8-pool-size=1",
                Path(__file__).with_name(script + ".mjs"),
                path,
                str(lo),
                str(hi),
            ]
            with (path / f"input-{i}.log").open("xb") as out:
                subprocess.run(
                    cmd, check=True, env=cfg, stdout=out, stderr=subprocess.STDOUT
                )

        with ThreadPoolExecutor(len(cpu)) as pool:
            list(pool.map(execute, range(len(cpu))))
        rows = []
        for j in range(first, last):
            pack = json.loads(gzip.decompress((path / f"{j}.gz").read_bytes()))
            require(len(pack) == 8, "lost paired opening")
            rows.append([j, digest(pack)])
        mark = dict(
            eligible=False,
            policy=policy,
            chamber=os.environ.get("H6_POLICY", "corners")
            if script
            in (
                "den_clash",
                "den_aid",
                "den_terms",
                "den_supply",
                "den_pools",
                "den_stairs",
                "den_escort",
            )
            else None,
            treatment=care if script == "west_again" or chamber else None,
            equipment=supplies() if pooling == "on" else None,
            pause=os.environ.get("WEST_PAUSE", "none"),
            first=first,
            last=last,
            proof=digest(rows),
            variant=variant,
            printed=digest(data),
            source=address,
            predecessor=digest(prior)
            if script in ("den_pools", "den_stairs", "den_escort")
            else digest(upper)
            if chamber
            else digest(json.loads((waves / "symmetric-report.json").read_bytes())),
        )
        (path / "ready.json").write_bytes(encode(mark))
        print(variant, first, last, mark["proof"], flush=True)


if __name__ == "__main__":
    collect(*sys.argv[1:3], *map(int, sys.argv[3:5]))
