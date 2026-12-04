"""Choose a brief, evidence-backed interpretation of a tier's five daily seat margins."""
from math import isfinite


# Short descriptions of the standard cards' scored objectives. A setting career
# compares a *mixture* at that index, not necessarily that printed adventure.
_GOALS = {
    '官道伏击与洞中人质': '护送车队、救回向导',
    '菌洞里的出气口': '疏通菌洞、取回补给',
    '博物馆闭馆之夜': '把博物馆里的卵交给接应者并脱身',
    '夜袭中的村民': '限时掩护村民撤离',
    '打开山堡的退路': '夺下入口并守住全队退路',
    '巨人来取城下的遗物': '守住遗物、掩护居民撤离',
    '让失控城镇停机': '为居民开路、让城镇恢复控制',
    '被全城遗忘的功绩': '查证旧事、促成公开纠正',
    '火场之后还有风暴': '火场救人后赶在风暴前修好风向标',
    '多区地城的警报': '在警戒逐步升级的地城解除守备',
    '巨人前哨与袭击命令': '截停出征队伍、追回军令或向导',
    '阻断地区蔓延的灾厄': '护送调查队并切断灾源',
    '两支盟军和一份作战计划': '说动两支盟军，让通行与截运承诺兑现',
    '穿过位面裂口把队伍带回来': '接回裂口另一侧的队员并封住入口',
    '截断十轮召唤': '救出囚犯、抢在时限前终止召唤',
    '冰冠的救援与攻坚': '救出巨龙并清除现场威胁',
    '让两股超凡势力同时履约': '让交战双方履约并维持停战',
    '让一支军团穿过位面出口': '掩护先遣与殿后、送军团通过位面出口',
    '破除钢铁法师的魔像工坊': '破坏施法魔像并阻止法师脱身',
    '阻止维克那重写多元宇宙': '从追索碎片到阻止维克那重塑现实',
}
_DAYS = range(5)
_TEAMS = ('混合队', '固定诗人队')
# Editorial cutoffs in raw percentage points. They choose what is worth a
# sentence; they are not rank bands, confidence intervals, or scoring inputs.
_SMALL = 2.0
_SWING = 5.0
_TIED = 1e-9


def _matrix(rows):
    out = tuple(tuple(pair) for pair in rows)
    if len(out) != 5 or any(len(pair) != 2 or not all(isfinite(v) for v in pair) for pair in out):
        raise ValueError('A choice note needs five signed day margins for each of two parties')
    return out


def _means(rows):
    return [(a + b) / 2 for a, b in rows]


def _environment_choice(words, rows, alternate, setting):
    main, other = _means(rows), _means(alternate)
    # Signed margins on the same index, changing only the measured environment.
    paired = list(zip(main, other, strict=True)) if setting else list(zip(other, main, strict=True))
    i = max(_DAYS, key=lambda j: abs(paired[j][0] - paired[j][1]))
    local, standard = paired[i]
    if abs(local - standard) < _SWING:
        return None
    label = words[i]
    if local >= _SWING and standard <= -_SWING:
        return f'{label}在标准环境里换人会少得目标分，计入设定任务后才超过普通替补。'
    if standard >= _SWING and local <= -_SWING:
        return f'{label}在标准题能比替补多拿成果，计入设定任务后，换人的收益转为负值。'
    if local >= _SWING and abs(standard) <= _SMALL:
        return f'{label}在标准题上与替补相近，加入对应的设定任务后才显出换人的价值。'
    if standard >= _SWING and abs(local) <= _SMALL:
        return f'{label}在标准题上值得换入这名角色，加入对应的设定任务后，与替补的差距很小。'
    if local > standard:
        return f'对照两种环境，{label}受设定任务的影响最大。按该设定选角时，这个席位相对普通替补更有利。'
    return f'{label}在标准环境里的换人收益更高。按设定加权后，这道题对选用本路线的支持减弱。'


def _peer_choice(words, rows, peer, name):
    gaps = [(left[0]-right[0], left[1]-right[1]) for left, right in zip(rows, peer, strict=True)]
    means = _means(gaps)
    hi = max(_DAYS, key=means.__getitem__)
    lo = min(_DAYS, key=means.__getitem__)
    if means[hi] >= _SWING and means[lo] <= -_SWING:
        return f'两队平均看，{words[hi]}更适合本路线，{words[lo]}则由{name}上场能多拿一些成果。'
    # A party-dependent preference against the *same* other character is
    # stronger evidence about the choice than the raw difference between parties.
    flip = [i for i, (a, b) in enumerate(gaps) if min(a, b) <= -_SWING and max(a, b) >= _SWING]
    if flip:
        i = max(flip, key=lambda j: min(abs(v) for v in gaps[j]))
        j = int(gaps[i][1] > gaps[i][0])
        return f'做{words[i]}要看队伍。{_TEAMS[j]}换入本路线比换入{name}多拿成果，{_TEAMS[1-j]}的选择恰好相反。'
    strongest = hi if means[hi] >= -means[lo] else lo
    if abs(means[strongest]) < _SWING:
        return None
    weakest = min(_DAYS, key=lambda i: abs(means[i]))
    preferred = '本路线' if means[strongest] > 0 else name
    if weakest != strongest and abs(means[weakest]) <= _SMALL:
        return f'在本路线和{name}之间选人，{words[strongest]}时{preferred}的两队平均收益较高。到了{words[weakest]}，两者表现接近。'
    if min(means) >= _SWING or max(means) <= -_SWING:
        return f'这五种任务的两队平均都偏向{preferred}，其中{words[strongest]}最容易看出本路线与{name}的差别。'
    return f'在本路线和{name}之间取舍，最值得看{words[strongest]}。这道题上，{preferred}带给两支队伍的平均收益更高。'


