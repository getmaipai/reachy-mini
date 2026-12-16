# ruff: noqa: E501
"""The Voice page: what the robot hears with and speaks with, the list of voices, and the optional wake word maker on its own view (``#voice/wakeword``).

Listening and speaking engines are set on the AI page (a row here opens it); the rows are registry rows (``SET.push``) listed in ``FRONT.voice`` of the settings table. The voice list comes from ``GET /api/reachy-mini/voices`` (the built-in engine's installed voices plus the pinned
downloads, or a speech server's own list): a voice that is not installed has a Download button with a progress bar and Stop, and Play says a short sentence through
``POST /api/reachy-mini/voice/test``. The page does not pick a voice: the voice in use is the one the host's configuration names. The wake word maker records clips in the browser, sends them to the host
and installs the trained word; it shows only when the host package is switched on."""

from __future__ import annotations

CSS = r"""
.vp{margin:0 0 20px;display:flex;flex-direction:column;gap:12px}
.vp .vph{display:flex;gap:12px;align-items:center;justify-content:space-between;flex-wrap:wrap}.vp h2{margin:0;font:700 18px/1.3 var(--font)}
.vp .vpg{display:grid;grid-template-columns:repeat(auto-fit,minmax(320px,1fr));gap:10px}
.vpr{display:grid;grid-template-columns:minmax(0,1fr);gap:10px;align-content:space-between;align-items:center;padding:12px 14px;border-radius:14px;background:var(--grp)}
.vpr.sel{box-shadow:0 0 0 3px var(--ac) inset;background:color-mix(in srgb,var(--ac) 12%,var(--grp))}
.vpr .vpl1{display:flex;gap:12px;align-items:flex-start;min-width:0}
.vpr .vpt{display:flex;flex-direction:column;gap:3px;min-width:0}.vpr .vpt b{font:600 16px/1.25 var(--font);display:flex;gap:6px;align-items:center}.vpr .vpc{color:var(--ok)}
.vpr .vpd,.vpr .vpm{color:var(--mut);font-size:13px;line-height:1.35;overflow-wrap:anywhere}
.vpr .vpt i{align-self:flex-start;font:600 12px/1 var(--font);font-style:normal;padding:4px 9px;border-radius:99px;background:var(--ac);color:var(--on-ac)}
.vpr .vpb{display:flex;gap:8px;align-items:center}.vpr .btn{min-height:40px;padding:0 14px}.vpr .brprog{grid-column:1/-1}.vpr .brprog .wzres{margin:0;text-align:left}
.vp .vpn:empty{display:none}.vp audio{width:100%;max-width:420px}
.a2 .col:has(.vp){max-width:1240px}
@media(max-width:560px){.vp .vpg{grid-template-columns:1fr}}
"""

