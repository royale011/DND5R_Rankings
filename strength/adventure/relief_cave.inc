    let intent=intention(v,{mode:response,tow:[...assignment],blocked});
    if (frame.relief && v.main && !assignment.has(id)) {
      const wanted=v.allies.find(q=>q.id===frame.relief);
      need(wanted.down&&!wanted.dead&&v.main&&!Array.from(assignment.values()).includes(wanted.id),'recheck rescue');
      intent={kind:'reach',target:wanted.id};
    } else if (!frame.relief) {
      const proposal=offer(v,intent,[...assignment],{legs:frame.legs,detached:!!frame.detached},j=>burden(i,j));
      if(proposal) {
        const accept=take(proposal,assignmentPolicy);
        note({action:'relief-option',actorId:id,previous:intent.kind,at:frame.now,...proposal,accept});
        if(accept){
          frame.relief=proposal.patient;
          intent={kind:'reach',target:frame.relief};
        }
      }
    }
