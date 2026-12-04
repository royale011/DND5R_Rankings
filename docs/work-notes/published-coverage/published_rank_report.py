"""Publish readable tables from the measured current-scale scores; preserve inapplicable tiers."""
from collections import defaultdict,Counter
from pathlib import Path
from statistics import mean
from library import catalogue,ROOT,HERE,CORE,read,write
FIELD=HERE.parent/'tier-adventure-days/field-trial'
def table(cols,rows):return ['| '+' | '.join(cols)+' |','|'+'|'.join('---' for c in cols)+'|',*['| '+' | '.join(str(c).replace('|','／') for c in r)+' |' for r in rows]]
def md(n,lines,folder=HERE):
    text='\n'.join(lines)+'\n';dst=folder/n
    if not dst.exists() or dst.read_text('utf8')!=text:dst.write_text(text,'utf8',newline='\n')
def main(prefix,folder=HERE,*,totals_only=False):
    folder=folder.resolve()
    subjects=catalogue()[0];raw=list(read(folder/(prefix+'scores.csv')))
    by={};peers={}
    for r in raw:
        key=r['身份'];t=int(r['Tier'])
        (peers if r['书目条件']=='关联书对照' else by)[key,t]=r
    bset={k for k,t in by if subjects[k].base};subs={k for k,t in by if not subjects[k].base}
    def disp(r):
        return r['综合档']+'（'+format(float(r['综合定档分']),'.3f')+'）' if r else '—'
    def environ(r,which):
        return r[which+'档']+'（'+format(float(r[which+'分']),'.3f')+'）' if r else '—'
    def chosen(r):
        return r['主版本']+(' · '+r['选版敏感性'] if r.get('选版敏感性') else '')
    def name(k):
        s=subjects[k];return s.cn+(f' · {s.name}' if s.cn!=s.name and not s.mapped and not s.branch else '')
    def four(k):
        return [disp(by.get((k,t))) for t in range(1,5)]
    identities=bset|subs
    lead={k:next(by[k,t] for t in range(1,5) if (k,t) in by) for k in identities}
    local=sum(r['主版本']=='设定加权' for r in lead.values())
    sensitive=sum(bool(r.get('选版敏感性')) for r in lead.values())
    shelves=len({k for k,t in peers})
    details=('综合分使用已签出的逐级日常 N 与本人追加 own。两列分别核对原始精度与来源，完整资源条件的六项分档另从相应的伤害发布读取。[四个扩展本职的同条件对照](class-comparisons.md) · [本次输入及结果的签名](personal-score-run.json)'
             if totals_only else '每个子职都可以查六项伤害、十一项受控功能与十七个岗位的读数。[逐项伤害](damage-tiers.csv.gz) · [受控功能与试读档](controlled-tiers.csv.gz) · [分阶段岗位](field-tiers.csv.gz)')
    lines=['# 出版资源、UA 与 TCE 协力者的四阶段综合试评'+('（个人伤害已签）' if totals_only else ''),'',
      '[十三个基础职业](#十三个基础职业) · [扩展本职与协力者](#other-classes) · [T1 子职](#t1-子职) · [T2 子职](#t2-子职) · [T3 子职](#t3-子职) · [T4 子职](#t4-子职)','',
      '括号内是 0–70 的综合定档分。混合队和同阶诗人队各占一半，五种整日占 50%，独立岗位占 22%，受控题占 18%，伤害窗口占 10%。两个环境按实际出版等级比较整个生涯，然后整行选用同一个环境。表中的小数沿用现行量尺，未出版等级用长横线表示。[完整分数和两队净增](scores.csv) · [各模块贡献](components.csv.gz) · [生涯双环境配对](career-environments.csv)','',
      f'中央书架共有 {len(identities)} 个身份，其中 {len(bset)} 个本职、{len(subs)} 个子职或映射分支，共 {len(by)} 个已出版阶段。{local} 个身份以设定加权版为主，{sensitive} 个身份在两次确认或关联书对照中出现选版翻转。另有 {shelves} 条关联书生涯单独记录。'+details,'',
      '## 十三个基础职业','',*table(['本职（英文顺序）','T1','T2','T3','T4'],[[name(k),*four(k)] for k in sorted(bset&set(CORE))]),'',
      '<a id="other-classes"></a>','','## UA、合作出版与协力者本职','',
      'TCE 三个协力者各用合法的 CR 1/2 或更低生物，职业角色和生物模板在同一次日程内固定。魔戒六个本职与十二个子职止于 10 级。实验游侠依据各自的实际出版上限。','',
      *table(['本职','来源','生效版本','T1','T2','T3','T4'],[[name(k),subjects[k].source,next(chosen(by[k,t]) for who,t in by if who==k),*four(k)] for k in sorted(bset-set(CORE),key=lambda x:(subjects[x].cls,x))]),'']
    differing=sorted(k for k in bset if any(float(r['标准分'])!=float(r['设定加权分']) for (who,t),r in by.items() if who==k))
    if differing:
        rows=[[name(k),which,*[environ(by.get((k,t)),which) for t in range(1,5)]] for k in differing for which in ('标准','设定加权')]
        lines+=['## 本职的两种环境','',
                '下列本职至少有一个阶段会随环境改变。两行各自保留完整职业生涯；上表按已出版等级的生涯均分选主版本。','',
                *table(['本职','环境','T1','T2','T3','T4'],rows),'']
    comparison=['# 评分变化与关联书对照','',
      '同书列只给人物本身能取得的规则，另册列仍须支付专长、备法和装备成本。两者的差按同层同职业和相同场景比较。参与本轮联合分布的人物只计一次。','']
    history={(x['身份'],int(x['Tier'])):x for x in read(FIELD/'scores.csv')}
    for t in range(1,5):
        lines+=['## T'+str(t)+' 子职','']
        pool=sorted((r for (k,tt),r in by.items() if tt==t and k in subs and r['范围']!='旧中文档案对照'),
                    key=lambda r:(-float(r['综合定档分']),-float(r['最终扩展净增pp']),r['身份']))
        lines+=table(['子职','本职','来源','样本类别','综合档（分）','主版本','标准档（分）','设定加权档（分）'],
            [(name(r['身份']),CORE.get(r['本职'],r['本职']),r['来源'] if r['范围']!='合作方独立发行／征集选作' else 'Obojima 独立 PDF',r['范围'],disp(r),chosen(r),environ(r,'标准'),environ(r,'设定加权')) for r in pool])+['']
    if totals_only:
        md(prefix+'ranks.md',lines,folder)
        return
    arch=sorted(s.key for s in subjects.values() if s.group=='旧中文档案对照')
    if arch:
        lines+=['## 旧中文档案对照','',
            '下列中文存档保留了规则正文，尚缺可相互印证的发行记录，待确认后再赋分。','',
            *table(['档案','本职','状态'],[(name(k),subjects[k].cls,'发行身份待证') for k in arch]),'']
    eligible=[(k,t,r,history[k,t]) for (k,t),r in by.items() if (k,t) in history and subjects[k].group in ('官方','EGW对照')]
    changes=[row for row in eligible if row[2]['综合档']!=row[3]['综合档']]
    stage_counts=[]
    for t in range(1,5):
        stage=[row for row in eligible if row[1]==t]
        raised=sum(r['综合档']!=h['综合档'] and float(r['综合定档分'])>float(h['综合定档分']) for _,_,r,h in stage)
        lowered=sum(r['综合档']!=h['综合档'] and float(r['综合定档分'])<float(h['综合定档分']) for _,_,r,h in stage)
        stage_counts.append(('T'+str(t),len(stage),raised,lowered,len(stage)-raised-lowered))
    comparison+=['## 可比的官方阶段','',*table(['阶段','同身份可比','升档','降档','同档'],stage_counts),'']
    fresh=sorted({k for k,t in by if subjects[k].group in ('官方','EGW对照') and (k,t) not in history})
    if fresh:comparison+=['## 新取得完整读数的官方身份','',*table(['身份','T1','T2','T3','T4'],[(name(k),*four(k)) for k in fresh]),'']
    comparison+=['## 官方来源复核后的跨档','',f'与上一批均有当前身份和阶段的记录中，共有 {len(changes)} 格改变综合档。混合资源共同变动的格以总差列示。单独关闭神圣新星的配对读数另查专项表。','',
        *table(['身份','Tier','旧档（分）','新档（分）','分差'],[(name(k),'T'+str(t),disp(h),disp(r),f"{float(r['综合定档分'])-float(h['综合定档分']):+.3f}") for k,t,r,h in sorted(changes,key=lambda z:(z[1],-abs(float(z[2]['综合定档分'])-float(z[3]['综合定档分']))))]),'']
    def career_score(v):
        return float(v['生涯标准分'] if v['主版本']=='标准' else v['生涯设定加权分'])
    selective={int(r['Tier']):r for r in read(folder/'valda-selective-scores.csv') if r['配置']=='selective'}
    selective_mean=sum(float(r['综合定档分'])*int(r['本阶出版等级数']) for r in selective.values())/20
    if set(selective)!=set(range(1,5)):raise ValueError('incomplete one-spell book comparison')
    pairs=[];book_choices=[]
    for (k,t),r in peers.items():
        original=k.removesuffix(' [关联出版物]');s=by[original,t]
        use=career_score(r)>career_score(s)+1e-10
        retained=r if use else s
        plan='采用关联书配法' if use else '沿用同书角色卡'
        middle=selective[t] if original=='Gunslinger/Spellslinger/ValdaGunslinger' else None
        if middle and selective_mean>max(career_score(s),career_score(r))+1e-10:
            retained=middle;plan='关联书只换一项'
        pairs.append([name(original),'T'+str(t),disp(s),disp(r),f"{float(r['综合定档分'])-float(s['综合定档分']):+.3f}",disp(middle),plan,disp(retained)])
        book_choices.append((original,t,career_score(s),career_score(r),plan,s['综合档'],s['综合定档分'],r['综合档'],r['综合定档分'],retained['综合档'],retained['综合定档分'],middle['综合档'] if middle else '',middle['综合定档分'] if middle else '',selective_mean if middle else ''))
    comparison+=['## 同一角色开关联出版物的差额','',
        '下表包含秘密尖塔的数字套装及合格作者印本、胧忆岛单售 PDF 的地区书组合，以及军阀采用整本作者资料的对照。两套书架各自按整个生涯选择环境。「采用关联书配法」实测真的换了哪些准备、专长或装备。只开放书目时，原人物也可以照旧使用。秘法枪手另测了只用一环治疗替换《燃烧之手》的成长卡。最后两列按各套已测人物的生涯均分选一次，同分沿用原卡。[秘法枪手逐级法术与实测](valda-selective.md)','',
        *table(['人物','Tier','同书（分）','采用关联书配法（分）','全面换卡差值','只换一项（分）','开书后整段生涯的选择','可保留的实测档（分）'],pairs),'']
    write(folder/(prefix+'related-book-careers.csv'),'身份 Tier 同书生涯分 关联配法生涯分 开放后择优生涯 同书档 同书分 关联配法档 关联配法分 开放后择优档 开放后择优分 温和配法档 温和配法分 温和配法生涯分'.split(),book_choices)
    if (folder/'parity-character-inputs.csv').is_file():
        lines[2:2]=['本表采用扩展本职按同条件复测后的数值。原发布至本版的逐格分差、九个无子职参照的分项贡献及银光锐语的取得条件可回查。[本次分差](parity-impact.md) · [复测依据](extension-audit.md) · [银光锐语](barbs-rules.md)','']
        comparison[2:2]=['本页保留较早官方实地试评和关联书的对照。12 月 1 日到本版的综合分数变化另见[统一复测差分](parity-impact.md)。','']
    md(prefix+'ranks.md',lines,folder);md(prefix+'changes.md',comparison,folder)
