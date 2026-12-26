// One bounded policy: chooses only among the acting seat's current observations.
// No seed, authority object, objective value, pending rolls, or report is an input.
import {pathToFileURL} from 'node:url';

export function chooseAvernus({observation:o,attempts}, {pitMaster='Kaylan',rescue=true,trade=true}={}) {
  const v=o.visible;
  const get = (id,match=()=>true) => attempts.find(a => a.adapterId===id && match(a));
  if (v.here==='palanquin-site') {
    if (v.escort) return get('escort-to-cliff');
    if (rescue) {
      const ring = trade ? get('persuade-erinyes',a=>a.offer==='trade-ring') : undefined;
      const petition = get('ask-about-sterling') ?? ring ?? get('persuade-erinyes',a=>a.offer==='none');
      if (petition) return petition;
    }
    return get('ride-Venatrix');
  }
  if (v.here==='Red Belvedere') {
    if (v.carriedItems.includes('fragment7')) return get('walk-back-to-cliff');
    return get('take-marked-lift') ?? get('ask-pit-masters') ??
      (pitMaster==='Rezran' ? get('exchange-four-coins') ?? (v.talons>=1000 ? get('visit-Rezran') : undefined) : undefined) ??
      (v.carriedItems.filter(id=>id.startsWith('soul-coin:')).length>=3 ? get('visit-Kaylan') : undefined);
  }
  if (v.here==='Stygian Maze foyer') return get('trade-with-Kaylan') ?? get('leave-maze-foyer');
  if (v.here==='Viridian Den') return get('show-Rezran-talons') ?? get('leave-den');
  if (v.here==="Dragon's Pride" && v.carriedItems.includes('fragment7')) return get('up-lift');
  if (v.here==='N4' && v.carriedItems.includes('fragment7')) return get('leave-office');
  if (v.here==='Avernus') return get('petition-Tiamat',a=>a.appeal==='explain-Vecna') ?? get('take-fragment') ??
    (v.carriedItems.includes('fragment7') ? get('leave-ruby-sanctum') : undefined);
  for (const id of ['escort-through-portal','return-through-portal','back-through-portal','return-to-raid','descend',
    'bypass-crew','navigate-hour','use-guard-key','request-audience','enter-ruby-sanctum','search-office']) {
    const action=get(id);
    if (action) return action;
  }
  return undefined;
}

// The host advances time; chooseAvernus never receives the host. This is an
// executable reference policy, not a search over completed runs or random seeds.
export function driveAvernus(seat, advance, preferences, budget=36) {
  for(let i=0;i<budget;i++) {
    const action=chooseAvernus(seat.view(),preferences);
    if(!action) return i;
    const {endsAt}=seat.start(seat.quote(action));
    advance(endsAt);
  }
  return budget;
}

if (process.argv[1] && pathToFileURL(process.argv[1]).href===import.meta.url) {
  const {openAvernus}=await import('./avernus.mjs');
  const scene=openAvernus({seed:Number(process.argv[2]??1)});
  driveAvernus(scene.seat('Bard'),scene.advance,{pitMaster:process.argv[3]??'Kaylan'});
  const elapsed=scene.now();
  scene.close();
  const {objectives,positions,uncovered}=scene.report();
  console.log(JSON.stringify({elapsed,objectives,fragment:positions.find(p=>p.id==='fragment7'),
    unicorn:positions.find(p=>p.id==='unicorn'),uncovered},null,2));
}
