"""Reproducible conditional comparisons, not native runs or probability estimates."""
import json
from pathlib import Path
from .validate import Rules, Invalid
from .examples import build_prefix, PROFILES, u

def compare(root):
    rules=Rules(root)
    candidates=[u(x) for x in ['Alarm','Identify','Fly','Hypnotic Pattern']]
    preference={'reliable-low-level-text':[u('Fly'),u('Hypnotic Pattern')]}
    a=build_prefix(rules,'control_for_martials',4)
    b=build_prefix(rules,'control_for_martials',4)
    b.observe({'id':'library-terms','at':b.state['now']+1,'kind':'observed','recipient':'wizard',
               'source_ref':'explicit-condition:visible-library-catalog-and-agreed-access',
               'tags':['reliable-low-level-text']})
    supply={'scope':'Author-chosen sensitivity response to reliable known access; no shop/supply probability.',
            'candidates':candidates,'without_supply_evidence':a.recommend(5,candidates,information_preferences=preference),
            'with_received_source_condition':b.recommend(5,candidates,information_preferences=preference),
            'text_already_added_to_book':u('Alarm') in b.state['book'],
            'explanation':'The source condition can change priority, but has not itself supplied or copied either low-level spell.',
            'probability':None}
    c=build_prefix(rules,'control_for_martials',4,money_gp=300)
    c.acquire_text({'id':'take-alarm','at':c.state['now'],'kind':'scroll','text_id':'alarm-scroll',
                    'source_ref':'declared:actually-acquired-scroll','accessible_ref':'declared:held-readable-scroll',
                    'available_at':c.state['now'],'spells':[u('Alarm')]})
    start=c.state['now'];c.copy({'id':'copy-alarm','start':start,'at':start+7200,'text_id':'alarm-scroll',
                               'spell':u('Alarm'),'gp':50,'arcana_total':11,'completion_ref':'asserted-completed-copy'})
    supply['after_asserted_successful_copy']={'next_free_choices':c.recommend(5,candidates),
        'ordinary_history_positions_still_paid':len(c.state['ordinary_paid']),'remaining_declared_gp':c.state['money_gp'],
        'copy_seconds':7200,'execution_bound':False}
    d=build_prefix(rules,'control_for_martials',5,money_gp=300)
    prepared=[u(x) for x in ['Shield','Mage Armor','Sleep','Feather Fall','Web','Misty Step','Invisibility','Hypnotic Pattern','See Invisibility']]
    d.prepare_initial({'id':'initial','at':d.state['now'],'ordinary':prepared})
    d.observe({'id':'water-claim','at':d.state['now'],'kind':'reported-claim','recipient':'wizard',
               'source_ref':'asserted:received-scout-report','tags':['underwater-route']})
    desired=[u('Water Breathing') if x==u('Sleep') else x for x in prepared]
    before=d.snapshot()
    try:
        d.rest({'id':'cannot-learn-by-rest','kind':'long-rest','start':d.state['now'],'at':d.state['now']+28800,
                'rest_method':'ordinary-physical','qualified_rest_ref':'asserted:qualified-LR',
                'book_access_ref':'asserted:own-readable-book','ordinary':desired})
        raise AssertionError('unowned preparation unexpectedly accepted')
    except Invalid as error:
        rejected=str(error)
    window={'information_kind':'reported-claim, not certified world truth','unowned_after_info_rejection':rejected,
            'rejected_record_atomic':d.snapshot()==before,'book_unchanged':d.state['book']==before['book']}
    start=d.state['now']
    d.acquire_text({'id':'take-water','at':start,'kind':'scroll','text_id':'water-scroll',
                    'source_ref':'explicit-added-condition:actual-scroll-acquisition','accessible_ref':'asserted:current-access',
                    'available_at':start,'spells':[u('Water Breathing')]})
    d.copy({'id':'copy-water','start':start,'at':start+21600,'text_id':'water-scroll','spell':u('Water Breathing'),
            'gp':150,'arcana_total':13,'completion_ref':'asserted-completed-copy'})
    window['prepared_immediately_after_copy']=u('Water Breathing') in d.state['prepared']
    d.rest({'id':'memorize-water','kind':'short-rest','start':d.state['now'],'at':d.state['now']+3600,
            'rest_method':'ordinary-physical','qualified_rest_ref':'asserted:qualified-SR',
            'book_access_ref':'asserted:own-readable-book','changes':[{'old':u('Sleep'),'new':u('Water Breathing')}]})
    window.update(prepared_after_declared_window=u('Water Breathing') in d.state['prepared'],
                  elapsed_copy_plus_rest_seconds=d.state['now']-start,declared_gp_spent=150,
                  execution_bound=False,native_receipt=None,
                  route_demonstrated='ordinary preparation via Memorize Spell, not the only or fastest countermeasure route',
                  ritual_alternative={'ritual_tag':rules.spell(u('Water Breathing'),d.policy).get('meta',{}).get('ritual',False),
                    'base_time':rules.spell(u('Water Breathing'),d.policy)['time'],'additional_ritual_seconds':600,
                    'conditions':'after actual book acquisition: readable book, components and sufficient time; Ritual Adept may avoid ordinary preparation',
                    'execution_bound':False,'effect_executed':False})
    separate=dict(PROFILES['defence_and_utility']['savant']);separate[5]=['Magic Circle']
    e=build_prefix(rules,'defence_and_utility',10,savant_overrides=separate)
    options=[u('Counterspell'),u('Globe of Invulnerability'),u('Mass Suggestion')]
    overlap={'actual_grant':'Abjurer10 Spell Breaker',
             'already_prepared_independently':list(e.state['always']),
             'not_yet_in_book':u('Counterspell') not in e.state['book'],
             'neutral_priority':e.recommend(11,options),
             'explicitly_defer_redundant_source':e.recommend(11,options,defer_always_prepared=True),
             'previously_paid_Dispel_Magic_still_in_history':u('Dispel Magic') in e.state['ordinary_paid'],
             'ordinary_positions_still_paid':len(e.state['ordinary_paid']),
             'not_a_new_free_origin_or_feat':True,'weight':None}
    return {'schema':'wizard-selection-conditional-comparisons-v1','intended_use':'candidate development and sensitivity analysis',
            'confirmation_environments':'not evaluated; require separate environments not used in development',
            'weights':None,'formal_score':None,'supply':supply,'information_book_and_window':window,
            'independent_grant_overlap':overlap}

if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser();p.add_argument('--root',required=True);p.add_argument('--out',required=True);a=p.parse_args()
    Path(a.out).write_text(json.dumps(compare(a.root),ensure_ascii=False,indent=2)+'\n')
