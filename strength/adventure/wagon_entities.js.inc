  const plan=deal.freight, freight=weigh(plan.cargo);
  need(['deliver','pursue'].includes(plan.order)&&freight.legal&&['report','overdue','post','alarm'].includes(plan.watch),'invalid freight plan');
  const trip={legs:[],receipts:[],rests:[],watch:[],hours:[],cargo:freight,setup:plan,received:null};
  const wagonCrew=['supply-wagon','ox-a','ox-b'];
  const carts=[];
  const entities=[...wagonCrew.map(id=>({id,kind:'passenger',zone:'approach'})),
    {id:'provisions',kind:'item',holder:'supply-wagon'},
    {id:'barthen',kind:'passenger',zone:'village'}];
  let tethered=false,metShop=false,lastDawn=-4*H,marchTime=4*H;
