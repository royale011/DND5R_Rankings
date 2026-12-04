"""Only rebuild character sheets whose finite acquisitions gained a new printed option."""
from functools import cache
from library import HERE,write,catalogue
from casting_book import grant_rows,base_subject
from books import book_spells,optional_shelves,paired_shelves
from book_parents import register,PREFIX
@cache
def selected():
    mapping,virtual=register();ss=catalogue()[0];out={}
    for k,s in ss.items():
        if s.group in ('官方','EGW对照','旧中文档案对照') or s.base and s.group!='同书本职配对对照':continue
        allbooks=set().union(*(optional_shelves(s,x) for x in paired_shelves(s)))
        if 'CrookedMoon24' in allbooks and s.cls in ('Cleric','Druid','Ranger','Paladin','Bard') or s.mapped and any(n=='Summer Winds' for _,_,n in grant_rows(k)):
            out[k]='同书夏风的实际准备与治疗岗位'
        elif s.cls=='Bard' and any(set().union(*(book_spells(b,cls) for cls in ('Cleric','Druid','Wizard')))-set(book_spells(b,'Bard')) for b in allbooks):
            out[k]='10级起魔法奥秘从同书牧师、德鲁伊、法师法表支付新选择'
    return out
if __name__=='__main__':
    s=selected();write('book-sheet-revisions.csv',['人物或同书本职','修订'],sorted(s.items()));print(len(s),'source-qualified character sheets')