JS = r"""
/* ---- Voice (settings_ui_p_voice.py) ---- */
/* the list of voices: what is installed, a download for the rest, and a sentence to play */
async function voiceBlock(){
 const sec=h('section',{class:'vp','aria-label':T('Voice')}),note=h('p',{class:'sub vpn',role:'status','aria-live':'polite'}),state={d:null,audio:null,started:false};
 const say=(m,bad)=>{note.textContent=m||'';note.className='sub vpn'+(bad?' bad':'');if(state.audio){state.audio.remove();state.audio=null}};
 const play=async(btn,voiceId)=>{const old=btn.textContent;btn.disabled=true;btn.textContent=T('Playing...');say('');let wait=0;
  const r=await api('/api/reachy-mini/voice/test',{voice:voiceId}),d=r.d||{};
  if(r.ok){wait=(d.seconds||3)*1000}
  else{say(T(d.error||'net_error'),true);const pv=d.preview;if(pv&&pv.wav_b64){say(T('The robot is not connected. Connect it, then try again.')+' '+T('Here is a preview in this browser instead.'),true);state.audio=h('audio',{controls:true,src:'data:audio/wav;base64,'+pv.wav_b64,'aria-label':T('Test voice')});note.after(state.audio);try{await state.audio.play()}catch(e){}}}
  setTimeout(()=>{btn.disabled=false;btn.textContent=old},wait)};
 const draw=()=>{const d=state.d;if(!sec.isConnected&&sec.dataset.drawn)return;sec.dataset.drawn='1';
  const dl=d.download||{},busy=dl.state==='downloading'||dl.state==='unpacking';
  const def=d.kind==='server'?'':d.default,rows=d.voices||[];
  const row=x=>{const sel=x.installed&&x.id===def,mine=busy&&dl.voice===x.id;
   const meta=[x.size_bytes?brwSize(x.size_bytes):'',x.license||''].filter(Boolean).join(' \u00b7 ');
   const text=h('span',{class:'vpt'},h('b',{},x.installed?[h('span',{class:'vpc','aria-label':T('Installed'),title:T('Installed')},'\u2713'),' ',x.name]:x.name),
    x.description?h('span',{class:'vpd'},x.description):null,meta?h('span',{class:'vpm'},meta):null,sel?h('i',{},T('In use')):null);
   const acts=h('span',{class:'vpb'});
   if(x.installed){const b=h('button',{type:'button',class:'btn vpplay','aria-label':T('Play')+': '+x.name,onclick:()=>play(b,x.id)},T('Play'));acts.append(b)}
   else if(!mine){const b=h('button',{type:'button',class:'btn vpdl','data-voice':x.id,disabled:busy,onclick:async()=>{b.disabled=true;say('');const r=await api('/api/reachy-mini/voices/download',{id:x.id});if(!r.ok||(r.d&&r.d.ok===false)){say(T((r.d&&r.d.error)||'net_error'),true);b.disabled=false;return}state.started=true;poll()}},T('Download {size}').replace('{size}',brwSize(x.size_bytes||0)));acts.append(b)}
   const prog=mine?h('div',{class:'brprog'},h('p',{class:'wzres',role:'status','data-state':'busy'},T(dl.message)+' '+(dl.percent||0)+'%'),h('div',{class:'upbar',role:'progressbar','aria-label':T('Download'),'aria-valuemin':0,'aria-valuemax':100,'aria-valuenow':dl.percent||0},h('i',{style:'width:'+(dl.percent||0)+'%'})),h('button',{type:'button',class:'btn brcancel vpstop',onclick:async()=>{await api('/api/reachy-mini/voices/stop',{})}},T('Stop'))):null;
   return h('div',{class:'vpr'+(sel?' sel':''),'data-voice':x.id},h('div',{class:'vpl1'},text),acts,prog)};
  const test=h('button',{type:'button',class:'btn pri vptest',onclick:()=>play(test,def)},T('Test voice'));
  sec.replaceChildren(...(rows.length?[h('div',{class:'vph'},h('h2',{},T('Choose a voice')),test),h('div',{class:'vpg'},...rows.map(row))]:[h('div',{class:'rows'},rowEl({label:T('Voice'),icon:'mic',help:d.kind==='none'?T('This computer has no speech set up to add voices to. Install MaiPai Mini AI first, then add a voice.'):T('Your speech engine has one voice. Voices appear here when it offers more.'),control:[test]}))]),
   note);
  if(!busy&&state.started&&dl.state&&dl.state!=='idle'){say(T(dl.message),dl.state==='failed')}};
 const poll=async()=>{const r=await api('/api/reachy-mini/voices');if(!r.ok)return;state.d=r.d;draw();const s=(r.d.download||{}).state;if(s==='downloading'||s==='unpacking')setTimeout(poll,800);else if(state.started&&s==='ready'){state.started=false}};
 const first=await api('/api/reachy-mini/voices');if(!first.ok)return null;state.d=first.d;draw();const s0=(first.d.download||{}).state;if(s0==='downloading'||s0==='unpacking')setTimeout(poll,800);return sec}
/* the rows of the Voice page and of its search hits: FRONT.voice (settings_table.py) lists them; the listening and speaking engines read the brain the AI page reads (XLOAD.b) */
Object.assign(DEPS,{wakepkg:['Needs the wake word package switched on.','How to turn it on']});
XLOAD.ww=()=>api('/api/reachy-mini/wakeword');
const vEng=k=>!k||!k.brain?'':k.brain.mode==='home'?T('MaiPai Home'):k.brain.mode?'Pollen\u2019s app':T(k.brain.label);
SET.push({id:'voice',page:'voice',label:'Voice',words:'voice speech speak talk listen hearing engine speaking listening stt tts',row:c=>vrow(T('Voice'),'vol','',()=>nav('voice',''))});
SET.push({id:'listening',page:'voice',label:'Listening engine',words:'listening hearing speech to text stt',x:['kit'],row:c=>vrow(T('Listening engine'),'mic',vEng(c.x.kit),()=>nav('ai',''),T('Not set'))});
SET.push({id:'speaking',page:'voice',label:'Speaking engine',words:'speaking voice text to speech tts speaker',x:['kit'],row:c=>vrow(T('Speaking engine'),'vol',vEng(c.x.kit),()=>nav('ai',''),T('Not set'))});
SET.push({id:'wakeword',page:'voice',label:'Wake word',words:'wake word phrase hey reachy name call listen',x:['kit'],row:c=>vrow(T('Wake word'),'mic',c.x.kit&&c.x.kit.brain&&c.x.kit.brain.mode?'Hey Reachy':(c.x.kit&&c.x.kit.brain?T(c.x.kit.brain.label):''),()=>nav('voice',''),T('Not set'))});
/* the page is the kit's card: what listens, what speaks and where the wake word comes from in the robot's real mode. The voice list and the wake word maker below belong to MaiPai Local (not available yet) and are not reached from here. */
PAGE2.voice=async v=>{const f=FRONT.voice;add(v,...lt(T(f.title),T(f.help)));await kitCard(v,'voice');const r=await api('/api/home'),k=r.ok&&r.d&&r.d.brain;if(k&&k.card)add(v,grp(null,rowEl({label:T('Wake word'),icon:'mic'})),h('p',{class:'sub'},T(k.card.wake)))};
/* the wake word maker (only when the host package is on) */
DETAIL['voice/wakeword']=async v=>{add(v,...detailHead(T('Wake word'),'voice'));
 const first=await api('/api/reachy-mini/wakeword');
 if(!first.ok){add(v,h('p',{class:'empty2'},(first.d&&first.d.error)||T('net_error')));return}
 if(!first.d.enabled){add(v,grp(null,lockedRow(pkgLock('wakepkg','wake_word_maker',T('Make your own wake word')))));return}
 const fmt=(k,o)=>T(k).replace(/\{(\w)\}/g,(m,x)=>o[x]);
 const name=h('input',{class:'tx',type:'text',value:'',maxlength:32,'aria-label':T('ww.name'),placeholder:T('ww.name')});
 const info=h('p',{class:'sub',role:'status','aria-live':'polite'}),out=h('p',{class:'sub'});
 const w=()=>name.value.trim().toLowerCase();
 const draw=async()=>{const word=w(),r=word?await api('/api/reachy-mini/wakeword/'+encodeURIComponent(word)):first;const d=r.ok?r.d:first.d;const k=d.counts||{positive:0,negative:0};
  info.textContent=fmt('ww.counts',{w:k.positive,o:k.negative,n:d.need});const s=d.status||{};out.textContent=(s.message||'')+(d.installed?' '+fmt('ww.installed',{w:d.installed.word}):'')};
 async function record(kind){
  if(!(navigator.mediaDevices&&navigator.mediaDevices.getUserMedia)){toast(T('ww.no_mic'),'bad');return}
  if(!w()){toast(T('ww.name'),'bad');return}
  info.textContent=T('ww.recording');toast(T('ww.recording'));
  let stream;try{stream=await navigator.mediaDevices.getUserMedia({audio:true})}catch(e){toast(T('ww.no_mic'),'bad');return}
  const ctx=new (window.AudioContext||window.webkitAudioContext)(),src=ctx.createMediaStreamSource(stream),proc=ctx.createScriptProcessor(4096,1,1),chunks=[];
  proc.onaudioprocess=e=>chunks.push(new Float32Array(e.inputBuffer.getChannelData(0)));src.connect(proc);proc.connect(ctx.destination);
  await new Promise(r=>setTimeout(r,1100));proc.disconnect();src.disconnect();stream.getTracks().forEach(t=>t.stop());const rate=ctx.sampleRate;ctx.close();
  const all=new Float32Array(chunks.reduce((n,c)=>n+c.length,0));let o=0;for(const c of chunks){all.set(c,o);o+=c.length}
  const n=16000,pcm=new Int16Array(n);for(let i=0;i<n;i++){const x=all[Math.min(all.length-1,Math.floor(i*rate/16000))]||0;pcm[i]=Math.max(-1,Math.min(1,x))*32767}
  const buf=new ArrayBuffer(44+pcm.length*2),dv=new DataView(buf),W=(a,s)=>{for(let i=0;i<s.length;i++)dv.setUint8(a+i,s.charCodeAt(i))};
  W(0,'RIFF');dv.setUint32(4,36+pcm.length*2,true);W(8,'WAVEfmt ');dv.setUint32(16,16,true);dv.setUint16(20,1,true);dv.setUint16(22,1,true);dv.setUint32(24,16000,true);dv.setUint32(28,32000,true);dv.setUint16(32,2,true);dv.setUint16(34,16,true);W(36,'data');dv.setUint32(40,pcm.length*2,true);
  new Int16Array(buf,44).set(pcm);let bin='';const bytes=new Uint8Array(buf);for(let i=0;i<bytes.length;i+=0x8000)bin+=String.fromCharCode(...bytes.subarray(i,i+0x8000));
  const r=await api('/api/reachy-mini/wakeword/clip',{word:w(),kind,wav_b64:btoa(bin)});if(!r.ok)toast(r.d.error||T('ww.error'),'bad');else toast(T('Saved'));await draw()}
 const post=async a=>{const r=await api('/api/reachy-mini/wakeword/'+a,{word:w()});if(!r.ok)toast(r.d.error||T('ww.error'),'bad');else toast(T('Saved'));await draw();return r};
 const poll=async()=>{await draw();const r=await api('/api/reachy-mini/wakeword/'+encodeURIComponent(w()));if(r.ok&&r.d.status&&r.d.status.state==='running')setTimeout(poll,1500)};
 add(v,grp(null,rowEl({label:T('Wake word'),icon:'mic',control:name}),
   rowEl({label:T('ww.rec_word'),icon:'mic',go:()=>record('positive')}),
   rowEl({label:T('ww.rec_other'),icon:'talk',go:()=>record('negative')}),
   rowEl({label:T('ww.train'),icon:'gear',go:async()=>{await post('train');poll()}}),
   rowEl({label:T('ww.install'),icon:'check',go:()=>post('install')})),
  info,out,moreFold(rowEl({label:T('ww.clear'),go:()=>post('clear')}),h('p',{class:'rh'},T('ww.help'))));
 await draw()};
"""
