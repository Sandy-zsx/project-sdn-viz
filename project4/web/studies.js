const sync=new BroadcastChannel('measure-runs')
sync.onmessage=e=>{if(!running)loadHistory(e.data)}
const view=new URLSearchParams(location.search).get('embed')
const researchOnly=view==='research',measureOnly=view==='measure'
document.body.classList.toggle('research',researchOnly)
const esc=s=>String(s).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;')
const fmt=v=>v==null?'—':Number(v.toPrecision(6))
const pct=v=>round(100*v)+'%'
const colors=['#0b7867','#306ab5','#b45024']
const stateName=['直接测量','唯一推断','不可唯一辨识']
function grid(name,heads,rows){
 const row=(r,t)=>'<tr>'+r.map(x=>'<'+t+'>'+esc(x)+'</'+t+'>').join('')+'</tr>'
 return '<div class="sheet"><div class="scroll"><table><thead>'+row(heads,'th')+'</thead><tbody>'+rows.map(r=>row(r,'td')).join('')+'</tbody></table></div><button data-copy>复制表格</button><button data-csv="'+name+'">导出 CSV</button></div>'
}
document.addEventListener('click',async e=>{
 const target=e.target,box=target.closest('.sheet')
 if(box&&target.matches('button')){
  let rows=Array.from(box.querySelector('table').rows,r=>Array.from(r.cells,c=>c.textContent))
  if(target.hasAttribute('data-copy')){
   try{await navigator.clipboard.writeText(rows.map(r=>r.join('\t')).join('\n'));target.textContent='已复制'}
   catch{let range=document.createRange();range.selectNodeContents(box.querySelector('table'));getSelection().removeAllRanges();getSelection().addRange(range);target.textContent='已选中，请按 Ctrl+C'}
  }else{
   const csv=rows.map(r=>r.map(v=>'"'+v.replaceAll('"','""')+'"').join(',')).join('\r\n')
   let link=document.createElement('a');link.download=target.dataset.csv+'-'+result.time+'.csv'
   link.href=URL.createObjectURL(new Blob(['\ufeff',csv],{type:'text/csv;charset=utf-8'}));link.click();setTimeout(()=>URL.revokeObjectURL(link.href),5000)
  }
 }
 const g=target.closest('#evidence svg')
 if(g){let z=document.createElement('dialog');z.innerHTML='<button>关闭放大图</button>';z.append(g.cloneNode(true));document.body.append(z);z.firstChild.onclick=()=>z.close();z.onclose=()=>z.remove();z.showModal()}
})
function route(d,i){
 const f=d.flows[i],l=d.layout
 const host=ip=>l?.hosts.find(h=>h.ip.split('/')[0]===ip)?.name||ip
 return [host(f.tuple[0]),...f.path.map(v=>l?.switches.find(n=>n.dpid===v)?.name||'s'+v),host(f.tuple[1])]
}
function status(p,i){return p.a[i]!=null?0:p.unique.includes(i)?1:2}
function diagram(d,p,selected,other){
 const spec=d.layout,coords={},names={},sw=spec?.switches||d.nodes.map((v,i)=>({name:'s'+v,dpid:v,x:i%4,y:Math.floor(i/4)}))
 const all=sw.concat(spec?.hosts||[])
 const scale=(k,size,margin)=>{
  const values=all.map(n=>n[k]),min=Math.min(...values),max=Math.max(...values)
  return v=>margin+(v-min)*size/(max-min||1)
 }
 const X=scale('x',670,45),Y=scale('y',493,32)
 all.forEach(n=>{coords[n.name]=[X(n.x),Y(n.y)];if(n.dpid!=null)names[n.dpid]=n.name})
 const links=spec?.links||d.links.map(([a,b])=>({a:names[a],b:names[b]}))
 let s=links.map(({a,b})=>segment(coords[a],coords[b],'#b3c2bf',2)).join('')
 const changed=i=>other&&(p.a[i]!==other.a[i]||status(p,i)!==status(other,i))
 const path=(i,color,w,offset)=>{
  let r=route(d,i)
  for(let j=1;j<r.length;j++){
   let a=coords[r[j-1]],b=coords[r[j]]
   if(!a||!b)continue
   let angle=Math.atan2(b[1]-a[1],b[0]-a[0]),dx=-offset*Math.sin(angle),dy=offset*Math.cos(angle)
   s+=segment([a[0]+dx,a[1]+dy],[b[0]+dx,b[1]+dy],color,w)
   if(i===selected)s+='<path d="M-9,-6 L6,0 L-9,6Z" fill="'+color+'" transform="translate('+((a[0]+b[0])/2+dx)+' '+((a[1]+b[1])/2+dy)+') rotate('+angle*180/Math.PI+')"/>'
  }
 }
 if(other)d.flows.forEach((_,i)=>path(i,colors[status(p,i)],changed(i)?4:1.6,(status(p,i)-1)*5))
 if(selected!=null)path(selected,other?colors[status(p,selected)]:palette.path,5,0)
 for(let n of all){
  let [x,y]=coords[n.name],id=n.dpid,host=id==null,load=host?0:Object.values(p.a).filter(v=>v===id).length
  const hi=!host&&p.a[selected]===id,mod=!host&&other&&d.flows.some((_,i)=>changed(i)&&(p.a[i]===id||other.a[i]===id))
  const col=load===0?'#758890':load===p.c?'#bb4b29':'#2369a8'
  s+='<g transform="translate('+x+' '+y+')"><circle r="16" fill="'+(host?'#e7d6ad':hi?'#2369a8':'#183e49')+'" stroke="'+(hi?'#eaa01e':mod?'#aa56ad':'white')+'" stroke-width="'+(hi||mod?5:2)+'"/><text y="5" font-size="14" text-anchor="middle" fill="'+(host?'#172d36':'white')+'">'+esc(n.name)+'</text>'
  if(!host)s+='<g transform="translate(19 -19)"><rect width="54" height="32" rx="5" fill="#fffcf2" stroke="'+col+'"/><text x="27" y="17" font-size="16" font-weight="bold" text-anchor="middle" fill="'+col+'">'+load+'/'+p.c+'</text><rect x="5" y="22" width="44" height="5" fill="#dee5df"/><rect x="5" y="22" width="'+(p.c?44*load/p.c:0)+'" height="5" fill="'+col+'"/></g>'
  s+='</g>'
 }
 return '<svg viewBox="0 0 800 560" style="width:100%;background:#ffffff" role="img">'+s+'</svg><small>'+(spec?(d.reconstructed?'历史记录 · 按匹配的拓扑库还原':'测量时拓扑快照'):'缺少原布局 · 仅显示交换机连接')+'　灰 空闲 / 绿 部分 / 橙 已满 · 金圈 当前测量点</small>'
}
function detail(d,i){
 const f=d.flows[i],j=d.U.indexOf(i),v=j<0?d.known[i]:d.est[j],err=Math.abs(d.truth[i]-v),r=route(d,i)
 return diagram(d,d,i)+grid('单流-'+f.id,['流编号','源主机','目的主机','实际转发路径','测量位置','参考 B','测量或推断 B','绝对误差 B','相对误差','辨识状态'],[[f.id,r[0],r.at(-1),r.join(' → '),j<0?'s'+d.a[i]:'—',d.truth[i],fmt(v),fmt(err),d.truth[i]?pct(err/d.truth[i]):'参考为零',stateName[j<0?0:d.unique[j]?1:2]]])
}
function matrix(d,p){
 const ids=p.U.map(i=>d.flows[i].id)
 const relations=p.relations.map(z=>z.map((v,k)=>Math.abs(v)<1e-8?'':(v>0?'+':'')+v.toFixed(4)+'·'+ids[k]).join(' ')+' ≈ 0').join('<br>')
 return '<p>未知列 '+ids.length+' · 秩 '+p.rank+' · 零空间维数 '+p.relations.length+'</p>'+panel('展开未知流矩阵与线性相关关系','移去直接计数的列后，各行对应有向链路。若存在下列列组合，沿该方向改变流量不会改变观测，系数非零的流无法唯一确定。<p>'+ (relations||'未知列线性无关，解唯一。')+'</p>'+grid('未知路由矩阵',['边',...ids],d.A.map((r,i)=>[d.edges[i].join('→'),...p.U.map(k=>r[k])])))
}
function bars(title,values,stack=false){
 let max=stack?Math.max(...values.map(v=>v.reduce((a,b)=>a+b,0))):Math.max(.001,...values.flat().filter(Number.isFinite)),s=text(10,18,title)
 values.forEach((v,j)=>{
  let x=112,y=50+j*50;s+=text(8,y,['普通最大流','可辨识性感知'][j])
  v.forEach((n,i)=>{let w=n==null?0:420*n/max;s+='<rect x="'+x+'" y="'+(y-17)+'" width="'+w+'" height="24" fill="'+colors[i]+'"/>';x+=w})
  s+=text(536,y,v.map(fmt).join(' / '))
 })
 return svg(s,125)
}
let stops=[]
function player(el,steps,draw,done){
 let at=0,timer
 const stop=()=>{clearInterval(timer);timer=null}
 stops.push(stop)
 el.innerHTML='<button>播放</button><button>暂停</button><button>单步</button><button>重播</button> <span></span>'
 function paint(){el.lastChild.textContent=(at+1)+'/'+steps.length+' · '+steps[at].title;draw(steps[at],at)}
 function next(){at=Math.min(at+1,steps.length-1);paint();if(at===steps.length-1){stop();done()}}
 function play(){stop();if(at===steps.length-1)at=0;paint();timer=setInterval(next,1250)}
 let b=el.querySelectorAll('button');b[0].onclick=play;b[1].onclick=stop;b[2].onclick=()=>{stop();if(at===steps.length-1){at=0;paint()}else next()};b[3].onclick=()=>{at=0;play()}
 paint()
 return i=>{stop();at=i;paint()}
}
function studies(d,a){
 stops.forEach(f=>f());stops=[]
 const N=d.flows.length,M=Object.keys(d.a).length,U=d.unique.filter(Boolean).length
 if(!researchOnly){
 if(!$('summaryBox'))$('metrics').insertAdjacentHTML('afterend','<div id="summaryBox"></div>')
 $('summaryBox').innerHTML=grid('本轮实测',['总流数','每台测量容量','最小全覆盖容量 C*','直接测量流数','可唯一推断流数','不可唯一辨识流数','未知流 RMSE (B)'],[[N,d.c,a.best,M,U,N-M-U,d.U.length?fmt(d.rmse):'无未知流']])
 }
 if(measureOnly)return
 const one=$('studyOne'),two=$('studyTwo')
 const [base,aware]=a.alternatives
 const params='<h4>参数设置</h4>'+esc(d.topology||'历史网格')+' · '+esc(d.strategy)+' · '+N+' 流 · 每台 C='+d.c+' · '+esc(d.algorithm||'NNLS')+'<p>固定实测快照重算 · 路径及链路字节保持不变，用参考值模拟新测量点。动画为算法推演。</p><button class="history">选择历史实验</button><button class="recalc">重新计算</button><button class="again">当前网络按此参数重新实测</button>'
 const counts=p=>[p.measured,p.unique.length,N-p.identified]
 const rate=p=>pct(p.identified/N)
 const summary=p=>counts(p).join(' / ')+' · 可辨识率 '+rate(p)+' · RMSE '+fmt(p.rmse)+' B'
 function card(label,p,sel,other){
  return '<div class="card"><b>'+label+' · C='+p.c+'</b>'+diagram(d,p,sel,other)+'<p>'+summary(p)+'</p>'+d.flows.map((f,i)=>'<button data-flow="'+i+'" style="color:'+colors[status(p,i)]+';border:'+(i===sel?'2px solid #172b36':other&&(p.a[i]!==other.a[i]||status(p,i)!==status(other,i))?'2px solid #aa56ad':'1px solid #cad4d1')+'">'+f.id+(p.a[i]?' @s'+p.a[i]:'')+'</button>').join('')+'</div>'
 }
 const legend='<p>点击流编号查看路径。<span style="color:#2369a8">绿 直接测量</span> / <span style="color:#306ab5">蓝 唯一推断</span> / <span style="color:#b45024">橙 不可辨识</span> · 紫框表示分配或状态变化。点击图表放大。</p>'
 const delta=aware.identified-base.identified,error=base.rmse==null?null:base.rmse-aware.rmse
 const conclusion='可辨识流数'+(delta>0?'增加 '+delta:delta<0?'减少 '+(-delta):'不变')+'，'+rate(base)+' → '+rate(aware)+'。未知流 RMSE '+(error==null?'无可比样本':error===0?'不变':(error>0?'降低 ':'升高 ')+fmt(Math.abs(error))+' B')+'。交换后未知流集合可能不同。'
 const values=p=>[...counts(p),100*p.identified/N,p.rmse]
 const rows=['直接测量流数','唯一推断流数','不可辨识流数','总可辨识率 %','未知流 RMSE B'].map((name,i)=>{
  let l=values(base)[i],r=values(aware)[i],change=(r-l)*([2,4].includes(i)?-1:1)
  return [name,fmt(l),fmt(r),l==null?'—':(change>0?'+':'')+fmt(change)+(i===3?' 个百分点':'')]
 })
 const steps=[{title:'初始最大流分配',p:base}]
 for(let t of a.trace){
  steps.push({title:'释放 s'+t.switch+' 上的 '+d.flows[t.out].id,p:t.release,i:t.out},
   {title:'交换为 '+d.flows[t.into].id+' @s'+t.switch,p:t.trial,i:t.into},
   {title:'重新计算可辨识性 · 秩 '+t.trial.rank+' · 唯一推断 '+t.trial.unique.length,p:t.trial,i:t.into})
 }
 steps.push({title:'最终分配 · '+a.trace.length+' 次有效交换',p:aware})
 one.innerHTML='<summary>研究一　测哪些流更有利于推断</summary><h4>实验目的</h4>同等容量下，改变测量对象能否减少歧义？'+params+'<h4>实验过程</h4><div id="swapPlay"></div>'+legend+'<div class="pair" id="twins"></div><div id="stepRank"></div><h4>结果对比 · 改善为正</h4>'+grid('分配比较',['指标','普通最大流','可辨识性感知','改善幅度'],rows)+bars('辨识状态 · 直接 / 唯一 / 不可辨识',[counts(base),counts(aware)].map(v=>v.map(n=>n)),true)+bars('可辨识率 %',[base,aware].map(p=>[100*p.identified/N]))+bars('未知流 RMSE · B',[base,aware].map(p=>[p.rmse]))+'<h4>原理解释</h4>固定路径的完整路由矩阵不变。仅在同一交换机上交换经过它的流，依次优先提高未知列秩、唯一流数，再降低条件数，最多搜索三轮。'+panel('完整路由矩阵 A',grid('路由矩阵',['链路',...d.flows.map(f=>f.id)],d.A.map((r,i)=>[d.edges[i].join('→'),...r])))+'交换前'+matrix(d,base)+'交换后'+matrix(d,aware)+'<h4>实验结论</h4>'+conclusion
 const changedFlows=d.flows.map((f,i)=>base.a[i]!==aware.a[i]||status(base,i)!==status(aware,i)?f.id+' '+(base.a[i]?'s'+base.a[i]:stateName[status(base,i)])+' → '+(aware.a[i]?'s'+aware.a[i]:stateName[status(aware,i)]):null).filter(Boolean)
 const changes=document.createElement('p')
 changes.textContent='最终变化 · '+(changedFlows.join('；')||'没有变化')
 one.append(changes)
 if(researchOnly)one.open=true
 let selected=a.trace[0]?.into??0
 function pair(el,left,right,p,q){
  function paint(){
   el.innerHTML=card(left,p,selected,q)+card(right,q,selected,p)
   el.querySelectorAll('button').forEach(b=>b.onclick=()=>{selected=+b.dataset.flow;paint()})
  }
  paint()
 }
 const swapSeek=player($('swapPlay'),steps,s=>{if(s.i!=null)selected=s.i;pair($('twins'),'普通最大流','可辨识性感知',base,s.p);$('stepRank').innerHTML=matrix(d,s.p)},()=>brief(conclusion))
 swapSeek(steps.length-1)
 const h=a.identify_capacity,save=pct((a.best-h)/a.best),kind=a.exact?'精确最小容量':'可行上界'
 const capReport='全直接 C* = '+a.best+' · 全可辨识'+kind+' '+h+' · '+(a.exact?'可节省 ':'至少可节省 ')+save
 const scan=a.scan,trend=chart([{label:'直接测量覆盖率',points:scan.map(p=>[p.c,100*p.measured/N])},{label:'总可辨识率',points:scan.map(p=>[p.c,100*p.identified/N])}],'覆盖率 %','容量 C',h===a.best?[[h,'两者 '+h]]:[[h,'辨识 '+h],[a.best,'C* '+a.best]])
 two.innerHTML='<summary>研究二　直接覆盖与完全可辨识的容量</summary><h4>实验目的</h4>最少需要多少表项才能恢复全部流量？'+params+'<h4>实验过程</h4><div id="scanPlay"></div><label>容量 C <input id="slider" type="range" min="0" max="'+scan.at(-1).c+'" value="0"></label><div id="attempt"></div><h4>结果对比</h4><div class="card">'+capReport+'</div>'+legend+'<div class="pair" id="bounds"></div>'+grid('容量扫描',['容量 C','直接测量','唯一推断','不可辨识','总可辨识率','全部可辨识','未知列秩 / 列数'],scan.map(p=>[p.c,...counts(p),rate(p),p.identified===N?'是':'否',p.rank+' / '+p.U.length]))+trend+'<h4>原理解释</h4><p>C*−1 时最大流只能覆盖 '+a.certificate+'/'+N+'，C* 处可全覆盖。完全辨识只需未知列线性无关。扫描优先使用普通最大流，若其选点产生歧义且已知更好方案，则沿用可行分配。</p><p>矩阵秩 '+a.rank+'，至少直接测量 '+(N-a.rank)+' 条。'+(a.exact?(h===0?'容量不能为负。':N>12?'该方案达到矩阵秩给出的容量下界。':'将任意独立未知列扩充到基只会减少所需测量。枚举所有列基并对补集求最小容量，均不能低于 '+h+'。'):'本轮未枚举全部列基。更低容量下当前分配失败，不排除其他可行分配。')+'</p>'+matrix(d,a.feasible)+'<h4>实验结论</h4>'+capReport
 pair($('bounds'),'全部直接测量','完全可辨识',scan[a.best],a.feasible)
 let seek=player($('scanPlay'),scan.map(p=>({p,title:'C='+p.c+' · '+(p.identified===N?'全部可辨识':'当前方案仍有歧义')})),({p})=>{
  $('slider').value=p.c
  $('attempt').innerHTML=card('当前分配',p,selected)+matrix(d,p)+panel('未知流推断值',grid('容量推断',['流','推断 B'],p.U.map((v,i)=>[d.flows[v].id,fmt(p.est[i])])))
  $('attempt').querySelectorAll('button[data-flow]').forEach(b=>b.onclick=()=>{selected=+b.dataset.flow;seek(p.c)})
 },()=>brief(capReport))
 $('slider').oninput=e=>seek(+e.target.value)
 for(const el of [one,two]){
  el.querySelector('.history').onclick=()=>{$('archive').scrollIntoView();$('archive').focus()}
  el.querySelector('.recalc').onclick=async()=>{const id=el.id;await openRecord();$(id).open=true;brief(id==='studyOne'?conclusion:capReport)}
  el.querySelector('.again').onclick=()=>{
   if($('go').disabled){brief('网络忙或未就绪，请稍后再试');return}
   for(let k of ['strategy','method','algorithm','flows','capacity'])$(k).value=({flows:N,capacity:d.c,algorithm:d.algorithm||'NNLS'})[k]??d[k]
   $('runPanel').scrollIntoView();$('go').click()
  }
 }
 for(let [term,explain] of [['RMSE','均方根误差，越小表示估计越接近参考值'],['秩','线性无关列的最大数量'],['零空间','使链路观测不变的流量变化向量集合'],['条件数','反映求解对观测扰动的敏感程度'],['C*','能直接测量全部流的最小统一容量'],['唯一推断','由链路方程能唯一确定该流的值']]){
  let walker=document.createTreeWalker($('evidence'),NodeFilter.SHOW_TEXT),nodes=[]
  while(walker.nextNode())if(walker.currentNode.data.includes(term)&&!walker.currentNode.parentElement.closest('svg,abbr,button'))nodes.push(walker.currentNode)
  for(let node of nodes){let ab=document.createElement('abbr');ab.title=explain;ab.textContent=term;let part=node.splitText(node.data.indexOf(term));part.splitText(term.length);part.replaceWith(ab)}
 }
}
