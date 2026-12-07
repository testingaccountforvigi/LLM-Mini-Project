mountChrome('assistant');
let docs=[],history=[],busy=false;
const msgs=$('#msgs'),scr=$('#scr');
const QS=['How often is milk fat tested at the collection centre?','When are payments made to members?','A sample failed the adulteration test. What happens next?','Can a member take a feed loan and a cattle-purchase loan together?',"What is the federation's policy on exporting milk powder?",'What was the payment day last year?'];
$('#chips').innerHTML=QS.map(q=>`<button class="chip">${esc(q)}</button>`).join('');

function renderLib(){
  $('#docs').innerHTML=docs.map((d,i)=>`<div class="doc" style="--i:${i}"><span class="ext">${esc(d.name.split('.').pop())}</span><div><b title="${esc(d.name)}">${esc(d.name)}</b><small>${d.pages} pg${d.date?' · '+d.date:''}${d.status==='current'?' · <em class="cur">current</em>':d.status==='superseded'?' · <em class="old">superseded</em>':''}</small></div><button data-rm="${d.id}" aria-label="Remove">×</button></div>`).join('')||'<p class="empty">No documents yet.</p>';
  $('#stat').textContent=`${docs.length} docs · ${docs.reduce((a,d)=>a+d.chunks,0)} chunks`;
}
const load=async p=>{try{docs=await p;renderLib()}catch(e){toast(e.message)}};
load(api('/documents'));
$('#docs').onclick=e=>{const b=e.target.closest('[data-rm]');if(b)load(api('/documents/'+b.dataset.rm,{method:'DELETE'}))};
$('#sampleBtn').onclick=async()=>{await load(api('/documents/sample',{method:'POST'}));toast('Sample dairy documents loaded')};
const drop=$('#drop'),file=$('#file');drop.onclick=()=>file.click();
['dragover','dragenter'].forEach(ev=>drop.addEventListener(ev,e=>{e.preventDefault();drop.classList.add('over')}));
['dragleave','drop'].forEach(ev=>drop.addEventListener(ev,()=>drop.classList.remove('over')));
drop.addEventListener('drop',e=>{e.preventDefault();upload(e.dataTransfer.files)});file.onchange=()=>{upload(file.files);file.value=''};
async function upload(fs){
  if(!fs.length)return;const fd=new FormData();[...fs].forEach(f=>fd.append('files',f));toast('Uploading and indexing…');
  await load(api('/documents',{method:'POST',body:fd}));toast('Indexed');
}

const fmt=(t,n)=>esc(t).replace(/\*\*(.+?)\*\*/g,'<b>$1</b>').replace(/\[(\d+)\]/g,(m,d)=>`<button class="c ${+d>n||+d<1?'x':''}" data-n="${d}">${d}</button>`).replace(/\n/g,'<br>');
function showSources(i){
  $$('.m.a').forEach(m=>m.classList.toggle('sel',+m.dataset.i===i));
  const r=history[i]?.res;if(!r)return;$('#vstat').textContent=r.sources.length+' retrieved';
  $('#srcs').innerHTML=r.sources.map((s,j)=>`<div class="s ${r.citations.cited.includes(s.n)?'cited':''}" data-n="${s.n}" style="--i:${j}"><header><b>${s.n}</b>${esc(s.document)}</header><div class="meta">Page ${s.page}${s.section?' · '+esc(s.section):''}${s.date?' · '+s.date:''}${s.status==='current'?' · current':s.status==='superseded'?' · superseded':''}</div><p>${esc(s.text)}</p></div>`).join('')||'<p class="empty">Nothing relevant was retrieved.</p>';
}
async function send(q){
  q=q.trim();if(busy||q.length<3)return;busy=true;$('#hero').style.display='none';$('#q').value='';
  msgs.insertAdjacentHTML('beforeend',`<div class="m u">${esc(q)}</div><div class="m a typing" id="ty"><i></i><i></i><i></i></div>`);scr.scrollTop=1e9;
  try{
    const res=await ask(q,S.get('k',5));history.push({q,res});const i=history.length-1,c=res.citations;$('#ty').remove();
    const badge=res.declined?'<span class="badge warn">Not in documents — declined</span>':c.ok?`<span class="badge">✓ ${c.cited.length} citation${c.cited.length>1?'s':''} verified against retrieved chunks</span>`:`<span class="badge bad">⚠ ${c.invalid.length?'invalid citation ['+c.invalid.join('], [')+']':'no citation given'}</span>`;
    msgs.insertAdjacentHTML('beforeend',`<div class="m a ${res.declined?'no':''}" data-i="${i}">${fmt(res.answer.replace(/^NOT_IN_DOCUMENTS:\s*/i,''),res.sources.length)}<br>${badge}</div>`);showSources(i);
  }catch(e){$('#ty')?.remove();msgs.insertAdjacentHTML('beforeend',`<div class="m a no">${esc(e.message)}</div>`)}
  busy=false;scr.scrollTop=1e9;
}
$('#form').onsubmit=e=>{e.preventDefault();send($('#q').value)};
$('#chips').onclick=e=>{const c=e.target.closest('.chip');if(c)send(c.textContent)};
msgs.onclick=e=>{
  const m=e.target.closest('.m.a[data-i]');if(!m)return;showSources(+m.dataset.i);
  const c=e.target.closest('.c');if(c){const s=$(`.s[data-n="${c.dataset.n}"]`);if(s){s.scrollIntoView({block:'center'});s.classList.add('hl');setTimeout(()=>s.classList.remove('hl'),1600)}}
};
