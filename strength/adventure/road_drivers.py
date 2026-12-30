"""Compose the observers without copying the native case driver or changing its byte identity."""

from pathlib import Path

from .chain_catalog import require

HERE = Path(__file__).parent


def replace(text, a, b):
    require(text.count(a) == 1, "changed replay seam " + a)
    return text.replace(a, b)


def section(stem):
    return (HERE / ("road_" + stem + ".js.inc")).read_text()


def materialize(root, kind):
    out = root / "observers"
    out.mkdir(exist_ok=True)
    code = driver(kind)
    path = out / ("road_" + kind + ".mjs")
    if not path.exists():
        with path.open("x") as f:
            f.write(code)
    require(code == path.read_text(), "obsolete driver")
    return path


def driver(kind):
    text = (HERE / "road_run.mjs").read_text()
    if kind in ("field", "magus"):
        script = driver("detail")
        script = replace(
            script,
            "const examination={track,travel,",
            "const examination={time:reg.visit.read(),track,travel,",
        )
        script = replace(
            script, "'agreed scout',", "'stow rogue-rapier','agreed scout',"
        )
        if kind == "magus":
            script = replace(
                script,
                "e.at>=10230&&['warlock','rogue']",
                "e.at>=10230&&['wizard','rogue']",
            )
        return script
    if kind == "detail":
        code = driver("team")
        code = replace(
            code,
            "process.env.STEADING_GUIDE=spec.guidance;",
            "process.env.STEADING_BODY=spec.terrain;\nprocess.env.STEADING_GUIDE=spec.guidance;",
        )
        code = replace(
            code,
            "if(p.active()&&dispatched===null)search();",
            "// The two designated field members make their choices on their own turns.",
        )
        return replace(
            code,
            "'second-return','stand-by'",
            "'agreed scout','scout at base','second-return','stand-by'",
        )
    if kind == "run":
        return text
    start = "const t=openSteadingGuide"
    close = "console.log(JSON.stringify({spec,...evidence,rankEligible:false}));\n"
    if kind in ("relief", "search", "scout"):
        injection = "assert.ok(['quiet','loud'].includes(spec.latch));\nprocess.env.STEADING_LATCH=spec.latch;\n"
        end = section("receipt")
        if kind in ("search", "scout"):
            end = replace(
                end,
                "'meet-start',",
                "'meet-start','ask-survivor','describe-fall','inspect companion','take-over',",
            )
        if kind == "scout":
            text = replace(
                text, "{seed,...scenario}", '{seed,...scenario,access:"foot"}'
            )
            end = replace(
                end, "'meet-start',", "'meet-start','D33 shim gives way','paper-take',"
            )
            end = replace(end, "const whom='warlock'", "const whom='rogue'")
            end = replace(
                end,
                "const legs={meeting,",
                """const spike=t.referee.stock.inventory.inspect('d33-shim-spike');
const legs={spike:[spike.holder,spike.alive,spike.lb,spike.quantity],meeting,""",
            )
    else:
        require(kind in ("clinic", "surface", "limits", "team"), "unknown replay")
        end = section("treatment")
        injection = "process.env.STEADING_BODY=spec.terrain;\n"
        if kind == "clinic":
            injection = "assert.ok(['sidestep','exposed'].includes(spec.heal));\nprocess.env.STEADING_RESPONSE=spec.heal;\n"
            end = replace(end, "e=>e.at>=9724", "e=>e.action==='seek-patient'")
            end = replace(end, "contacts:reg.contactLog,", "")
        if kind in ("limits", "team"):
            track = section("track")
            if kind == "team":
                injection = "process.env.STEADING_GUIDE=spec.guidance;\n"
                track = replace(
                    track,
                    "'meet-start',",
                    "'second-return','stand-by','describe route','found-without-crossing','Guidance','meet-start',",
                )
                track = replace(
                    track,
                    "e.at>=9600&&['wizard','warlock','rogue']",
                    "e.at>=10230&&['warlock','rogue']",
                )
            injection += "process.env.STEADING_LATCH='quiet';\n"
            end = track + replace(
                end, "const treatment={", section("examination") + "const treatment={"
            )
            end = replace(
                end, "...evidence,treatment,", "...evidence,examination,treatment,"
            )
    return replace(replace(text, start, injection + start), close, end)
