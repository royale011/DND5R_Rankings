"""Rejoin the fork on schedule, including when nobody sent word."""

import sys
from pathlib import Path

from strength.storage import ROOT

from . import fork_follow as c
from .chain_catalog import require
from .continuity_edition import opened, seal
from .ritual_trials import load, record
from .validation import verify_bundle

f = c.f


def binding(parent, out):
    require(not out.resolve().is_relative_to(ROOT.resolve()), "external only")
    dest = out / "programs"
    dest.mkdir(exist_ok=True, parents=True)
    codes = {}
    for k, h in load(parent, "links").items():
        before = parent / "programs" / h
        verify_bundle(before, h)
        files = opened(before)
        book = "adventure/ambush.mjs"
        f.change(
            files,
            book,
            [
                (
                    "  function wholeAtShop(){",
                    """  // The driver can act only on local information. No knowledge
  // of the other party's condition or even whether they are coming.
  function keepAppointment(){
    const who=driver,from=camp(s.now,lastDawn);
    need(who&&trip.split&&!trip.meeting&&s.now<from,'different return agreement');
    wait(from);
    need(wholeAtShop()&&here(who,'village')&&trip.received<=from,'unaccepted wagon');
    const before=body()[ids.indexOf(who)];
    h.party.rests.begin(who,'long',{site:'village'});
    wait(from+8*H);
    const done=h.party.rests.finish(who);
    need(done.status==='finished'&&h.party.rests.apply(done.recovery).status==='applied','no driver recovery');
    returning=true;
    const declare=view(who).attempts.find(v=>v.adapterId==='join-at-fork');
    need(declare,'no walk to fork');
    const elapsed=start(who,declare);
    wait(s.now+elapsed);
    need(lastAction(who)?.status==='completion'&&at(who)==='junction'&&trip.meeting.at===s.now,'on foot');
    returning=false;
    // Do not disclose the remote bodies in the travel receipt.
    const {member,start:leave,at:reached,seconds}=trip.meeting;
    delete trip.meeting;
    return {member,from,leave,reached,seconds,before,after:body()[ids.indexOf(member)]};
  }
  function wholeAtShop(){""",
                ),
                ("mark,waitAtFork,order:plan.order", "mark,waitAtFork,keepAppointment,order:plan.order"),
            ],
        )
        f.change(
            files,
            "adventure/well_practice.mjs",
            [
                (
                    "  t.player.wait(times.horizon);",
                    "  const rendezvous=t.player.keepAppointment();\n  t.player.mark('alone');t.player.wait(times.horizon);",
                ),
                ("return {q,firstWest:", "return {q,rendezvous,firstWest:"),
            ],
        )
        codes[k] = seal(dest, files).name
    if not (out / "links.gz").exists():
        record(out, "links", codes)
    require(load(out, "links") == codes, "different courier")
    return codes


def called(x):
    return x["q"]["route"] == "split" and not x["meeting"]


def run(home, n):
    require(1 <= n <= 16, "physical")
    out = home / "return"
    codes = binding(home / "care", out)
    for g in f.groups():
        if g[0] != "split":
            continue
        rows = [x for x in c.events(home, g) if called(x)]
        for typ in ("aid", "faces"):
            data = [x for x in rows if ("d4" in x["q"]) == (typ == "faces")]
            tag = c.name(g) + "-" + typ
            code = codes[typ + "-" + ("main" if g[2] == "full" else str(g[3]))]
            c.launch(out, tag, code, [x["q"] for x in data], n)


if __name__ == "__main__":
    run(Path(sys.argv[1]), int(sys.argv[2]))
