/* Shared helpers: DOM, prefs, REST client (sends the chosen LLM in headers), nav + model setup modal. */
const $=(s,r=document)=>r.querySelector(s),$$=(s,r=document)=>[...r.querySelectorAll(s)];
const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const sleep=ms=>new Promise(r=>setTimeout(r,ms));
const S={get:(k,d)=>{try{const v=JSON.parse(localStorage.getItem('rh_'+k));return v??d}catch{return d}},set:(k,v)=>{try{localStorage.setItem('rh_'+k,JSON.stringify(v))}catch{}}};
/* LLM choice lives in sessionStorage: it disappears when the tab is closed */
const LLM={get:()=>{try{return JSON.parse(sessionStorage.getItem('rh_llm'))}catch{return null}},set:c=>sessionStorage.setItem('rh_llm',JSON.stringify(c))};
function toast(t){let e=$('#toast');if(!e){e=document.createElement('div');e.id='toast';document.body.append(e)}e.textContent=t;e.classList.add('show');clearTimeout(e._t);e._t=setTimeout(()=>e.classList.remove('show'),2800)}

function llmHeaders(c=LLM.get()){
  c=c||{provider:'groq'};const h={'X-LLM-Provider':c.provider||'groq'};
  if(c.model)h['X-LLM-Model']=c.model;if(c.key)h['X-LLM-Key']=c.key;if(c.baseUrl)h['X-LLM-Base-URL']=c.baseUrl;return h;
}
async function api(path,opts={}){
  const r=await fetch('/api'+path,{...opts,headers:{...llmHeaders(),...(opts.headers||{})}}),j=await r.json().catch(()=>({}));
  if(!r.ok)throw new Error(typeof j.detail==='string'?j.detail:(j.detail?.[0]?.msg||'Request failed ('+r.status+')'));
  return j;
}
const post=(p,body)=>api(p,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});
const ask=(question,top_k)=>post('/ask',{question,top_k});

