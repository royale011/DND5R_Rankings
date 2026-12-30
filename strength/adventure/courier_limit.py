"""Use the same tunnel for the whole footprint of a pursuer and for the traveller."""

from functools import lru_cache
from itertools import pairwise, product

from . import dens_grid as board
from .cove_eye_edition import install
from .field_profiles import require
from .live_pilot import HERE, sha
from .signal_ledger import values


def constrain(files):
    install(
        files,
        "contest_space.mjs",
        [
            (
                "import { occupied, line }",
                "import {solid as gallery} from './dens_board.mjs';\nimport { occupied, line }",
            ),
            (
                "  function solid([x,y,z]){",
                """  function solid([x,y,z]){
    // The western part of B13 lies outside the previous tunnel mask.
    // The east ridge is in the mask. Apply it even between two stops.
    const boundary = y===75 ? 165 : y===70 ? 150 : y===65 ? 145 : 140;
    if(y<80 && x>boundary && gallery([x,y,z]))return true;""",
            ),
        ],
    )
    return files


def manifest(before):
    (prior,) = values((HERE / "courier_foot_parent.json").read_bytes())
    name = "contest_space.mjs"
    b = prior[name].encode()
    require(sha(b) == before[name], "changed B13 map")
    return {**before, name: sha(constrain({name: b})[name])}


@lru_cache(maxsize=2048)
def possible(size, src, dst):
    for cell in board.sweep(src, dst):
        for i, j in product(range(size), repeat=2):
            x = cell[0] + (i - size // 2) * 5
            y = cell[1] + (j - size // 2) * 5
            # Centre positions in the upper room on map 7.2.
            if (
                y >= 80
                or x <= 140
                or (y == 75 and x <= 165)
                or (y == 70 and x <= 150)
                or (y == 65 and x == 145)
            ):
                continue
            if board.wall((x, y, cell[2])):
                return False
    return True


def conflict(r):
    room = r["carrierTest"]["room"]["room"]
    if not room:
        return None
    for turn, _, op, *args in room["tape"]:
        if op != "flight":
            continue
        actor, v = args
        for src, to in pairwise(v["cells"]):
            if not possible(3 if actor == "Sablewing" else 1, tuple(src), tuple(to)):
                return [turn, actor, src, to]
    return None
