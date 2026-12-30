"""Fixed delay control for the V9 crossing. The controller receives no timetable."""

import sys
from pathlib import Path
from unittest.mock import patch

from . import exhibit_duty as prior


def plans():
    for q in prior.plans():
        if q["decision"] == "immediate":
            yield q | {"decision": "delay"}


def driver():
    return (
        prior.driver()
        .replace("p.wait(close);", "p.wait(close+306);")
        .replace("if(x.decision!=='immediate'){", "if(x.decision==='listen'){")
    )


if __name__ == "__main__":
    r = Path(sys.argv[1])
    opts = list(plans())
    js = driver()
    with (
        patch.object(prior, "plans", lambda: iter(opts)),
        patch.object(prior, "driver", lambda: js),
    ):
        prior.execute(r, int(sys.argv[2]))
