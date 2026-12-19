"""The same line of sight and cover values on both sides of a rescue signal."""

from .cove_eye_edition import install


def apply(files):
    install(
        files,
        "bearing_alarm.mjs",
        [
            (
                "import { lane } from './bearing_lane.mjs';",
                "import {lane,shield as shelter} from './harbour_optics.mjs';",
            ),
            (
                "      const base = form.wizard ? 10 + a.p.stat[1] : form.moon ? 13 + a.p.stat[4] : 11;",
                """      const cover=v.post==='cave'?shelter(v.point,p,i):0;
      assert.ok([0,2,5].includes(cover));
      const base = cover + (form.wizard ? 10 + a.p.stat[1] : form.moon ? 13 + a.p.stat[4] : 11);""",
            ),
            ("const v0 = { turn, id: v.id,", "const v0 = { cover, turn, id: v.id,"),
        ],
    )
    return files
