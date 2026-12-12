"""Source pins and narrow hooks for the staged (never the parent) runtime."""
from .live_pilot import sha
from .native_edition import once

I = 'items.json'
S = 'spells/spells-xphb.json'
B = 'book/book-xphb.json'
PINS = {
    'Alchemy Jug': (I, '/item/61', '110c66e17168275a208d567a246ecba15c8c2bfc4ce6d076eb4bb0bf4d937210'),
    'Barrel': (I, '/item/186', 'b2b272465e91e41d1c819693c22bba9ffc2daa58de3045ef07b83a77b82c715c'),
    'Chime of Opening': (I, '/item/446', '1ff64f901c9d95e3abf2d34e944c922efb07d1b5e691207ca2c495c60930f7c1'),
    'Helm of Comprehending Languages': (I, '/item/1025', 'fd4e6809a599ccb144e3283dbd1155923e1e9dec1a7e16e133b983d0adfe97dc'),
    'Helm of Telepathy': (I, '/item/1031', '67bff3309703ba7d001abf3d14c0543fe61b698a26ca5c29ad5b99e27fef5003'),
    'Lock': (I, '/item/1282', 'be5014a16a65f03fdb365150d9040aec42f43ade6680359f144595d8950e43c5'),
    'Ring of Animal Influence': (I, '/item/1825', 'b5b81f8b2abf8faafbfbb50a727d7d15521c49823c56ee84d4a5f896558506b4'),
    'Sending Stones': (I, '/item/2043', '37a7f2cfa38385f2cf352269a82e97aad71a8f5856af1d0764e425e8c7f2cabe'),
    'Spell Scroll (Level 1)': (I, '/item/2194', 'f423f7059fc2b815975a5af7f61a664a807619a1e131e0f1977692fce7abfe76'),
    "Thieves' Tools": (I, '/item/2383', 'd2899167ad593ea40eeb8ce64ae7c8f1ffe08e681ec7e3d8cd8076415b96cfc5'),
    "Weaver's Tools": ('items-base.json', '/baseitem/219', 'd14b9ac826e20b7e7f923d9089e9904afa619e68b4725c0757aa68dc008bc917'),
    'Comprehend Languages': (S, '/spell/60', '967125267246f3836de664c4659ff628a35e36a048c83f98da314c1fa61b1141'),
    'Knock': (S, '/spell/203', 'acf13049fac445fa84085a53b7d1ba6176d28c1b321430ec8eb10ffb685f8d2a'),
    'Sending': (S, '/spell/300', '159b5c0c60f6b20be9cdb0e59b5af99799f809b0c1eddaf52fe2d7fde2dbf59e'),
    'Speak with Animals': (S, '/spell/317', 'af0293b0bca4fc2e77e9dad309f9ea9c3d0da55466c574681e6707b6617115c4'),
    'Suggestion': (S, '/spell/331', 'ce6e1666bc0f11c64a63e4f3199df2102f01a4d437a81cd2726c487d44a6d669'),
    'Teleport': (S, '/spell/350', '97247c2523e710db51eed7ee2d7b964cf242d6d48506cc05c12cee175e45e1bc'),
    'Scrying': (S, '/spell/296', '3bc2c041774eb53be97a2eebba6eafae7fa4010b2fb99bd34f9cca06ed340586'),
    'Telepathy (rule)': ('variantrules.json', '/variantrule/219', '946a3b9492e032bbf4c222274822720b4d42127e12634d34c1be569e3816328e'),
    'Tool Proficiency': (B, '/bookData/0/data/6/entries/5/entries/3', '884fd701386d9735daafbb93eac90e25f68f8c447e81c98b2782163758625a21'),
    'Rogue starting tools': ('class/class-rogue.json', '/class/1/startingProficiencies', '1696838d64828bddfa21538bb8de6a782a45a2c66e6ea5d203945f83eb9ae092'),
    'Longer Casting Times': (B, '/bookData/0/data/7/entries/3/entries/4/entries/3', 'f749336b729819fc2c6bbea2b925d6162c84fc74efdff60ae72b32c1b40b086c'),
    'Scribing Spell Scrolls': (B, '/bookData/0/data/6/entries/10/entries/3', '99a42a44110eeede69507acb2c4dd0816358e376075ff0af6838e18f41c8e80f'),
    'Spells Cast from Items': ('book/book-xdmg.json', '/bookData/0/data/6/entries/8/entries/5/entries/3', '78517e3f083a0b895b1f3932a99948e44da0a854ef331fe37fcf7874e8b006df'),
}


def inventory(raw):
    """Only the referee, not the per-Actor IO, receives this stock capability."""
    if sha(raw) != '0327c35e487d4c0d5285687166b811c6f0eb43aebdbcb9821330632923f46a2f':
        raise ValueError('unreviewed controlled inventory')
    raw = b"import {civilStock} from './controlled_civil.mjs';\n" + raw
    return once(raw, b'return Object.freeze({forActor,adapters,bindSession,',
                b'return Object.freeze({civil:civilStock({stock,insert,notify,free}),forActor,adapters,bindSession,')


def runtime(raw):
    """Dispatch in the existing loop; don't run a second set of test characters."""
    raw = b"import * as civil from './controlled_civil.mjs';\n" + raw
    for old, new in (
        ('function open({level,subject,mode,seed,variant,quarter,holySymbol})',
         'function open({level,subject,mode,seed,variant,quarter,holySymbol,kit,stoneBearer})'),
        ('  const inventory=createCastingInventory',
         '  items.push(...civil.equipment(rule,kit,stoneBearer));\n  const inventory=createCastingInventory'),
        ('actors:IDs.map(id=>({id,hands:', 'actors:[...IDs,...civil.recipients].map(id=>({id,hands:'),
        ('ac:ac(id)});', 'civil:inventory.civil.carried(id),ac:ac(id)});'),
        ('budget:{kind:mode,payers:', 'expedition:{kit,stoneBearer},budget:{kind:mode,payers:'),
        ('  return {roster,before,log,party,',
         '  return {civil:inventory.civil,rule,ids:IDs,features,walk,options,member,fillFocus,roster,before,log,party,'),
        ('  switch(scenario){',
         '  if(civil.routes[scenario])return civil.perform(w,scenario,t,option);\n  switch(scenario){'),
        ("arm='both',holySymbol=true", "arm='both',holySymbol=true,kit=false,stoneBearer='garrison'"),
        ('seed,variant,holySymbol,registeredKeys:', 'seed,variant,holySymbol,kit,stoneBearer,registeredKeys:'),
        ('  const opts={level,subject,mode,seed,variant,holySymbol};',
         "  check(typeof kit==='boolean'&&['garrison','depot'].includes(stoneBearer),'invalid expedition setup');\n"
         '  const opts={level,subject,mode,seed,variant,holySymbol,kit,stoneBearer};'),
        ("'5.3','7.0','10.2'", "'5.3','7.0','7.2','7.3','8.2','10.0','10.1','10.2'"),
        ('gap:gaps[scenario]??null', 'gap:civil.routes[scenario]?.gap??gaps[scenario]??null'),
    ):
        raw = once(raw, old.encode(), new.encode())
    return raw