def _party_choice(words, rows):
    avg = _means(rows)
    hi, lo = max(_DAYS, key=avg.__getitem__), min(_DAYS, key=avg.__getitem__)
    if max(abs(v) for row in rows for v in row) <= _SMALL:
        return '五种任务里，两个阵容换人带来的变化都很小。单凭这组冒险日，很难决定该把席位留给谁。'

    # Distinguish a genuine sign reversal from a team with little room for a
    # further marginal gain. A small gain does not tell us absolute completion.
    flips = [i for i, row in enumerate(rows) if min(row) <= -_SWING and max(row) >= _SWING]
    if flips:
        i = max(flips, key=lambda j: min(abs(v) for v in rows[j]))
        j = int(rows[i][1] > rows[i][0])
        return f'{words[i]}最需要先看队形。{_TEAMS[j]}换入这名角色能多完成目标，{_TEAMS[1-j]}却以普通替补的成绩更好。'

    a, b = (max(_DAYS, key=lambda i: rows[i][j]) for j in (0, 1))
    if a != b and min(rows[a][0]-rows[b][0], rows[b][1]-rows[a][1], rows[a][0], rows[b][1]) >= _SWING:
        return f'混合队换入这个席位，最值得的是{words[a]}。已有固定诗人时，同一角色最能帮上忙的是{words[b]}。'

    empty = [i for i, row in enumerate(rows) if abs(min(row)) <= _SMALL and max(row) >= 2*_SWING]
    if empty:
        i = max(empty, key=lambda j: abs(rows[j][0]-rows[j][1]))
        j = int(rows[i][1] > rows[i][0])
        return f'做{words[i]}时，{_TEAMS[j]}换入这名角色能多拿成果，{_TEAMS[1-j]}的成绩却和普通替补接近。'
    if min(rows[hi]) >= _SWING and max(abs(v) for v in rows[lo]) <= _SMALL:
        return f'{words[hi]}时两个阵容都受益。遇到{words[lo]}，换不换这个席位的差别很小。'
    if avg[hi] >= _SWING and avg[lo] <= -_SWING:
        return f'按两队平均，{words[hi]}值得换入这名角色，{words[lo]}则以普通替补的目标成绩更好。'
    if avg[hi]-avg[lo] >= 2*_SWING and avg[hi] >= _SWING:
        return f'同样换入这名角色，队伍在{words[hi]}时能比替补多争取成果，到了{words[lo]}收益就小得多。'
    i = max(_DAYS, key=lambda j: abs(rows[j][0]-rows[j][1]))
    j = int(rows[i][1] > rows[i][0])
    if abs(rows[i][0]-rows[i][1]) >= _SWING:
        return f'{words[i]}受队形影响。比较各自的普通替补，{_TEAMS[j]}换入这个席位比{_TEAMS[1-j]}更有利。'
    if max(avg) <= -_SMALL:
        return f'按两队平均，普通替补在五题都拿到更多成果，尤以{words[lo]}差别最大。'
    if min(avg) >= _SMALL:
        return '按两队平均，这五个任务换人都能多拿成果，没有出现换一种题就应改选普通替补的情况。'
    return '换题后仍没有出现足以据此改选席位的明显分差，选角还要结合其余分项。'


def choice_note(cards, rows, *, setting=False, alternative=None, peer=None, peer_name=None, peer_is_base=False):
    """Explain a meaningful contrast without treating an observed margin as feature attribution.

    Inputs are in A--E order and use unweighted seat percentage points. The
    caller supplies same-condition peer rows, and for an alternate environment
    the same exact character and shelf. Output is plain text for an HTML summary.
    """
    if len(cards) != 5 or len({(c['tier'],c['id']) for c in cards}) != 5:
        raise ValueError('A tier must identify its five distinct adventure cards')
    rows = _matrix(rows)
    other = None if alternative is None else _matrix(alternative)
    peer = None if peer is None else _matrix(peer)
    if peer is not None and not peer_name:
        raise ValueError('A peer comparison must identify its actual reference')
    names = [f'「{_GOALS.get(card["name"], card["name"])}」' for card in cards]
    # In the mixed setting policy, standard titles identify the row but cannot
    # support a claim about only the printed encounter.
    words = [f'{name}对应的任务组' for name in names] if setting else names
    if other is not None:
        reason = _environment_choice(names, rows, other, setting)
        if reason:
            return reason
    if peer is not None:
        same = all(abs(a-b) < _TIED for row, prior in zip(rows, peer, strict=True)
                   for a, b in zip(row, prior, strict=True))
        if same:
            if peer_is_base:
                mean = _means(rows)
                hi, lo = max(_DAYS, key=mean.__getitem__), min(_DAYS, key=mean.__getitem__)
                if mean[hi] >= _SWING and mean[hi]-mean[lo] >= _SWING:
                    return (f'两种队形的五日净增都与{peer_name}持平。即使是最值得换人的'
                            f'{words[hi]}，本职也能取得相同的平均收益。')
                return f'本阶五个任务，两种队形的换人成绩均与{peer_name}持平。为了这些目标选子职，没有额外的席位收益。'
            return f'本阶五个任务，两种队形的换人成绩均与{peer_name}持平。两条路线的取舍要回到其他分项。'
        reason = _peer_choice(words, rows, peer, peer_name)
        if reason:
            return reason
    return _party_choice(words, rows)
