"""Counterfactual parents on the same shelves. These profiles never become ranked identities."""
from functools import cache
from collections import defaultdict
from library import catalogue,Subject,CORE,HERE,write
from books import book_spells,optional_shelves,paired_shelves,scope,VALDA
from equipment_books import items_for,feat_for
from casting_book import base_subject
LABEL='同书本职配对对照'
PREFIX='base:@shelf/'
def regular(cls):return cls+' [已付款本职]' if cls in ('Fighter','Rogue','Ranger','Bard') else cls
def cmp_key(s):return PREFIX+s.cls+'/'+s.book
@cache
def register():
    ss=catalogue()[0];original=list(ss.values());virtual={};mapping={}
    from dpr.resource_matrix.model import spell_data
    for s in original:
        if s.group in ('官方','EGW对照','旧中文档案对照',LABEL) or s.base:continue
        base=base_subject(s.cls)
        for linked in paired_shelves(s):
            suffix=' [关联出版物]' if linked else ''
            if s.book==base.book and s.cls not in CORE:
                mapping[s.key+suffix]=base.key+suffix;continue
            books=tuple(sorted(optional_shelves(s,linked)))
            # Theurgy acquires only its explicitly copied domain permissions.
            # Any printed domain-list spell outside the wizard's original book
            # belongs to the measured subclass delta.
            if s.mapped:
                mapping[s.key+suffix]=regular(s.cls);continue
            owners=('Bard','Cleric','Druid','Wizard') if s.cls=='Bard' else (s.cls,)
            can_add_spell=any(n not in spell_data() or s.cls not in spell_data()[n][1] for b in books for cls in owners for n in book_spells(b,cls))
            can_add_item=bool(items_for(books,s.cls));can_add_feat=bool(feat_for(s,20,linked,True))
            if not (can_add_spell or can_add_item or can_add_feat):
                mapping[s.key+suffix]=regular(s.cls) if s.cls in CORE else base.key;continue
            key=cmp_key(s)
            if key not in virtual:
                virtual[key]=Subject(key,s.cls,base.name,base.source,base.cn,LABEL,base.path,base.obj,[] if s.cls in CORE else base.features,base.limit,book=s.book)
            mapping[s.key+suffix]=key+suffix
    ss.update(virtual)
    return mapping,virtual
def export():
    mapping,virtual=register()
    write('matched-books.csv',['受评身份与真实书架','使用同书目的本职对照','比较性质'],((k,v,'实测同书开卡' if v.startswith(PREFIX) else '同书底盘或已核定的共同卡') for k,v in sorted(mapping.items())))
    print(len(mapping),'career/shelf obligations;',len(virtual),'distinct separate parent profiles')
if __name__=='__main__':export()
