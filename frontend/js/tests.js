mountChrome('tests');
const TYPES=['direct','multi-step','conditional','version','unanswerable'],CAUSES=['','Retrieval miss','Prompt problem','Model error','Other'];
let rows=S.get('rows',[]),running=false,stop=false;
const save=()=>S.set('rows',rows);

/* Automatic verdict + the reason behind it */
function verdict(r){
  const x=r.res;if(!x)return{v:'',why:''};
  if(r.type==='unanswerable')return x.declined?{v:'pass',why:'correctly declined'}:{v:'fail',why:'answered a question the documents cannot answer'};
  if(x.declined)return{v:'fail',why:'declined an answerable question (likely retrieval miss)'};
  if(x.bad.length)return{v:'fail',why:'invalid citation ['+x.bad.join(', ')+']'};
  if(!x.cited.length)return{v:'fail',why:'answer has no citation'};
  return{v:'pass',why:x.cited.length+' valid citation(s)'};
}
const auto=r=>verdict(r).v;

const opts=(a,v)=>a.map(x=>`<option ${x===v?'selected':''}>${x}</option>`).join('');
function rowHTML(r,i){
  const x=r.res,a=x?esc(x.text.replace(/^\W*NOT_IN_DOCUMENTS\W*/i,'')).replace(/\*\*(.+?)\*\*/g,'<b>$1</b>').replace(/\[(\d+)\]/g,'<b>[$1]</b>').replace(/\n/g,'<br>'):'<span class="hint">Not run yet</span>';
  return `<article class="row2 ${r.auto||''}" data-id="${r.id}" style="--i:${i%14}"><div class="rn">${i+1}</div>
  <div><span class="tag">${r.type}</span><select data-f="type">${opts(TYPES,r.type)}</select><textarea data-f="q" rows="2">${esc(r.q)}</textarea><input data-f="exp" placeholder="Expected behaviour" value="${esc(r.exp)}"></div>
  <div class="ra">${a}${x?`<div class="meta">${x.declined?'Declined':'Citations: '+(x.cited.join(', ')||'none')}${x.bad.length?' · <b>invalid '+x.bad.join(',')+'</b>':''}<br>${x.srcs.map((s,j)=>`[${j+1}] ${esc(s)}`).join('<br>')}</div>`:''}</div>
  <div><span class="badge ${r.auto==='pass'?'':r.auto?'bad':'warn'}">auto: ${r.auto||'—'}</span><div class="meta">${esc(verdict(r).why)}</div><select data-f="man" style="margin-top:8px">${opts(['Unreviewed','Correct','Wrong'],r.man)}</select><select data-f="cause">${opts(CAUSES,r.cause)}</select><input data-f="note" placeholder="Note" value="${esc(r.note)}"></div>
  <div class="rx"><button data-run title="Run">▶</button><button data-del title="Delete">×</button></div></article>`;
}
function render(){$('#list').innerHTML=rows.map(rowHTML).join('')||'<p class="empty">No questions yet. Click “Generate”, or add your own.</p>';stats()}
function stats(){
  const ran=rows.filter(r=>r.res),an=ran.filter(r=>r.type!=='unanswerable'),un=rows.filter(r=>r.type==='unanswerable'),unr=un.filter(r=>r.res);
  const cv=an.filter(r=>!r.res.declined&&r.res.ok).length,dc=unr.filter(r=>r.res.declined).length,rev=rows.filter(r=>r.man&&r.man!=='Unreviewed'),ok=rev.filter(r=>r.man==='Correct').length;
  const c=[['Questions',rows.length,'var(--lilac)'],['Run so far',ran.length+'/'+rows.length,'var(--sky)'],['Valid citations',an.length?cv+'/'+an.length:'—','var(--lime)'],['Correct declines',unr.length?dc+'/'+unr.length+' ('+Math.round(dc/unr.length*100)+'%)':'—','var(--butter)'],['Manually correct',rev.length?ok+'/'+rev.length:'—','var(--pink)']];
  $('#stats').innerHTML=c.map((s,i)=>`<div class="st" style="--i:${i};background:${s[2]}"><strong>${s[1]}</strong><span>${s[0]}</span></div>`).join('');
}
async function runRow(r){
  const el=$(`[data-id="${r.id}"]`);el?.classList.add('run');
  const o=await ask(r.q,S.get('k',5));
  r.res={text:o.answer,declined:o.declined,ok:o.citations.ok,bad:o.citations.invalid,cited:o.citations.cited,srcs:o.sources.map(h=>`${h.document}, p.${h.page}${h.section?' · '+h.section:''}`)};
  r.auto=auto(r);save();
  const i=rows.indexOf(r);el.outerHTML=rowHTML(r,i);stats();
}
$('#runAll').onclick=async()=>{
  if(running){stop=true;return}
  if(!rows.length)return toast('Generate or add questions first');
  running=true;stop=false;$('#runAll').textContent='■ Stop';let n=0;
  try{for(const r of rows){if(stop)break;await runRow(r);n++;$('#pg').style.width=n/rows.length*100+'%';$('#pt').textContent=n+' / '+rows.length;await sleep(500)}toast('Run finished')}
  catch(e){toast(e.message);$(`.row2.run`)?.classList.remove('run')}
  running=false;$('#runAll').textContent='▶ Run all';
};
$('#list').addEventListener('click',async e=>{
  const el=e.target.closest('.row2');if(!el)return;const r=rows.find(x=>x.id==el.dataset.id);
  if(e.target.closest('[data-del]')){rows=rows.filter(x=>x!==r);save();render()}
  if(e.target.closest('[data-run]')){try{await runRow(r)}catch(er){toast(er.message);el.classList.remove('run')}}
});
$('#list').addEventListener('change',e=>{
  const f=e.target.dataset.f;if(!f)return;const el=e.target.closest('.row2'),r=rows.find(x=>x.id==el.dataset.id);
  r[f]=e.target.value;save();if(f==='type'){r.auto=auto(r);el.outerHTML=rowHTML(r,rows.indexOf(r))}stats();
});
$('#add').onclick=()=>{rows.push({id:Date.now(),type:'direct',q:'',exp:'',man:'Unreviewed',cause:'',note:''});save();render();$('#list').lastElementChild?.scrollIntoView({block:'center'})};
$('#clear').onclick=()=>{if(confirm('Delete all questions?')){rows=[];save();render()}};
$('#csv').onclick=()=>{
  const q=v=>'"'+String(v??'').replace(/"/g,'""')+'"',h=['#','Type','Question','Expected','Answer','Declined','Citations valid','Auto verdict','Auto reason','Manual verdict','Failure cause','Note','Sources'];
  const body=rows.map((r,i)=>[i+1,r.type,r.q,r.exp,r.res?.text||'',r.res?String(r.res.declined):'',r.res?String(r.res.ok):'',r.auto,verdict(r).why,r.man,r.cause,r.note,(r.res?.srcs||[]).join(' | ')].map(q).join(','));
  const a=document.createElement('a');a.href=URL.createObjectURL(new Blob(['\ufeff'+[h.map(q).join(','),...body].join('\n')],{type:'text/csv'}));a.download='redhill_test_sheet.csv';a.click();
};
$('#gen').onclick=async()=>{
  if(rows.length&&!confirm('Replace the current question list?'))return;
  const btn=$('#gen');btn.disabled=true;btn.textContent='Generating…';
  try{
    const qs=await api('/tests/generate',{method:'POST'});
    rows=qs.map((x,i)=>({id:Date.now()+i,type:TYPES.includes(x.type)?x.type:'direct',q:x.q,exp:x.expected||'',man:'Unreviewed',cause:'',note:''}));
    save();render();toast(rows.length+' questions generated');
  }catch(e){toast(e.message)}
  btn.disabled=false;btn.textContent='✨ Generate 30 + 10 questions';
};
render();