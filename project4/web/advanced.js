(() => {
const el=id=>document.getElementById(id)
const num=x=>x==null?'—':typeof x==='number'?Number(x.toFixed(4)):x
const pct=x=>x==null?'—':num(x*100)+'%'
const esc=x=>String(x).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;')
const path=a=>a.map(v=>'s'+v).join(' → ')||'无备用路径'
function table(head,rows){
 return '<div style="overflow:auto;max-height:420px"><table><thead><tr>'+head.split(' ').map(s=>'<th>'+esc(s)+'</th>').join('')+'</tr></thead><tbody>'+rows.map(row=>'<tr>'+row.map(x=>'<td>'+esc(num(x))+'</td>').join('')+'</tr>').join('')+'</tbody></table></div>'
}
const titles={bounds:'逐流可行区间',compare:'异构容量与加权分配',recommend:'容量推荐',noise:'噪声与突发流量',dynamic:'动态回收与迁移',route:'高负载链路与备选路由'}
const labels={random:'随机',greedy:'贪心',short:'短路径',max:'最大流',rank:'可辨识性感知',estimated:'NNLS 估计加权',priority:'业务权重',oracle:'真值理想对照',full:'全量重算',incremental:'保留并补位',stable:'最大覆盖后最少迁移'}
let token=0
window.mountResearch=(data,record)=>{
 const box=el('advanced')
 const previous=box.querySelector('details')?.open
 const oldAction=box.querySelector('[data-action]:disabled')?.dataset.action
 const config=record?{record,c:data.c,alg:data.algorithm||'NNLS',seed:42}:data.config
 const n=data.flows.length
 token++
 box.innerHTML=`<details ${previous?'open':''}><summary style="cursor:pointer;color:#245a90;font-weight:bold">高级研究 · 可靠性、容量与动态测量</summary>
 <p>${record?'历史快照 · 变更分配时用参考字节模拟直接计数，不会发流':'离线场景'}　${n} 条流　C = ${config.c}　${esc(config.alg)}</p>
 <div style="display:flex;flex-wrap:wrap;gap:6px">${Object.entries(titles).map(([k,v])=>'<button data-action="'+k+'">'+v+'</button>').join('')}</div>
 <p id="researchHelp"></p>
 <div id="resConfig"><label>交换机资源 <select id="budgetMode"><option value="same">统一</option><option value="fixed">逐台设置</option><option value="free">总量减占用与预留</option></select></label>
 <div id="resTable" hidden>${data.nodes.map(v=>'<p>s'+v+'　总量 <input type="number" min="0" value="'+config.c+'"> <span>占用 <input type="number" min="0" value="0"> 预留 <input type="number" min="0" value="0"></span></p>').join('')}</div></div>
 <p id="opt"></p><button id="computeStudy" style="background:#2564a7;color:white;padding:8px 16px">运行分析</button> <button id="exportStudy" disabled>导出结果 JSON</button>
 <div id="studyResult" aria-live="polite"></div></details>`
 const read=id=>el(id).valueAsNumber
 let action,output
 const help={
 bounds:'按当前分配和非负约束求界。容差是每条链路允许的绝对误差，单位 B。区间不代表统计置信度。下轮模拟在最大覆盖下优先区间宽的流。',
 compare:'在相同可用容量下比较各策略。按流编号填写业务权重。估计加权仅使用链路观测，真值仅作理想对照。可用量不足时按 0 处理，超过流数的预算按流数截断。',
 recommend:'按统一容量从 0 到 N 逐点检验普通最大流分配，返回本场景首个达标值。误差按全流误差二范数 / 参考值二范数计算，不保证未来达标。空分配占用率记 0。',
 noise:'固定最大流测量点，改变观测并重复实验。History 用未扰动基线 NNLS 模拟上一周期。丢失模式至少保留一条链路。突发模式轮流将单流增加 20 倍扰动比例。偏差与时间错位是确定性模拟。',
 dynamic:'每 10 秒模拟到达、结束、每台缩容 1 和恢复。迁移包含直测状态变化。控制开销按新增与删除规则次数估算，不是实测报文数。',
 route:'按观测字节量定位最繁忙的有向链路，列出经过该链路的流和绕开该物理链路的候选路径。未校验备用带宽，不自动修改路由。'}
 el('budgetMode').onchange=()=>{
   const m=el('budgetMode').value
   el('resTable').hidden=m==='same'
   el('resTable').querySelectorAll('span').forEach(x=>x.hidden=m!=='free')
 }
 function select(k){
   action=k;token++
   box.querySelectorAll('[data-action]').forEach(b=>b.disabled=b.dataset.action===k)
   el('researchHelp').textContent=help[k]
   el('resConfig').hidden=!['compare','noise','dynamic'].includes(k)
   el('opt').innerHTML=({
     bounds:'容差 B <input id="epsilon" type="number" min="0" value="0">',
     compare:'业务权重 <textarea id="weights" style="width:95%">'+data.flows.map(()=>1).join(',')+'</textarea>',
     recommend:'最低可辨识率 % <input type="number" id="t1" value="95"> 最高全流 NRMSE % <input type="number" id="t2" value="5"> 占用上限 % <input type="number" id="t3" value="90">',
     noise:'<select id="noiseMode"><option value="gaussian">高斯</option><option value="bias">固定偏差</option><option value="loss">观测丢失</option><option value="outlier">离群</option><option value="skew">时间错位近似</option><option value="burst">突发</option></select> 重复 <input type="number" id="repeat" value="3" min="1" max="10"> λ <input id="lambda" type="number" value="0.1" step="0.1">'
   })[k]||''
   el('studyResult').replaceChildren()
   el('computeStudy').disabled=false
   el('exportStudy').disabled=true
 }
 box.querySelectorAll('[data-action]').forEach(b=>b.onclick=()=>select(b.dataset.action))
 select(oldAction||'bounds')
 function render(x){
   if(action==='bounds'){
     if(!x.rows.length)return '已全部直接测量。'
     const rows=x.rows.sort((a,b)=>(b.width??Infinity)-(a.width??Infinity))
     const widths=rows.map(z=>z.width).filter(v=>v!=null)
     return '<p>按区间宽度降序 · 平均宽度 '+(widths.length===rows.length?num(widths.reduce((a,b)=>a+b,0)/rows.length):'∞')+' B　'+(x.changed===false?'维持当前分配 ':'下轮建议测量 ')+Object.entries(x.next_plan).map(([i,v])=>'f'+(+i+1)+' → s'+v).join('、')+'</p>'+table('流 估计B 下界 上界 宽度 结构唯一',rows.map(z=>['f'+z.flow,z.est,z.lo,z.hi??'∞',z.width??'∞',z.unique?'是':'否']))
   }
   if(action==='compare')return '<p>可用容量 '+Object.entries(x.caps).map(([v,c])=>'s'+v+' = '+c).join(' · ')+'　MILP 最大覆盖 '+(x.milp??'未运行')+'</p>'+table('策略 测量数 流数覆盖 流量覆盖 可辨识率 全流NRMSE 最大占用',Object.entries(x.rows).map(([k,r])=>[labels[k],r.count,pct(r.count/n),pct(r.volume),pct(r.identified),pct(r.nrmse),pct(r.peak)]))
   if(action==='recommend')return x.c==null?'当前策略没有同时满足全部条件的容量。':table('推荐容量 可辨识率 全流NRMSE 最大占用',[[x.c,pct(x.identified),pct(x.nrmse),pct(x.peak)]])
   if(action==='noise')return table('扰动 算法 RMSE均值B 标准差B 最大值B 平均耗时ms',x.rows.map(([s,...rest])=>[pct(s),...rest]))
   if(action==='dynamic')return table('秒 事件 算法 活跃 直测 回收 新增 迁移 更新次数 耗时ms',x.rows.map(([t,e,k,...rest])=>[t,e,labels[k],...rest]))
   return '<p>'+path(x.edge)+' · '+x.load+' B</p>'+table('流 字节 来源 当前路径 备选路径',x.rows.map(([i,q,m,a,b])=>['f'+i,q,m?'直接':'推断',path(a),path(b)]))
 }
 el('computeStudy').onclick=async()=>{
   const id=++token
   const payload={...config,action}
   const mode=el('budgetMode').value
   if(!el('resConfig').hidden&&mode!=='same')payload.resources=Array.from(el('resTable').children,row=>Array.from(row.querySelectorAll('input'),(x,i)=>i&&mode==='fixed'?0:x.valueAsNumber))
   if(action==='bounds')payload.eps=read('epsilon')
   if(action==='compare')payload.weights=el('weights').value.trim().split(/[,，\s]+/).map(Number)
   if(action==='noise')Object.assign(payload,{mode:el('noiseMode').value,repeats:read('repeat'),lam:read('lambda')})
   if(action==='recommend')payload.targets=['t1','t2','t3'].map(k=>read(k)/100)
   el('computeStudy').disabled=true
   el('exportStudy').disabled=true
   el('studyResult').textContent='正在计算…'
   try{
     const res=await fetch('/api/p4/advanced',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(payload)})
     const value=await res.json()
     if(id!==token)return
     if(!res.ok)throw Error(value.error)
     output={payload,value}
     el('studyResult').innerHTML=render(value)
     el('exportStudy').disabled=false
   }catch(e){if(id===token)el('studyResult').textContent=e.message}
   finally{if(id===token)el('computeStudy').disabled=false}
 }
 el('exportStudy').onclick=()=>{
   const a=document.createElement('a')
   a.href=URL.createObjectURL(new Blob([JSON.stringify(output,null,2)]))
   a.download='study-'+action+'.json';a.click()
   setTimeout(()=>URL.revokeObjectURL(a.href),1000)
 }
}
})()
