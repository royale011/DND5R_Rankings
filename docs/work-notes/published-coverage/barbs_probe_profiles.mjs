import fs from 'node:fs';
import {barbsProfile} from '../tier-adventure-days/trial/barbs-profiles.mjs';
const cards=JSON.parse(fs.readFileSync(0,'utf8'));
process.stdout.write(JSON.stringify(cards.map(c=>['legacy','on','off'].map(m=>barbsProfile(c,m)))));
