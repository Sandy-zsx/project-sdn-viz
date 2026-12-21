const experiments=document.createElement('section')
experiments.innerHTML='<h2>实验记录与证据</h2><label>选择记录 <select id="archive"></select></label><p id="archiveState"></p><div id="evidence"></div>'
document.querySelector('main').append(experiments)
if(measureOnly){
 const picker=document.createElement('section')
 picker.append(experiments.querySelector('label'),$('archiveState'))
 $('report').before(picker)
 experiments.querySelector('h2').remove()
}
if(researchOnly)experiments.querySelector('h2').textContent='研究分析 · 选择实验快照'
const palette={path:'#7453b8',green:'#2369a8',blue:'#2f65b0',amber:'#a65b12',ink:'#24364b',line:'#b8c5c9'}
const round=n=>Number(n.toFixed(2))
const text=(x,y,s)=>'<text x="'+x+'" y="'+y+'" font-size="12" fill="#24364b">'+s+'</text>'
const segment=(a,b,color,width=2)=>'<line x1="'+a[0]+'" y1="'+a[1]+'" x2="'+b[0]+'" y2="'+b[1]+'" stroke="'+color+'" stroke-width="'+width+'"/>'
function svg(content,height){return '<svg style="width:100%;max-width:850px;background:#ffffff" viewBox="0 0 640 '+height+'" role="img">'+content+'</svg>'}
function panel(title,body,open=false){return '<details '+(open?'open':'')+'><summary>'+title+'</summary>'+body+'</details>'}
function chart(series,unit,xlabel,markers=[]){
 const colors=[palette.green,palette.blue,palette.path,palette.amber]
 const points=series.flatMap(s=>s.points).filter(p=>Number.isFinite(p[1]))
 if(!points.length)return '<p>没有可用样本。</p>'
 const xmax=Math.max(1,...points.map(p=>p[0])),ymax=Math.max(.001,...points.map(p=>p[1]))
 const px=p=>[60+535*p[0]/xmax,172-120*p[1]/ymax]
 let content=text(5,22,unit)+text(4,55,round(ymax))+text(42,174,0)+text(500,199,round(xmax)+' '+xlabel)+segment([60,48],[60,172],palette.line)+segment([60,172],[595,172],palette.line)
 series.forEach((s,i)=>{let prev=null;for(const p of s.points){if(p[1]==null){prev=null;continue}let q=px(p),color=colors[i%4];if(prev)content+=segment(prev,q,color);content+='<circle cx="'+q[0]+'" cy="'+q[1]+'" r="3" fill="'+color+'"/>';prev=q}})
 for(const [x,label] of markers){const at=px([x,0])[0];content+=segment([at,54],[at,172],palette.ink,1)+text(Math.min(at,552),43,label)}
 return svg(content,207)+'<div>'+series.map((s,i)=>'<span style="color:'+colors[i%4]+'">● '+s.label+'</span>').join('　')+'</div>'
}
let selectionGeneration=0, currentEvidence
async function loadHistory(key){
 const j=await(await fetch('/api/fusion/history')).json()
 const el=$('archive')
 el.replaceChildren(...j.runs.map(k=>new Option((j.labels?.[k]||'')+' · '+k,k)))
 if(!key)key=sessionStorage.getItem('fusion.selection')
 if(!j.runs.includes(key))key=null
 if(key&&j.runs.includes(key))$('archive').value=key
 if(!key&&$('state').dataset.name){
  const match=j.runs.find(k=>j.labels?.[k]?.startsWith($('state').dataset.name+' · '))
  if(match)el.value=match
 }
 if(el.value)await openRecord()
}
async function openRecord(){
 const generation=++selectionGeneration
 $('archiveState').textContent='正在读取观测与分配…'
 try{
 const x=await(await fetch('/api/fusion/history/'+encodeURIComponent($('archive').value))).json()
 if(generation!==selectionGeneration)return
 if(!x.result)throw Error('无法读取记录')
 sessionStorage.setItem('fusion.selection',$('archive').value)
 currentEvidence=x;result=x.result;show(result)
 $('archiveState').textContent=new Date(result.time*1000).toLocaleString()+'　'+(result.topology||'共享网格记录')+'　'+result.strategy
 $('advanced').hidden=false;mountResearch(result,$('archive').value)
 const a=x.analysis,d=x.result,N=d.flows.length
 const diagnostics='测量容量下界 '+a.lower+'，求得 C* = '+a.best+'。容量减 1 仅能匹配 '+a.certificate+'/'+N+' 条流。'
 const cv=measureOnly?'':chart([{label:'直接覆盖',points:a.curve.map(p=>[p.c,100*p.measured/N])},{label:'总可辨识',points:a.curve.map(p=>[p.c,100*p.identified/N])}],'覆盖率 %','容量 C')+chart([{label:'未知流 RMSE',points:a.curve.map(p=>[p.c,p.rmse])}],'字节 B','容量 C')
 const opened=Array.from($('evidence').children,x=>x.open)
 const tracePanel=panel('路径、测量点与逐流误差','<label>流 <select id="pickFlow"></select></label><div id="trace"></div>',true)
 const researchPanels='<details id="studyOne"></details><details id="studyTwo"></details>'+panel('研究三　路由、链路利用率与测量成本','<button id="compare">比较同条件记录</button> <button id="batch">按三种路由各实测三轮</button><p id="batchState"></p><div id="routeResults"></div>')
 $('evidence').innerHTML=(researchOnly?'':tracePanel)+(measureOnly?'':researchPanels)
 studies(d,a)
 if(!measureOnly){
   $('studyTwo').insertAdjacentHTML('beforeend',panel('普通最大流基线 · 容量与误差曲线','<p>'+diagnostics+'</p><p>固定快照重算，直接计数采用参考字节。没有未知流时误差留空。</p>'+cv))
   $('compare').onclick=compareRoutes
   $('batch').onclick=runBatch
   if(researchOnly){
     for(const [id,v] of Object.entries({flows:N,capacity:d.c,method:d.method,algorithm:d.algorithm||'NNLS'}))$(id).value=v
     $('batch').insertAdjacentHTML('beforebegin','<p>批量实测沿用所选记录的流数、容量、分配与推断方法，在上方当前网络运行。</p>')
   }
 }
 opened.forEach((open,i)=>$('evidence').children[i].open=open)
 if(researchOnly)return
 $('pickFlow').replaceChildren(...d.flows.map((f,i)=>new Option(f.id,i)));$('pickFlow').onchange=()=>drawTrace(d,+$('pickFlow').value)
 const body=document.querySelector('#report > table tbody')
 body.querySelectorAll('tr').forEach((row,i)=>{
   row.dataset.index=i
   row.dataset.error=Math.abs(d.truth[i]-(d.U.includes(i)?d.est[d.U.indexOf(i)]:d.known[i]))
   row.tabIndex=0
   const choose=()=>{$('pickFlow').closest('details').open=true;$('pickFlow').value=i;drawTrace(d,i);$('pickFlow').scrollIntoView({block:'center'})}
   row.onclick=choose
   row.onkeydown=e=>{if(e.key==='Enter')choose()}
 })
 const header=document.querySelector('#report > table th:last-child')
 header.innerHTML='<button type="button">绝对误差 B ↕</button>'
 let descending=true
 header.firstChild.onclick=()=>{
   const rows=[...body.rows].sort((a,b)=>(descending?1:-1)*(+b.dataset.error- +a.dataset.error))
   body.append(...rows);descending=!descending
 }
 drawTrace(d,0)
 }catch(e){$('archiveState').textContent=e.message}
}
function drawTrace(d,i){
 let f=d.flows[i],j=d.U.indexOf(i),v=j<0?d.known[i]:d.est[j],nodes=d.nodes
 const reason=j<0?'五元组规则直接计数':d.unique[j]?'未知矩阵零空间在该流上的分量为零':'方程存在改变该流字节数的零空间方向'
 const group=(d.groups||[]).find(g=>g.ids.includes(i+1))
 const rendered=detail(d,i)+'<p>下发路径 '+f.path.map(n=>'s'+n).join(' → ')+'。'+reason+'。'+(group?'同路径未知流 '+group.ids.join('、')+'；'+(group.total==null?'合计也不唯一。':'合计可辨识 '+round(group.total)+' B。'):'')+'</p>'
 const estimates=d.flows.map((_,k)=>{let u=d.U.indexOf(k);return u<0?d.known[k]:d.est[u]})
 let plot=chart([{label:'接收参考',points:d.truth.map((v,k)=>[k+1,v])},{label:'测量或估计',points:estimates.map((v,k)=>[k+1,v])}],'字节 B','流编号')
 let rates='<p>该历史记录只有窗口总量，无周期速率样本。</p>'
 if(d.samples?.length>1){
 const indexes=f.path.slice(1).map((n,k)=>d.edges.findIndex(([a,b])=>a===f.path[k]&&b===n))
 rates=chart(indexes.map(idx=>({label:d.edges[idx].join('→'),points:d.samples.slice(1).map((p,k)=>[p.t-d.samples[0].t,(p.counts[idx]-d.samples[k].counts[idx])*8e-6/(p.t-d.samples[k].t)])})),'实测 Mbps','秒',(d.send_interval||[]).map((t,i)=>[t,i?'发流结束':'发流开始']))
 let idleBytes=d.samples[0].counts.reduce((sum,v,k)=>sum+v-d.idle_sample.counts[k],0)
 rates+='<p>窗口 '+round(d.window_seconds)+' 秒，单次端口轮询最大跨度 '+round(Math.max(...d.samples.map(s=>s.skew))*1000)+' 毫秒。发流前空闲窗口合计 '+idleBytes+' 链路字节（逐有向边求和）。</p>'
 }
 $('trace').innerHTML=rendered+rates+plot
}
function signature(d){return JSON.stringify([d.topology||'',Object.entries(d.capacities||{}).sort(),d.links.map(e=>e.join('-')).sort(),d.flows.map(f=>[f.tuple,f.path[0],f.path.at(-1)]),d.truth,d.c,d.method,d.algorithm||'NNLS'])}
function peak(d){
 if(!d.samples?.length||!d.capacities)return null
 let maximum=0
 for(let k=1;k<d.samples.length;k++){let p=d.samples[k],q=d.samples[k-1];for(let i=0;i<d.edges.length;i++){let cap=d.capacities[d.edges[i].join('-')];if(!(cap>0))return null;maximum=Math.max(maximum,100*(p.counts[i]-q.counts[i])*8e-6/(p.t-q.t)/cap)}}
 return maximum
}
async function compareRoutes(){
 let chosen=currentEvidence.result,rows=[]
 for(const opt of $('archive').options){let x=(await(await fetch('/api/fusion/history/'+opt.value)).json()).result;if(x&&signature(x)===signature(chosen))rows.push(x)}
 let table='<table><tr><th>策略</th><th>轮数</th><th>C* 范围</th><th>可辨识率范围</th><th>峰值利用率范围</th><th>未知流 RMSE 范围</th></tr>'
 const range=a=>a.length?round(Math.min(...a))+'～'+round(Math.max(...a)):'无样本'
 for(const strategy of ['spf','mst','custom']){let runs=rows.filter(r=>r.strategy===strategy);table+='<tr>'+[strategy,runs.length,range(runs.map(r=>r.best)),range(runs.map(r=>100*(Object.keys(r.a).length+r.unique.filter(Boolean).length)/r.flows.length))+' %',range(runs.map(peak).filter(x=>x!=null))+' %',range(runs.filter(r=>r.U.length).map(r=>r.rmse))+' B'].map(v=>'<td>'+v+'</td>').join('')+'</tr>'}
 $('routeResults').innerHTML=table+'</table>';brief($('routeResults').innerText)
}
async function runBatch(){
 if(running)return
 running=true;$('batch').disabled=true
 try{let key;for(let k=0;k<3;k++)for(const strategy of ['spf','mst','custom']){$('batchState').textContent='第 '+(k+1)+' 轮 · '+strategy;let r=await fetch('/api/fusion/run',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({strategy,method:$('method').value,algorithm:$('algorithm').value,flows:+$('flows').value,capacity:!researchOnly&&$('autoCapacity').checked?'auto':+$('capacity').value})});let x=await r.json();if(!x.ok)throw Error(x.error);key=x.key}await loadHistory(key);sync.postMessage(key);await compareRoutes();$('routeResults').closest('details').open=true;$('batchState').textContent='九次实测完成。'}
 catch(e){$('batchState').textContent=e.message}finally{running=false;$('batch').disabled=false;refresh()}
}
$('archive').onchange=()=>{sync.postMessage($('archive').value);openRecord()}
loadHistory().catch(e=>$('archiveState').textContent=e.message)
