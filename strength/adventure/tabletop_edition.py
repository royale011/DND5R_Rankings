"""New referee adapter for the sealed west gallery. Historical engines remain read-only."""

from .aid_edition import seal
from .cove_eye_edition import install
from .field_profiles import require
from .live_pilot import HERE, sha
from .validation import verify_bundle

NEW = ("tabletop_choice.mjs", "tabletop_sound.mjs")


def adapters(files):
    files.update({name: (HERE / name).read_bytes() for name in NEW})
    install(
        files,
        "signal_scene.mjs",
        [
            (
                "import { responders }",
                "import {sounds}from './tabletop_sound.mjs';\nimport { responders }",
            ),
            (
                "aid = responders(h, world, form, mail);",
                "radio=sounds(h,mail), aid = responders(h, world, form, mail,radio);",
            ),
            ("    saying = true;", "    radio.begin(warning());saying = true;"),
            (
                "!cfg.stay && mail.cue() && mail.understood(R) && clock() >= mail.cue().at + 6",
                "!cfg.stay && radio.choose().canGo",
            ),
            (
                "      mail: mail.report(),",
                "      news:radio.read(),mail: mail.report(),",
            ),
            (
                "    aid.fall();\n    const due",
                "    radio.down();aid.fall();\n    const due",
            ),
            (
                "    const notice = mail.understood(R) ? mail.cue().at + 6 : mail.order().limit;",
                "    const notice = radio.choose().start;",
            ),
            (
                "    prepare: mail.record,",
                "    clash:radio.attack,prepare: mail.record,",
            ),
        ],
    )
    install(
        files,
        "signal_party.mjs",
        [
            (
                "responders(h, world, form, message)",
                "responders(h, world, form, message,radio)",
            ),
            (
                "received: message.understood(R) ? message.cue().at : null,",
                "received: radio.choose().start-6,",
            ),
            (
                "const entry = !joined,",
                "const decision=radio.record();\n    const entry = !joined,",
            ),
            (
                "entry && !joined && cfg.jump && cast",
                "entry && !joined && decision.jump && cfg.jump && cast",
            ),
            ("if (find(v, cloak.id))", "if (decision.protect && find(v, cloak.id))"),
            (
                "loc(R) <= cfg.boundary && known === null",
                "loc(R) <= (decision.reckless || concealed() ? 60:110) && known===null",
            ),
        ],
    )
    install(
        files,
        "bearing_alarm.mjs",
        [
            ("index,resolve,understands)", "index,resolve,understands,clash)"),
            ("      log.push(v0);", "      log.push(v0);clash(clock(),i);"),
        ],
    )
    install(
        files,
        "wing_flight.mjs",
        [("check.decision,relief.open)", "check.decision,relief.open,relief.clash)")],
    )
    install(
        files,
        "cove_west_run.mjs",
        [
            (
                "import {reset}",
                "import {emphasis}from './tabletop_choice.mjs';\nimport {reset}",
            ),
            (
                "  const released=team(s);",
                """  const released=team(s);
  if(emphasis(world.situation.signal.style,first))world.situation.lookout.infer='positive';""",
            ),
        ],
    )


def assemble(files, mode):
    adapters(files)
    if mode == "bard":
        from .tabletop_bard import adapt

        adapt(files)
    return files


def build(src, uid, out, mode):
    parent = src / uid
    files = {name: (parent / name).read_bytes() for name in verify_bundle(parent, uid)}
    return seal(out, assemble(files, mode))


def manifest(before, mode):
    # Verify the exact changed sources against their published parents.
    from .tabletop_source import inputs

    files = inputs(mode)
    for name, v in files.items():
        require(sha(v) == before.get(name), "source diverged: " + name)
    return {**before, **{n: sha(b) for n, b in assemble(files, mode).items()}}