function mountChrome(active){
  const el=document.createElement('header');el.className='nav';
  el.innerHTML=`<a class="brand" href="/index.html"><span class="logo"><b></b><b></b><b></b></span>redhill<em>.ask</em></a>
  <nav class="tabs"><i class="ind"></i><a class="tab ${active==='assistant'?'on':''}" href="/index.html">Assistant</a><a class="tab ${active==='tests'?'on':''}" href="/tests.html">Test lab</a></nav>
  <button class="btn soft" id="cfgBtn">⚙ Model</button>`;
  $('#chrome').append(el);
  const on=$('.tab.on'),ind=$('.ind');const place=t=>{ind.style.width=t.offsetWidth+'px';ind.style.transform=`translateX(${t.offsetLeft}px)`};
  requestAnimationFrame(()=>place(on));$$('.tab').forEach(t=>{t.onmouseenter=()=>place(t);t.onmouseleave=()=>place(on)});
  $$('.tab').forEach(t=>t.addEventListener('click',e=>{e.preventDefault();document.body.classList.add('leaving');setTimeout(()=>location.href=t.href,260)}));

  const m=document.createElement('div');m.className='modal';m.id='cfg';
  m.innerHTML=`<div class="mb"></div><div class="mp wide"><h3>Choose your AI model</h3>
  <p class="hint">Stored in this tab only (sessionStorage). It is forgotten when the tab closes.</p>
  <div class="provs" id="provs"></div>
  <label id="urlL" hidden>Base URL<input id="urlIn" placeholder="http://localhost:11434/v1"></label>
  <label>API key<input id="keyIn" type="password" autocomplete="off"></label><p class="hint" id="keyNote"></p>
  <label id="modL">Model<select id="modSel"></select></label>
  <label id="cmL" hidden>Model name<input id="cmIn" placeholder="e.g. gpt-4o-2024-08-06"></label>
  <label>Chunks retrieved (top-k): <b id="kv"></b><input id="kK" type="range" min="2" max="8"></label>
  <div class="row"><button class="btn" id="testBtn">Test connection</button><button class="btn dark" id="cfgSave">Save &amp; start</button></div>
  <p class="hint" id="testOut"></p></div>`;
  document.body.append(m);

  let cat=null,cur={provider:'groq',model:'',key:'',baseUrl:''};
  const P=()=>cat.providers.find(p=>p.id===cur.provider);
  const label=()=>{const c=LLM.get();$('#cfgBtn').textContent=c?`⚙ ${(cat?.providers.find(p=>p.id===c.provider)?.label)||c.provider} · ${c.model||'default'}`:'⚙ Model'};
  function paint(){
    const p=P(),isC=p.id==='custom',isG=p.id==='groq';
    const models=isG?[...new Set([cat.default.model,...p.models])]:p.models;
    $('#provs').innerHTML=cat.providers.map(x=>`<button class="prov ${x.id===cur.provider?'on':''}" data-p="${x.id}">${esc(x.label)}</button>`).join('');
    $('#urlL').hidden=!isC;$('#modL').hidden=isC;
    const own=!isC&&cur.model&&!models.includes(cur.model);
    $('#modSel').innerHTML=models.map(x=>`<option>${esc(x)}</option>`).join('')+'<option value="__custom">Custom model…</option>';
    $('#modSel').value=own?'__custom':(cur.model||models[0]||'__custom');
    if(!isC&&!own&&!cur.model&&models[0])cur.model=models[0];
    $('#cmL').hidden=!(isC||$('#modSel').value==='__custom');
    $('#cmIn').value=(isC||own)?cur.model:'';$('#keyIn').value=cur.key;$('#urlIn').value=cur.baseUrl;
    $('#keyIn').placeholder=isG?'Empty = use the default key from the server .env':isC?'Optional (not needed for local models)':`Paste your ${p.label} API key`;
    $('#keyNote').innerHTML=isG&&!cur.key?(cat.default.key_configured?'✓ Default Groq key from the server is loaded and ready':'⚠ No default key in .env, paste one above'):'';
    $('#kK').value=S.get('k',5);$('#kv').textContent=S.get('k',5);
  }
  $('#provs').onclick=e=>{const b=e.target.closest('[data-p]');if(!b)return;cur={provider:b.dataset.p,model:b.dataset.p==='groq'?cat.default.model:'',key:'',baseUrl:''};$('#testOut').textContent='';paint()};
  $('#modSel').onchange=e=>{if(e.target.value==='__custom'){cur.model=$('#cmIn').value;$('#cmL').hidden=false}else{cur.model=e.target.value;$('#cmL').hidden=true}};
  $('#cmIn').oninput=e=>cur.model=e.target.value.trim();
  $('#keyIn').oninput=e=>cur.key=e.target.value.trim();
  $('#urlIn').oninput=e=>cur.baseUrl=e.target.value.trim();
  $('#kK').oninput=()=>$('#kv').textContent=$('#kK').value;
  $('#testBtn').onclick=async()=>{
    $('#testOut').textContent='Testing…';
    try{const r=await api('/llm/test',{method:'POST',headers:llmHeaders(cur)});$('#testOut').innerHTML='✓ Connected. Model replied: <b>'+esc(r.reply)+'</b>'}
    catch(e){$('#testOut').textContent='✗ '+e.message}
  };
  $('#cfgSave').onclick=()=>{
    if(P().id==='custom'&&(!cur.baseUrl||!cur.model))return toast('Custom needs a Base URL and a model name');
    if(!['groq','custom'].includes(cur.provider)&&!cur.key)return toast('Paste your API key');
    if(!cur.model)return toast('Choose a model');
    LLM.set(cur);S.set('k',+$('#kK').value);label();m.classList.remove('show');toast('Using '+P().label+' · '+cur.model);
  };
  $('#cfgBtn').onclick=()=>{cur={...(LLM.get()||cur)};paint();m.classList.add('show')};
  $('.mb',m).onclick=()=>{if(LLM.get())m.classList.remove('show')};   /* first run: must pick a model */

  api('/providers').then(c=>{
    cat=c;cur=LLM.get()||{provider:'groq',model:c.default.model,key:'',baseUrl:''};label();
    if(!LLM.get()){paint();m.classList.add('show')}          /* ask on startup */
  }).catch(()=>toast('Server not reachable'));
}