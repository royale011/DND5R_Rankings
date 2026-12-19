"""Pinned CM contagion plus narrow current spell/physical rules for the 3B slice."""
from . import party_edition
from .live_pilot import ROOT,encode,sha
from .module_loot_review import Sources,at

# Additional reviewed document pins, not a substitute for the parent gitlink,
# source HEAD and committed blobs verified by Sources.
DOCUMENTS={
    'adventure/adventure-cm.json':'3820d40bec794d24d78b9794ed457b2c1964cb2c647b79286d2f57f2ed822cec',
    'bestiary/bestiary-mm.json':'1de17a0363f1a74cf2f31fa4016677a72b102bd16e045680e46f40114eb0a5e8',
    'book/book-xdmg.json':'470dea013ba2fbb1ec0c063aac0e2fc157f726d7efaca584cfb4256ca402e701',
    'book/book-xphb.json':'68a466006371a0c1863da6851c3cc2d1f968ce569a7795c9c190a3293795eaba',
    'conditionsdiseases.json':'c561fbf148e1dd2c9db7a93ec8892af5b7c4ebdd6b2de2fcc7882d2796d6bef3',
    'items-base.json':'73b9e26b579de8a2410a5a1f9964046e3aca2c62ea490b991ca0c52688685a0e',
    'items.json':'044746d2f531ff83174fe327c9a6592a132607e17f66a8a2a546a904f28d5155',
    'spells/spells-xphb.json':'4f5dc87ee487a9c2efb461bfe392cb5a7f4a47757edd8a87ab58d3821728dcf7',
    'trapshazards.json':'39bd15786998836699bbd3f6ae7b91868e5bc5589bef19473eacb0bc4532035f',
    'variantrules.json':'497cc894d3c2680c170cb29d827d48597670b0ba033e2691d8b92e6e4c056c6c',
}

def verified_rows(pins):
    source=Sources(ROOT,SOURCE);rows={}
    for key,(path,pointer,expected) in pins.items():
        rel=path.removeprefix('5etools-src/data/')
        party_edition.require(path=='5etools-src/data/'+rel and rel in DOCUMENTS,'unexpected source path: '+path)
        doc=source.read(path)
        party_edition.require(source.document_hashes[path]==DOCUMENTS[rel],'changed source document: '+rel)
        obj=at(doc,pointer)
        party_edition.require(sha(encode(obj))==expected,'review changed source object: '+key)
        origin=key.split(':',1)[0] if ':' in key else 'CM'
        row={'source':obj.get('source',origin),'name':obj.get('name',key.split(':')[-1])} if isinstance(obj,dict) else {'source':origin,'name':key}
        rows[key]={'ref':party_edition.source_ref(path,pointer,row),'objectSha256':expected}
    return rows

SOURCE='59e39dfbedd660ddaa044eed05972fe52c1b1f0c'

