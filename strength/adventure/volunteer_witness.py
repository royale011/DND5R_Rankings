"""Second pass on confirmed meetings only. Re-read the real surviving garrison by name."""

from unittest.mock import patch

from strength.adventure import station_events as site
from strength.adventure.chain_catalog import require

if __package__:
    from . import volunteer_crew as crew
else:
    import volunteer_crew as crew


def station_witness(key, team, hero, seed, board, cost, mode, plan, receipt):
    evidence = []
    prior = site.Station.report
    transfers = {}
    existing = crew.base.post.retrieve
    door = crew.later.trial.return_trip.sortie_access
    follow = door.attempt

    def initial(g):
        result = existing(g)
        if result is not None:
            transfers[id(g.station)] = (g.keeper, result[-1])
        return result

    def handoff(g, index):
        h = follow(g, index)
        if h is not None:
            transfers[id(g.station)] = (index, h.i)
        return h

    def record(g, **kwargs):
        x = prior(g, **kwargs)
        if x["handed"] and id(g) in transfers:
            old_holder, new_holder = transfers.pop(id(g))
            local = [n for n in site.DEFENDERS if g.roster[n].hp or g.roster[n].stable]
            require(
                not g.active
                and g.defeated == site.ENEMIES
                and g.aid_at is not None
                and g.roster[site.NOR].hp
                and set(local) - {site.NOR},
                "check live survivors",
            )
            evidence.append(
                {
                    "intervened": g.aid_at,
                    "count": x["confirmed"],
                    "holder": old_holder,
                    "recipient": new_holder,
                    "nor": g.roster[site.NOR].hp,
                    "court": "/".join(
                        n for n in site.COURT if n in local and n in g.withdrawn
                    ),
                    "office": "/".join(n for n in site.INSIDE if n in local),
                    "trail": "/".join(n for n in site.TRAIL if n in g.trail_alive),
                    "opponents": len(g.defeated),
                }
            )
        return x

    with (
        patch.object(site.Station, "report", record),
        patch.object(crew.base.post, "retrieve", initial),
        patch.object(door, "attempt", handoff),
    ):
        current = crew.probe(
            key, team, hero, seed, mode, board, cost, None, "station", plan, "live"
        )
    require(len(evidence) == 1, "no witnessed meeting")
    details = dict(zip(crew.base.DETAIL, current[0], strict=True))
    counts = dict(zip(crew.METRICS, current[1], strict=True))
    require(
        counts["delivery"]
        and details["confirmed"] == receipt["confirmed"]
        and details["loss"] == receipt["loss"]
        and details["slots"] == receipt["slots"]
        and details["task"] == receipt["task"],
        "changed mission",
    )
    result = evidence[0]
    require(result["court"] or result["office"], "check other militia")
    if current[2]:
        z = current[2][2]
        replay = z.get("fork", z["wait"])
        require(
            result["recipient"] == replay["deliveredBy"]
            and result["holder"] == replay["courier"],
            "unverified visitor",
        )
        result.update(
            when="late",
            carrier=replay["courier"],
            recipient=replay["deliveredBy"],
            delay=replay["delay"],
            woke=replay["woke"],
            recovered=replay["recovered"],
        )
        require(
            bool(result["recovered"]) == (result["carrier"] != result["recipient"])
            and replay["metNor"]
            and replay["met"]
            and not replay["remaining"],
            "stale stone",
        )
    else:
        result.update(
            when="early",
            carrier=details["departed"] - 1,
            recipient=result["recipient"],
            delay="",
            woke="",
            recovered=details["signal"],
        )
    require(
        result["holder"] == result["carrier"]
        and bool(result["recovered"]) == (result["holder"] != result["recipient"]),
        "wrong carrier",
    )
    return result
