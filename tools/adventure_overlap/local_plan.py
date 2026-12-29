"""Selection for matched, already qualified numerical work only. No device startup."""

from collections import defaultdict
from statistics import median


def candidate(rows, valid_depths, verified_hash):
    # Keep a simple inline path as the control. Use the first three trials
    # for selection, then require a material gain in a separate time window.
    # Failed/unavailable returns None, never permission to use a device.
    paired = defaultdict(dict)
    if not verified_hash or 1 not in valid_depths:
        return None
    for row in rows:
        d = row["depth"]
        arm = row["mode"], d
        trial = row["round"]
        if d not in valid_depths:
            continue
        if (
            d not in (1, 2, 3)
            or arm[0] not in ("inline", "threads", "native")
            or row.get("profiled", arm[0] != "threads")
            or row["count"] != 256
            or row["proof"] != verified_hash
            or not 0 < row["first"] <= row["total"]
            or trial in paired[arm]
        ):
            return None
        paired[arm][trial] = row["total"]
    if (
        any(set(values) != set(range(6)) for values in paired.values())
        or ("inline", 1) not in paired
    ):
        return None

    def price(key, begin):
        return median(paired[key][q] for q in range(begin, begin + 3))

    control = ("inline", 1)
    optimum = min(price(k, 0) for k in paired)
    k = min(
        (k for k in paired if price(k, 0) <= optimum * 1.05),
        key=lambda x: (x[1], price(x, 0)),
    )
    wins = sum(paired[k][q] < paired[control][q] for q in range(3, 6))
    if (
        price(k, 0) >= 0.9 * price(control, 0)
        or price(k, 3) >= 0.9 * price(control, 3)
        or wins < 2
    ):
        k = control
    return dict(
        method=k[0],
        slots=k[1],
        firstThreeMS=price(k, 0) / 1e6,
        heldOutMS=price(k, 3) / 1e6,
        heldOutBaseMS=price(control, 3) / 1e6,
        heldOutWins=sum(paired[k][q] < paired[control][q] for q in range(3, 6)),
        rankEligible=False,
    )
