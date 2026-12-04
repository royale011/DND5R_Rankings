"""One actual check using a readied advantage spell and a separate printed die."""
from fractions import Fraction as F
from functools import lru_cache
from itertools import product

def passive_save_bonus(card,attribute):
    """The printed Valiant feature is a permanent saving-throw modifier."""
    if card.cls!="Captain" or card.lv<3:return 0
    from physiology import save_profs
    return 0 if attribute in save_profs(card) else card.prof//2


def paid_save_reroll(single_die,initial,limited):
    """The printed failed saving throw permits one fresh D20 and one Moxie.
    Initial advantage has already been resolved. With one charge the retained
    successful base checks plus recovered failures are disjoint outcomes."""
    return initial+(1-initial)*single_die if limited else initial


@lru_cache(maxsize=65536)
def advantage_sources(card,allowed,*,documents=False):
    """Return (spell, number of separately timed checks covered, retains concentration).

    The three documents are 65 minutes apart, allow short preparations and share
    a single limited levelled cast. The instantaneous observation has no such
    grace period without a real briefing.
    """
    if not allowed:return ()
    result=[]
    if (documents or card.ready) and card.access("Foresight"):
        result.append(("Foresight",3 if documents else 1,True))
    source=card.access("Enhance Ability")
    if source:
        uses=1
        if documents and source in ("精通","法术精通"):uses=3
        if documents and card.cls=="Sorcerer" and card.sheet=="侦察卡" and source!="祈愿复制":uses=2
        result.append(("Enhance Ability",uses,False))
    return tuple(result)


def remaining_rank(card,spell):
    """Current highest unspent spell slot after paying for this specific buff."""
    slots=list(card.slots)
    cost=card.base_access(spell)
    if cost in ("精通","招牌","子职免槽","秘奥"):return max((i+1 for i,v in enumerate(slots) if v),default=0)
    minimum=9 if spell=="Foresight" else 2
    if not cost and card.access(spell)=="祈愿复制":minimum=9
    ix=next((i for i,v in enumerate(slots) if v and i+1>=minimum),None)
    if ix is not None:slots[ix]-=1
    return max((i+1 for i,v in enumerate(slots) if v),default=0)


@lru_cache(None)
def dice(count,sides):
    return tuple(map(sum,product(range(1,sides+1),repeat=count)))


def single_candidates(card,rule,ability,action,allowed,roll):
    kind=rule["task"]
    if kind=="addToActionCheck":
        if not action or rule["action"]!=action:return
    elif kind=="addToFailedCheck":
        if ability not in rule["abilities"]:return
    elif kind=="oneAllyOrSelfD20Die":
        if not card.ready or "ability" not in rule["tests"]:return
    else:return
    sources=advantage_sources(card,allowed)
    if not sources:return
    from task_permissions import has_cantrip
    for spell,_,free_concentration in sources:
        if kind=="addToFailedCheck" and rule.get("flatAbility"):
            bonuses=(card.stat(rule["flatAbility"])+remaining_rank(card,spell),)
        else:bonuses=dice(rule.get("number",1),rule["die"])
        guide=dice(1,4) if free_concentration and has_cantrip(card,"Guidance") else (0,)
        p=sum(roll(b+g,1) for b in bonuses for g in guide)/(len(bonuses)*len(guide))
        label=spell+"＋"+rule["feature"]
        if guide!=(0,):label+="＋神导术"
        yield p,label


@lru_cache(maxsize=4096)
def documents(dc,modifier,floor,sides,energy,number_with_advantage,has_guidance=False,free_concentration=True):
    """Expected fraction of three successful Studies. Assign a limited advantage
    before seeing that document. Only a failed base roll turned into a success
    consumes an Observant Mind die. Each Study is a separate turn."""
    @lru_cache(None)
    def next_document(left,stock,adv_left):
        if left==0:return F()
        options=[]
        # Foresight has to be cast before the first reading if it will cover
        # all three. A one-time 1-hour Enhance Ability may instead wait.
        available=(True,) if adv_left>=left and free_concentration else ((False,True) if adv_left else (False,))
        for buff in available:
            remaining=adv_left-int(buff)
            future=next_document(left-1,stock,remaining)
            spent=next_document(left-1,stock-1,remaining) if stock else F()
            guides=range(1,5) if has_guidance and (not buff or free_concentration) else (0,)
            total=F()
            for face in range(1,21):
                weight=F(2*face-1,400) if buff else F(1,20)
                for g in guides:
                    base=max(face,floor)+modifier+g
                    if base>=dc:outcome=1+future
                    elif stock:
                        rescued=F(min(sides,max(0,sides-(dc-base)+1)),sides)
                        outcome=rescued*(1+spent)+(1-rescued)*future
                    else:outcome=future
                    total+=weight*outcome/len(guides)
            options.append(total)
        return max(options)
    return next_document(3,min(max(energy,0),3),min(3,number_with_advantage))/3
