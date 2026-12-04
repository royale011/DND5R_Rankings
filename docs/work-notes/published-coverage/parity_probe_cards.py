"""Use the paid SCC character in the Python task deck, including its permanent spellbook."""
from functools import cache


def install(mode="on"):
    from actor import Subject
    from cards import Card
    from characters import PublishedCard
    from barbs_profiles import prepared_choices, normalize_sheet_data, choice_receipt, SPELL
    from barbs_control import withstand as defend
    from mechanics import R
    import task_permissions as permissions
    if getattr(permissions, "probe_mode", None)==mode:
        return
    if hasattr(permissions,"probe_mode"):
        raise ValueError("Use an independent scoring process for a second SCC regime")
    permissions.probe_mode=mode

    raw_card=Card.known.fget
    raw_subject=Subject.known.fget
    raw_sheet=PublishedCard.sheet_data.fget
    @cache
    def normalized_sheet(card):
        return normalize_sheet_data(card,raw_sheet(card),mode)
    @cache
    def normal(card):
        original=raw_card(card)
        if isinstance(card,Subject):return original
        return prepared_choices(card.cls,card.lv,card.sheet,original,mode=mode)
    @cache
    def subclass(card):
        always,free,*_=card.extra
        return prepared_choices(card.cls,card.lv,card.sheet,raw_subject(card),always|free,mode=mode)
    PublishedCard.sheet_data=property(normalized_sheet)
    Card.known=property(normal)
    Subject.known=property(subclass)

    # Only the controlled, in-process card is adapted. Day/field inputs retain
    # the distinct, already signed event handler.
    original_save=PublishedCard.save_mod
    @cache
    def controlled_save(card,attribute):
        from parity_joint_skills import passive_save_bonus
        return original_save(card,attribute)+passive_save_bonus(card,attribute)
    PublishedCard.save_mod=controlled_save

    # Otherwise a discharged Wizard preparation could leak back from the
    # common wizard_book() list in a later short/long-rest or ritual branch.
    def guard(original):
        @cache
        def access(card,name,ritual=False):
            value=original(card,name,ritual)
            if not value or card.cls!="Wizard" or card.sheet!="侦察卡" or card.lv<2:
                return value
            if isinstance(card,PublishedCard):
                ordinary,always,free,_,_,_,once=raw_sheet(card)
                granted=always|free|once
                inherited=card.core
            elif isinstance(card,Subject):
                ordinary=raw_subject(card);granted=card.extra[0]|card.extra[1]
                inherited=False
            else:
                ordinary=raw_card(card);granted=();inherited=False
            cost=choice_receipt(card.cls,card.lv,card.sheet,ordinary,granted,inherited=inherited)
            if mode=="on" and name==cost["payer"] and name not in card.known and name not in granted:
                return ""
            if mode=="off" and name==SPELL:return ""
            return value
        return access
    for owner in (Card,Subject,PublishedCard):
        owner.base_access=guard(owner.base_access)

    def reaction(card,prepared,original):
        if mode!="on":return original
        close=defend(card,prepared,original,distance=30,visible=True)
        if close.p<=original.p:return original
        # The published single incoming attack did not specify range. Give the
        # inside and outside 60-foot geometries the same opportunity for everyone.
        return R((close.p+original.p)/2,"30／90尺可见攻击，争用同一反应："+close.why)
    permissions.reaction_defense=reaction
