        if(!identification && here.body!=='destroyed')spend(find('life-dodge'));
        if(useLink && t.round<2){
          const now=h.player.view(id).observation.visible;
          const link=h.contact().find(e=>e.route==='wish');
          assert.ok(link&&link.until>t.at&&link.at<=t.at);
          const answer=report(!!identification||sightings.some(s=>s[4]),now.body,struck);
          reports.push({round:t.round,from:id,via:'bond',answer,post:now.body,recipients:peers()});
        }
