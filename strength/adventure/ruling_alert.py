"""Only select both pre-armed guards if the alert preceded their own turns."""

from . import museum_evidence as face
from . import museum_flight as flight
from .chain_catalog import require


def before(order, channel):
    # At these positions the route of a shout from the west guard to
    # either post via the open duct is below the minimum Very Loud roll.
    require(channel in ("confirmed", "explicit", "muffled", "prior"), "unknown alarm")
    require(
        len(order) == 4 and set(order) == {"wizard", "owl", "west", "aisle"},
        "wrong initiative",
    )
    circle = order[order.index("wizard") :] + order[: order.index("wizard")]
    available = circle.index("west") < circle.index("aisle") < circle.index("owl")
    return channel == "prior" or (channel == "explicit" and available)


def scenarios(results, modes, repeats):
    require(face.audible(70, 50) == 1, "audibility not guaranteed at assumed volume")
    seeds = sorted({k[2] for k in results})
    for mode in modes:
        for seed in seeds:
            for channel in ("confirmed", "muffled", "explicit", "prior"):
                row = dict(
                    seed=seed,
                    mode=mode,
                    channel=channel,
                    pairs=repeats,
                    ready=0,
                    reached=0,
                    reference=0,
                    changed=0,
                    net=0,
                )
                for n in range(repeats):
                    # No read of the attack rolls or of the delivery ledger
                    # until the posts have made their decisions.
                    ready = before(flight.initiative(seed, n), channel)
                    chosen = "warn-both" if ready else "high-double-ward"
                    key = (mode, seed, n, chosen)
                    a = results[("Rogue", *key)]
                    b = results[("Ref", *key)]
                    row["ready"] += int(ready)
                    row["reached"] += int(a)
                    row["reference"] += int(b)
                    row["changed"] += int(
                        a != results[("Rogue", mode, seed, n, "high-double-ward")]
                    )
                    row["net"] += int(a) - int(b)
                yield row
