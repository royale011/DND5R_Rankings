"""Build the same decision code with an optional second, physically separate search."""

from . import gallery_trials
from .chain_catalog import require


def plan():
    code = gallery_trials.DRIVER.read_text()

    def amend(old, new):
        nonlocal code
        require(code.count(old) == 1, "changed approach")
        code = code.replace(old, new)

    amend("priority('investigate')", "priority('perception')")
    amend(
        "const route={scholar,carrier,opener,finder:null,known:false,helpers:[]};",
        "const route={scholar,carrier,opener,finder:null,known:false,helpers:[],source:'gallery'};",
    )
    amend(
        "    if(!route.finder)return false;",
        """    if(!route.finder&&x.otherWall){
      route.source='ore';
      for(const id of ids)assert.ok(move(id,'ore','public-visit'));
      for(const id of order){
        assert.ok(take(p,id,'investigate'));
        if(informed(id)){route.finder=id;break;}
      }
    }
    if(!route.finder)return false;""",
    )
    amend(
        "    for(const id of ids)assert.ok(move(id,'street','public-visit'));",
        """    for(const id of ids){
      if(local(id).at==='ore')assert.ok(move(id,'gallery','public-visit'));
      assert.ok(move(id,'street','public-visit'));
    }""",
    )
    amend(
        "    assert.ok(move(scholar,'ore','public-visit')&&take(p,scholar,'compare-stones')&&move(scholar,'gallery','public-visit'));",
        """    if(route.source==='gallery')
      assert.ok(move(scholar,'ore','public-visit')&&take(p,scholar,'compare-stones')&&move(scholar,'gallery','public-visit'));
    else assert.ok(take(p,scholar,'compare-stones'));""",
    )
    amend(
        "  p.wait(close);",
        """  p.wait(close+x.delay);
  // Delay is fixed before the watch begins. No future patrol is visible.""",
    )
    amend(
        "    if(local(opener).work.tool){", "    if(local(opener).work.tool&&!x.glass){"
    )
    return code
