const $ = id => document.getElementById(id);
const pct = n => (n*100).toFixed(2)+'%';
const description = {
  raw:'全池统一排名，等权买入前 20%。两种方法可以自由选择不同市值的股票。',
  within:'按市值分五组，每组各选前 20%。控制各组持仓比例后，LightGBM 略低于单 EP。',
  exclude_small:'剔除市值最小的 20% 后再排名。两种方法的年化收益差缩至约 0.23 个百分点。',
  neutral:'先剔除行业与市值对得分的线性影响，再选股。持仓的市值分布仍可能不同。'
};
let mode='raw', cursor=null, point;
function draw(){
  const [a,b]=study.paths[mode];
  $('gb').textContent=pct(a.net);
  $('ep').textContent=pct(b.net);
  const d=(a.net-b.net)*100;
  $('delta').textContent=(d>=0?'+':'−')+Math.abs(d).toFixed(2)+' 个百分点';
  $('explain').textContent=description[mode];
  const w=$('graph').clientWidth, h=$('graph').clientHeight;
  const lines=[a.nav,b.nav],colors=['#007660','#d95126'];
  const x=i=>40+(w-60)*i/36;
  const min=Math.floor(Math.min(...lines.flat())*5), max=Math.ceil(Math.max(...lines.flat())*5);
  const y=n=>14+(h-48)*(max-n*5)/(max-min);
  const path=arr=>arr.map((n,i)=>(i?'L':'M')+x(i)+' '+y(n)).join(' ');
  let svg='<defs><linearGradient id="wash" x2="0" y2="1"><stop stop-color="#007660" stop-opacity=".14"/><stop offset="1" stop-color="#007660" stop-opacity=".01"/></linearGradient></defs>';
  const label=(u,v,t,anchor='end')=>'<text x="'+u+'" y="'+v+'" fill="#5f6f69" font-size="12" text-anchor="'+anchor+'">'+t+'</text>';
  for(let tick=min;tick<=max;tick++){
    const v=y(tick/5);
    svg+='<path d="M40 '+v+' H'+x(36)+'" stroke="'+(tick===5?'#9fafa7':'#d9dfd7')+'" stroke-dasharray="'+(tick===5?'4 3':'0')+'"/>'+label(31,v+4,(tick/5).toFixed(1));
  }
  for(let i=0;i<=36;i+=w<540?12:6){
    svg+=label(x(i),h-7,i===0?'起点':(2022+Math.ceil(i/12))+ (w<540?'':i%12?'.06':'.12'),'middle');
  }
  svg+='<path fill="url(#wash)" d="'+path(a.nav)+' V'+y(min/5)+' H40 Z"/>';
  lines.forEach((arr,i)=>{
    svg+='<path d="'+path(arr)+'" fill="none" stroke="'+colors[i]+'" stroke-linejoin="round" stroke-width="2.6"/><circle cx="'+x(36)+'" cy="'+y(arr[36])+'" r="4.2" fill="'+colors[i]+'"/>';
  });
  $('svg').innerHTML=svg+'<g id="marker"></g>';
  point=i=>{
    cursor=i;
    $('tip').hidden=i===null;
    if(i===null){$('marker').innerHTML='';return}
    $('marker').innerHTML='<path stroke="#82978e" stroke-dasharray="4 3" d="M'+x(i)+' 9V'+(h-30)+'"/>'+lines.map((arr,j)=>'<circle cx="'+x(i)+'" cy="'+y(arr[i])+'" r="5" fill="'+colors[j]+'" stroke="white" stroke-width="2"/>').join('');
    const month=i? (2022+Math.ceil(i/12))+' 年 '+((i-1)%12+1)+' 月信号':'起点';
    $('tip').textContent=month+'\nLightGBM   '+a.nav[i].toFixed(3)+'\n单 EP          '+b.nav[i].toFixed(3);
    $('tip').style.left=Math.max(0,Math.min(w-$('tip').offsetWidth,x(i)+(i<19?12:-$('tip').offsetWidth-12)))+'px';
  };
  point(null);
}
const graph=$('graph');
graph.onpointermove=graph.onpointerdown=e=>point(Math.min(36,Math.max(0,Math.round((e.clientX-graph.getBoundingClientRect().left-40)*36/(graph.clientWidth-60)))));
graph.onpointerleave=graph.onblur=()=>point(null);
graph.onkeydown=e=>{
  if(e.key==='Escape')point(null);
  if(['ArrowRight','ArrowLeft'].includes(e.key)){
    e.preventDefault();
    point(Math.min(36,Math.max(0,(cursor??(e.key==='ArrowRight'?0:37))+(e.key==='ArrowRight'?1:-1))));
  }
};
function table(key){
  const names=['七因子','＋基本面','＋流动性','十一因子'];
  $('factors').innerHTML=study.factors[key].map(([ic,n,d],i)=>'<tr><td>'+names[i]+'</td><td>'+ic.toFixed(4)+'</td><td>'+pct(n)+'</td><td>'+pct(d).replace('-','−')+'</td></tr>').join('');
  $('factorText').textContent=key==='GB'?'给七因子加入流动性信息，月均 Rank IC 从 0.0825 升到 0.0987。再加基本面，只升到 0.0995。':'十一因子 Ridge 的排名比 LightGBM 略准，净年化却低约 5.16 个百分点。';
}
function select(id,update){
  const buttons=$(id).querySelectorAll('button');
  buttons.forEach(b=>b.onclick=()=>{
    buttons.forEach(t=>t.setAttribute('aria-pressed',String(b===t)));
    update(b.dataset.id);
  });
}
select('modes',key=>{mode=key;draw()});
select('models',table);
table('GB');
draw();
new ResizeObserver(draw).observe(graph);
