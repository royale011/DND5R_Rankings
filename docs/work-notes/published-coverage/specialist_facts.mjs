import fs from 'node:fs';
const facts=JSON.parse(fs.readFileSync(new URL('./specialist-target-facts.json',import.meta.url),'utf8'));
export function printed(e){
  const m=e.m,name=m.printed||m.name?.split('/').at(-1);
  return facts[m.source+'/'+name]??{};
}