# Exact object hashes are filled from the independently reviewed design pins;
# no source label or additionalSpells metadata supplies runtime permission.
PINS={'MM:Commoner': ('5etools-src/data/bestiary/bestiary-mm.json',
                 '/monster/86',
                 'e4e875a5bb8ce4a55b9ecf24a58513041846c1dd2cb9e4e6fc7dd74dc3486a96'),
 'XDMG:Elixir of Health': ('5etools-src/data/items.json',
                           '/item/717',
                           '0684fc15770f711b071e5e8601ac9ec4761daa14c8fa6a976ce4aaa333a8fb2f'),
 'XDMG:Sight Rot': ('5etools-src/data/conditionsdiseases.json',
                    '/disease/22',
                    '191b1178bd080830e2cfbfcfd51d79fcb9844c90c3efa78aefb393d24b1d6276'),
 'XDMG:Travel Pace': ('5etools-src/data/book/book-xdmg.json',
                      '/bookData/0/data/1/entries/8/entries/6/entries/3',
                      'be4d79b116f01e6c9e4949385bdd38a3ef5e82e5f97a42b6b8731c4afce167bf'),
 'XDMG:Using a Potion': ('5etools-src/data/book/book-xdmg.json',
                         '/bookData/0/data/6/entries/8/entries/2/entries/3/entries/1',
                         '5ec0190bd29b1e0c26efd22326f4afc9591a0984d27f00daef90b3dd37f23cc4'),
 'XPHB:Backpack': ('5etools-src/data/items.json',
                   '/item/159',
                   '0637e06796e3c37003f52742227b5f1ec66e15ae4dd0aafc34264e387fb0f41f'),
 'XPHB:Carrying Capacity': ('5etools-src/data/variantrules.json',
                            '/variantrule/24',
                            'd3ebf266863b9e2375076c3823b68c07acc589a024d41d1e9461db25840ab0f6'),
 'XPHB:Create Food and Water': ('5etools-src/data/spells/spells-xphb.json',
                                '/spell/80',
                                'b672ddb56f20819069a6f0204419a5715f00f1c4c7825a088d9e9242f35c76ea'),
 'XPHB:Cure Wounds': ('5etools-src/data/spells/spells-xphb.json',
                      '/spell/86',
                      'd4a7307827bbabaa9a876010c59b0e07647a60c170dce2fadf7ba94ea15752ba'),
 'XPHB:Dehydration': ('5etools-src/data/trapshazards.json',
                      '/hazard/11',
                      'da792b25f3981deb27d1a660151948ffe7e3a0b1d322489b1ee936a701c08bff'),
 'XPHB:Exhaustion': ('5etools-src/data/conditionsdiseases.json',
                     '/condition/7',
                     '8f0c39fe8ea53634c2f6d39f47b55b05a81f1b5f0c0cb6f95dc7adc02d42a3ae'),
 'XPHB:Goodberry': ('5etools-src/data/spells/spells-xphb.json',
                    '/spell/164',
                    '80c1a54f712e96e391b77c3cf4d9b5288f9d83e1754d60cf08db5fb165b5c3bd'),
 'XPHB:Greater Restoration': ('5etools-src/data/spells/spells-xphb.json',
                              '/spell/168',
                              '8b8d7f05a04f92378b05515e07c7450a108046772ac124cb640fe7a498dfbb38'),
 'XPHB:Heal': ('5etools-src/data/spells/spells-xphb.json',
               '/spell/179',
               'e827fecd686541889a3680e81c040c0911de632185cf8aa609e3b042c2528977'),
 'XPHB:Healing Word': ('5etools-src/data/spells/spells-xphb.json',
                       '/spell/180',
                       '741ab26ef073d5ff4c029f5ecf6797ae9735fa5a784dc81e7786358799b9c6c7'),
 'XPHB:Lesser Restoration': ('5etools-src/data/spells/spells-xphb.json',
                             '/spell/207',
                             '51f4d8279f4cc3aae3b0680b1d6cbd5fed305ba43c0d8b154015044f078c9a47'),
 'XPHB:Long Rest': ('5etools-src/data/variantrules.json',
                    '/variantrule/147',
                    '8e4401307279c9fdaa94916ce964a32b34a8b4008edcd7ea3f6ac96fb2a85052'),
 'XPHB:Mage Armor': ('5etools-src/data/spells/spells-xphb.json',
                     '/spell/216',
                     '2f279cbeb120b134c4a29ad92ccc97a127cf933dd1cef433423d4b9503d85bab'),
 'XPHB:Malnutrition': ('5etools-src/data/trapshazards.json',
                       '/hazard/45',
                       'f3cb8eb5ca234fb8bf3c049f17769425f9e7fed7b55b438f9ed3aa42a46c7a2c'),
 'XPHB:Purify Food and Drink': ('5etools-src/data/spells/spells-xphb.json',
                                '/spell/279',
                                '86698f71d3894b8bf7a72b3d98f570df309c32b9e64b9ed38e0384fa870fe1ce'),
 'XPHB:Rations': ('5etools-src/data/items.json',
                  '/item/1797',
                  'e2e592fb57fdf2164f7d46300fc471f4a96231ee60fa18800c719e23c76edab3'),
 'XPHB:Sack': ('5etools-src/data/items.json',
               '/item/1965',
               '5c77ed45918b43a27909e8e892f4e32376235639fa6262b15aeddf88dfe27098'),
 'XPHB:Short Rest': ('5etools-src/data/variantrules.json',
                     '/variantrule/195',
                     '3d5bd4a9cef1c5f5969b0678efc54ee84ec456d4865da3eb2b0a764ea4a824cd'),
 'XPHB:Travel Pace': ('5etools-src/data/book/book-xphb.json',
                      '/bookData/0/data/1/entries/15/entries/6/entries/3',
                      'f22bdb03fc45241d07ef72bede98a835500222b9924329437d6ff12a72f1acef'),
 'XPHB:Waterskin': ('5etools-src/data/items.json',
                    '/item/2534',
                    '47cfa1c9696d6d0784c7a62cc75a5bb2237a64f05fd2dfc88ddac41a00e89863'),
 'book-access': ('5etools-src/data/adventure/adventure-cm.json',
                 '/adventureData/0/data/18/entries/4/entries/4',
                 '06ab7a03cb16fe74820c4803fffb5ab2451b34202011459b23669b88ac8b0f3a'),
 'book-knowledge': ('5etools-src/data/adventure/adventure-cm.json',
                    '/adventureData/0/data/18/entries/4/entries/5/entries/1',
                    'f61d811cba1cfe37343cc9357da6b8208004c1f89f26c905ae4051ca6ed72326'),
 'candlekeep-collection-wards': ('5etools-src/data/adventure/adventure-cm.json',
                                 '/adventureData/0/data/1/entries/8/entries/1',
                                 '967550eb459d252238e7f2db7fdf866eb48bb428c7115516d1e88a70d4b96deb'),
 'creature-exposure': ('5etools-src/data/adventure/adventure-cm.json',
                       '/adventureData/0/data/18/entries/4/entries/3/entries/0',
                       '0377e230a7495634c6dcd75094588d574006775270a1361e432a4cb60f169b2f'),
 'disease-agency': ('5etools-src/data/adventure/adventure-cm.json',
                    '/adventureData/0/data/18/entries/4/entries/3/entries/2',
                    '407172eae1ccc0abf31bd2a6a7fc767a9709166b231bfcb57128d8e6eff6d104'),
 'disease-timers': ('5etools-src/data/adventure/adventure-cm.json',
                    '/adventureData/0/data/18/entries/4/entries/3/entries/1',
                    'da321310b0075ea1c49bd7826e700a8ef303916f0dd416a758791f10c0e38058'),
 'food-decay': ('5etools-src/data/adventure/adventure-cm.json',
                '/adventureData/0/data/18/entries/4/entries/3/entries/3',
                '952900585b306af376e0d1a5bfb5d455bc64bd17ba7d73daf3fc03c6bf1936c6'),
 'forest-location': ('5etools-src/data/adventure/adventure-cm.json',
                     '/adventureData/0/data/18/entries/5/entries/0',
                     'aaca3f738f5a55153747627a1d5b90ec7deb794c9d857ae32c59dd973e0aec1d'),
 'global-wish-limit': ('5etools-src/data/adventure/adventure-cm.json',
                       '/adventureData/0/data/18/entries/2',
                       'd82837b6b36aef45ef40a1e16e2e66f8b4d3772e4107c5d8080670ba087c0f95'),
 'individual-cures': ('5etools-src/data/adventure/adventure-cm.json',
                      '/adventureData/0/data/18/entries/4/entries/3/entries/4',
                      'd797f82136d1138f8ddf3e552ed5f77b50c45e24db6e59da61b2d89539428caa'),
 'plague': ('5etools-src/data/adventure/adventure-cm.json',
            '/adventureData/0/data/18/entries/4/entries/3',
            '7af6be203aea10b01b578a49fc31c81c2194d452fbefc17cdaadd52a8322d4ac'),
 'victory-not-auto-cure': ('5etools-src/data/adventure/adventure-cm.json',
                           '/adventureData/0/data/18/entries/6/entries/7',
                           'fae2723090a630fa86b4f89eea89810850f2beb8a6b7a0a84e12d8f6461f1825')}

PINS['XPHB:Prone']=('5etools-src/data/conditionsdiseases.json','/condition/23',
    '0a991aba5476f5d5cea8df2d924673346311a9492a7d92cb981d9e25eff68137')

def evidence():
    rows=verified_rows(PINS)
    return {'edition':'source-plague-logistics-v1','sourceCommit':SOURCE,'rules':rows,
        'interpretations':{
          'individualCure':'For this CM contagion only: its open disease-cure permission plus current XDMG Sight Rot naming Heal/Lesser Restoration. No universal old disease cure transfer.',
          'magicalContagion':'CM saprophytic plague is treated as a magical contagion for current Elixir of Health; HP and prior Exhaustion remain independent.',
          'brownMold':'Use the named Brown Mold cold-damage parent; do not add Yellow Mold spores. Outside this logistics slice.',
        },
        'scope':'Initial ordinary roads, finite supplies/actual acceptance, source party rest/preparation, individual contagion and bounded treatment. No complete 3B combat, regional severance or probability.'}
