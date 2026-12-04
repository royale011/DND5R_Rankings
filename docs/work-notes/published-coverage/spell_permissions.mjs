/* Every special-casting route queries the actual table, including Wish and Divine Intervention. */
const core=new Set(['Artificer','Barbarian','Bard','Cleric','Druid','Fighter','Monk','Paladin','Ranger','Rogue','Sorcerer','Warlock','Wizard']);
export function permittedSpell(a,n){
  const def=a.w.spells[n];if(!def?.permissionBooks)return def;
  const p=a.p;
  for(const src of p.publication?.books||[]){if(def.permissionBooks[src])return def.permissionBooks[src];}
  if(def.officialBase)return def;
  // A named printed grant may reference an outside spell without opening that book.
  return a.prepared?.has(n)||p.free.has(n)||p.mastery.has(n)||p.arcanum.has(n)||p.ritual.has(n)?def:null;
}

export function bindShelves(data,world){
  if(!world.publishedTables)return;
  const originals=data.profiles.slice(),byPermission=new Map(),used=new Set();
  for(const [key,windows] of Object.entries(data.families)){
    const table=world.publishedTables[key];if(!table)continue;
    for(const stock of windows)for(const draws of stock)for(const row of draws){
      row[0]=row[0].map(id=>{
        const original=originals[id];if(!original.publication)return id;
        const grants=table.clericDomain.filter(([gate])=>gate<=data.lv).map(a=>a[1]);
        const named=(table.named||[]).filter(n=>original.known.includes(n)||original.flex.includes(n)||original.ritual.includes(n));
        const token=id+'/'+JSON.stringify([table.books,grants,named]);
        if(byPermission.has(token))return byPermission.get(token);
        const out=used.has(id)?data.profiles.length:id;used.add(id);
        const rays=new Map(original.publication.rays.map(r=>[r.name,world.printedRays?.[r.source+'/'+r.name]??r]));
        for(const n of new Set([...original.known,...original.flex,...original.longBook,...original.shortBook])){
          if(rays.has(n))continue;
          const allowed=table.books.map(b=>world.printedRays?.[b+'/'+n]).find(Boolean);
          const rule=allowed||(!core.has(original.cls)&&world.defaultRays?.[n]);
          if(rule)rays.set(n,rule);
        }
        data.profiles[out]={...original,publication:{...original.publication,rays:[...rays.values()],books:table.books,clericDomain:grants,namedGrants:named}};
        byPermission.set(token,out);return out;
      });
    }
  }
}
