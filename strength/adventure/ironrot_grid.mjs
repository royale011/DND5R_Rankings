// Position controls in feet, not a tracing of either illustration.
// Facing east, an intervening Guard stands at (0,0). The three soldiers
// stand farther along the path. The two Large glabrezus have 2x2 footprints.
import {grid,line,modes,occupied} from './grid_geometry.mjs';
const point=(x,y=0,z=0)=>[x,y,z];
const guard=point(0);
const trail={
  packed: [point(-5),guard,point(-5,5),point(0,5)],
  flank: [point(-10,15),guard,point(-15,-10),point(-15,15)],
  back: [point(-20),guard,point(-25,-5),point(-20,10)]
};
const fiends=[occupied(point(45,-15),2),occupied(point(45,10),2)];
const militia=[occupied(point(50)),occupied(point(55)),occupied(point(60,5),2)];
const batches={};
for(const mode of modes){
  const g=grid(mode);
  const slots={};
  for(const [name,team] of Object.entries(trail)){
    for(const end of [5,10]){
      const dancer=point(end);
      const cells=line(point(45),dancer);
      const blocks=[...team,...fiends.flat(),...militia.flat()];
      const feet=g.walk(cells,{blocked:t=>blocks.some(p=>g.distance(p,t)===0)}).feet;
      const row={
        team,fiends,militia,dancer,cells,feet,
        reach:g.distance(dancer,guard),
        distances:team.map(t=>g.distance(dancer,t)),
        other:[...fiends,...militia].map(t=>g.between([dancer],t)),
        links:team.map(p=>team.map(q=>g.distance(p,q)))
      };
      slots[name+'-'+end]=row;
    }
  }
  batches[mode]=slots;
}
process.stdout.write(JSON.stringify(batches));
