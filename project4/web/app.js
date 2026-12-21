const $=id=>document.getElementById(id),put=(id,s)=>$(id).innerHTML=s,fmt=x=>Number(x.toFixed(3)),pct=x=>fmt(x*100)+'%',svg=(s,h=300)=>'<svg viewBox="0 0 520 '+h+'">'+s+'</svg>',line=([x,y],[a,b],color='#c9d7d9',w=2)=>'<line x1="'+x+'" y1="'+y+'" x2="'+a+'" y2="'+b+'" stroke="'+color+'" stroke-width="'+w+'"/>',txt=([x,y],s,col='#25454b')=>'<text text-anchor="middle" x="'+x+'" y="'+(y+5)+'" fill="'+col+'">'+s+'</text>',node=([x,y],s,col)=>'<circle cx="'+x+'" cy="'+y+'" r="19" fill="'+col+'"/>'+txt([x,y],s,'white'),table=(h,rows)=>'<table><thead><tr>'+h.map(a=>'<th>'+a+'</th>').join('')+'</tr></thead><tbody>'+rows.map(r=>'<tr>'+r.map(a=>'<td>'+a+'</td>').join('')+'</tr>').join('')+'</tbody></table>'
let d,r,F,V,L,k,timer,seq=0,rows
function stop(){clearInterval(timer);timer=null;put('play','播放')}
function topo(p=[]){
 const pos=v=>V.length<=4?[65+(v-1)*125,140]:[260+206*Math.cos(6.283*v/V.length),150+125*Math.sin(6.283*v/V.length)]
 put('top',svg(d.links.map(([a,b])=>line(pos(a),pos(b))).join('')+p.slice(1).map((v,i)=>line(pos(p[i]),pos(v),'#ee8734',5)).join('')+V.map(v=>node(pos(v),'s'+v,L[v]&&L[v]>=r.c?'#c05a22':L[v]?'#438cce':'#718590')).join('')))
}
function draw(){
 const h=Math.max(300,25*F.length,44*V.length),a=i=>[65,(i+.5)*h/F.length],b=v=>[440,(v-.5)*h/V.length]
 let s='',z=''
 const frame=r.frames?.[k-1],match=frame?.a||r.a
 F.forEach(({path,id},i)=>{for(let v of path)s+=line(a(i),b(v),'#dce4e5',1);if((frame||i<k)&&match[i])z+=line(a(i),b(match[i]),'#e67c24',3);z+=txt([32,a(i)[1]],id)})
 $('bi').style='max-height:440px;overflow:auto';put('bi',svg(s+z+V.map(v=>node(b(v),'s'+v,'#335f90')).join(''),h).replace('<svg','<svg style="max-height:none"'))
 put('progress',k+' / '+total()+' '+(frame?frame.path.map(v=>v==='s'?'源':v==='t'?'汇':v<0?'f'+(-v):'s'+v).join(' → '):'分配展示'));if(k>=total()){if(timer||k===total()&&document.activeElement===$('step'))brief('算法推演 · '+F.length+' 流 · C* = '+d.best+' · 直接测量 '+Object.keys(r.a).length+' · 唯一推断 '+r.unique.filter(Boolean).length);stop()}
}
function chart(keys,labels,max){
 const lo=d.curve[0].c,hi=d.curve.at(-1).c
 const x=c=>hi===lo?260:50+420*(c-lo)/(hi-lo)
 let s='',colors=['#167c80','#3465bb']
 for(const [c,color] of [[d.best,'#549de1'],[d.identify_capacity,'#c77b29']]){
   if(c>=lo&&c<=hi)s+=line([x(c),38],[x(c),215],color,color==='#549de1'?5:2)
 }
 keys.forEach((key,j)=>{
   s+=txt([145+220*j,16],labels[j],colors[j])
   let prev
   d.curve.forEach((a,i)=>{
     const pt=[x(a.c),209-155*a[key]/(max||1)]
     if(prev)s+=line(prev,pt,colors[j],2)
     prev=pt
     const value=fmt(a[key]*(key==='rmse'?1:100))
     s+='<circle cx="'+pt[0]+'" cy="'+pt[1]+'" r="3" fill="'+colors[j]+'"><title>C='+a.c+' · '+value+'</title></circle>'
     if(i%Math.ceil(d.curve.length/7)===0){
       s+=txt([pt[0],pt[1]+(j?15:-15)],value,colors[j])
       if(!j)s+=txt([pt[0],240],'C='+a.c)
     }
   })
 })
 return svg(s,260)
}
let scanParams=null
function chooseCapacity(value){
 $('numberC').value=value
 load()
}
$('scan').onsubmit=e=>{
 e.preventDefault()
 if(+$('start').value>+$('end').value)return brief('扫描起点不能大于终点')
 scanParams={start:$('start').value,end:$('end').value,step:$('stepSize').value}
 load()
}
$('autoScan').onclick=()=>{scanParams=null;load()}
$('zero').onclick=()=>chooseCapacity(0)
$('idCap').onclick=()=>chooseCapacity(d.identify_capacity)
$('near').onclick=()=>chooseCapacity(d.best-1)
$('bestCap').onclick=()=>chooseCapacity(d.best)
$('c').oninput=()=>{$('numberC').value=$('c').value}
const metric=x=>x==null?'—':fmt(x)
function renderComparison(){
 const labels={random:'Random',greedy:'Greedy',max:'Dinic',rank:'可辨识性感知'}
 const plan=d.placements.map(p=>[labels[p.method],Object.keys(p.a).length,pct(p.coverage),
   fmt(p.placement_ms),F.map((f,i)=>p.a[i]?'s'+p.a[i]:'—').join(' / ')])
 const trap=d.config.name==='trap'?'<p>在 C=1 时，贪心按路径顺序打破平局。f1 占用 s1，f2 占用 s2，f3 无处可放。最大流可沿反向边将 f2 改派到 s3，为 f3 腾出 s2。选择最大流并将容量设为 1，点击重播查看调整。</p>':''
 put('placement',trap+table(['自动策略','测量数','覆盖率','分配 ms','按流编号排列的测量点'],plan)+
   '<p>二分搜索 + Dinic　'+fmt(d.optimal_ms)+' ms　·　'+
   (d.milp==null?'MILP 限 16 流以内':'MILP　'+fmt(d.milp_ms)+' ms　·　最小容量'+(d.best===d.milp?'一致':'不一致'))+'</p>')
 const max=Math.max(...d.comparison.map(x=>x.rmse))
 const selected=d.comparison.find(x=>x.alg===d.config.alg)
 put('compare','<p>直接测量 '+Object.keys(r.a).length+'　唯一推断 '+selected.unique_count+'　不可辨识 '+selected.unidentifiable+'</p>'+
   (r.U.length?table(['算法','MAE B','RMSE B','MAPE %','NRE','推断 ms'],d.comparison.map(x=>[
   x===selected?'<b>'+x.alg+'</b>':x.alg,fmt(x.mae),
   '<meter min="0" max="'+(max||1)+'" value="'+x.rmse+'"></meter> '+fmt(x.rmse),
   metric(x.mape),metric(x.nre),fmt(x.inference_ms)])):'全部流已直接测量，无需推断。'))
 $('sensitivity').parentElement.hidden=!r.U.length
 const sweep=d.sensitivity.slice().sort((a,b)=>a.alg.localeCompare(b.alg)||a.alpha-b.alpha)
 put('sensitivity',table(['算法','α（默认 0.01）','MAE B','RMSE B','MAPE %'],
   sweep.map(x=>[x.alg,x.alpha,fmt(x.mae),fmt(x.rmse),metric(x.mape)])))
}
async function load(reset=false){
 let id=++seq;stop()
 let q=new URLSearchParams();for(let el of document.querySelectorAll('nav input,nav select'))q.set(el.id=='name1'?'name':el.id,el.value)
 q.delete('c')
 q.delete('numberC')
 if(reset)scanParams=null
 else if(d)q.set('c',$('numberC').value)
 if(scanParams)for(const [key,val] of Object.entries(scanParams))q.set(key,val)
 put('stats','正在计算容量与推断结果…')
 let result
 try{result=await(await fetch('/api/p4/solve?'+q)).json()}
 catch{if(id===seq)put('stats','计算失败，请检查服务后重试');return}
 if(id!=seq)return
 if(result.error)return put('stats','请检查输入')
 d=result;r=d.current;V=d.nodes;F=d.flows;k=total();$('manual').hidden=$('name1').value!='three';$('c').max=Math.max(Math.min(F.length,d.best+2),r.c)
 for(const key of ['numberC','start','end','stepSize'])$(key).max=F.length
 $('n').disabled=['six','three','same','trap','campus'].includes(d.config.name)
 $('numberC').value=$('c').value=r.c
 $('start').value=scanParams?.start??0
 $('end').value=scanParams?.end??Math.min(F.length,d.best+1)
 $('stepSize').value=scanParams?.step??1
 const bound=d.exact?'完全辨识最小容量':'完全辨识容量可行上界'
 put('limits',(d.config.name==='campus'?'校园网 · s1 核心、s2 教学、s3 宿舍、s4 服务器、s5 备用汇聚<br>':'')+F.length+' 条流　·　C* = '+d.best+'　·　'+bound+' '+d.identify_capacity+'　·　容量节省'+(d.exact?'':'至少 ')+pct(d.saving)+'　·　当前 C / C* = '+pct(r.c/d.best)+'<br><small>辨识容量由可行分配验证，当前策略在同一容量下可能选中其他流。手动输入范围 0～'+F.length+'。</small>')
 put('scanInfo','共 '+d.curve.length+' 个采样点　·　'+bound+' '+d.identify_capacity+'　·　C* '+d.best)
 L=V.reduce((a,v)=>({...a,[v]:Object.values(r.a).filter(x=>x==v).length}),{})
 put('stats','最小容量 C*　'+d.best+'　　 当前 C　'+r.c+'　　 直接覆盖　'+pct(r.coverage)+'　　 可辨识　'+pct(r.identified)+'　　 未知流 RMSE　'+fmt(r.rmse)+' B')
 mountResearch(d);renderComparison();topo();draw();put('loads',V.map(v=>'s'+v+' <meter max="'+(r.c||1)+'" value="'+L[v]+'"></meter> '+L[v]+'/'+r.c).join('　'))
 put('proof','容量下界 '+d.lower+'　·　二分查找 '+d.steps.map(([c,n])=>'C='+c+' 覆盖 '+n+'/'+F.length).join(' → ')+'　·　C*−1 仅覆盖 '+d.certificate+' 条　·　MILP '+(d.milp??'仅小规模')+'<p>二分图 b-匹配中，每条流选一个路径上的交换机，每台最多接收 C 条流。集合覆盖优化启用交换机数量，可能集中负载。</p>')
 put('cover',chart(['coverage','identified'],['直接覆盖','可辨识'],1));put('err',chart(['rmse'],[$('alg').value],Math.max(...d.curve.map(a=>a.rmse))))
 rows=F.map((f,i)=>{let j=r.U.indexOf(i),m=j<0,s=m?'measured':r.unique[j]?'inferred':'unidentifiable';return [f.id,f.tuple.join(' / '),f.path.join(' → '),m?'s'+r.a[i]:'—',d.truth[i],m?d.truth[i]:fmt(r.est[j]),m?0:fmt(r.errors[j]),m?(d.truth[i]?0:'—'):metric(r.ape[j]),'<b class="'+s+'">'+s+'</b>']})
 put('flows',table(['流','五元组','路径','测量点','真值 B','测量或估计 B','绝对误差 B','绝对百分比误差 %','状态'],rows))
 document.querySelectorAll('#flows tbody tr').forEach((el,i)=>el.onclick=()=>topo(F[i].path))
 put('mat','秩 '+r.rank+'　零空间维数 '+r.nullity+'　残差 '+fmt(r.residual)+'　MAE '+fmt(r.mae)+'　同路径组 '+JSON.stringify(r.groups)+table(['链路',...F.map(f=>f.id),'y','b'],d.A.map((a,i)=>[d.edges[i].join(' → '),...a.map(x=>x?'<b>1</b>':'·'),d.y[i],r.b[i]]))+'<p>橙色状态表示零空间允许该流的值变化。即使残差为零，估计也可能不唯一。</p>')
}
$('controls').onchange=e=>{
 if(!e.target.reportValidity())return
 load(['name1','route','n','seed'].includes(e.target.id))
}
function total(){return r.frames?.length||F.length}
$('step').onclick=()=>{stop();k=k>=total()?1:k+1;draw()}
function play(){if(timer)return stop();if(k>=total())k=0;put('play','暂停');timer=setInterval(()=>{k++;draw()},+$('speed').value)}
$('play').onclick=play;$('reset').onclick=()=>{stop();k=0;draw();play()}
function save(s,ext){let a=document.createElement('a');a.href=URL.createObjectURL(new Blob([s]));a.download='p4.'+ext;a.click();setTimeout(()=>URL.revokeObjectURL(a.href),1000)}
$('save').onclick=()=>save(JSON.stringify(d),'json')
$('csv').onclick=()=>save('id,tuple,path,switch,truth,estimate,error,ape_percent,status\n'+rows.map(a=>a.join(',').replace(/<[^>]+>/g,'')).join('\n'),'csv')
$('method').add(new Option('可辨识性感知','rank'))
fetch('/api/p4/live').then(a=>a.json()).then(x=>put('extra','<h3>隔离网络实测回放 · '+new Date(x.time*1000).toLocaleString()+'</h3>Mininet / OpenFlow 1.3 · 三交换机链 · 仅测 f1　'+x.measured+' B　链路计数 '+x.y.join(' / ')+' B'+table(['未知流','接收参考 B','NNLS 估计 B','绝对误差 B'],x.U.map((i,j)=>['f'+(i+1),x.truth[i],fmt(x.est[j]),fmt(x.errors[j])]))+'<p>参考量按 UDP 载荷加每包 42 字节折算。端口汇总可能包含额外报文。该快照独立于上方离线实验。</p><a href="/api/p4/results">下载批量对比实验 CSV</a>'))
async function showShared(){
 const response=await fetch('/api/p4/shared?run='+encodeURIComponent($('sharedRun').value))
 if(!response.ok)throw new Error('无法读取实验记录')
 const x=await response.json()
 put('sharedData','<p>'+new Date(x.time*1000).toLocaleString()+'　策略 '+x.strategy+'　容量 '+x.c+'　最小容量 '+x.best+'　直接测量 '+Object.keys(x.a).length+'/'+x.flows.length+'　未知流 RMSE '+(x.U.length?fmt(x.rmse)+' B':'无未知流')+'</p>'+table(['流','实际路径','测量点','接收参考 B','测量或估计 B','状态'],x.flows.map((f,i)=>{const j=x.U.indexOf(i);return [f.id,f.path.join(' → '),x.a[i]?'s'+x.a[i]:'—',x.truth[i],fmt(j<0?x.known[i]:x.est[j]),j<0?'measured':x.unique[j]?'inferred':'unidentifiable']})))
}
fetch('/api/p4/shared').then(v=>v.json()).then(async data=>{
 for(const run of data.runs)$('sharedRun').add(new Option(run,run))
 if(data.runs.length)await showShared();else put('sharedData','暂无共享实验记录')
}).catch(()=>put('sharedData','共享实验记录暂不可用'))
$('sharedRun').onchange=showShared
load()

