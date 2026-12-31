# ruff: noqa: E501
"""The Voice page: what the robot hears with and speaks with, the list of voices, and the optional wake word maker on its own view (``#voice/wakeword``).

Listening and speaking engines are set on the AI page (a row here opens it); the rows are registry rows (``SET.push``) listed in ``FRONT.voice`` of the settings table. The voice list comes from ``GET /api/reachy-mini/voices`` (the built-in engine's installed voices plus the pinned
downloads, or a speech server's own list): a voice that is not installed has a Download button with a progress bar and Stop, and Play says a short sentence through
``POST /api/reachy-mini/voice/test``. The page does not pick a voice: the voice in use is the one the host's configuration names. The wake word maker records clips in the browser, sends them to the host
and installs the trained word; it shows only when the host package is switched on."""

from __future__ import annotations

CSS = ""  # the voice list styles are the shared Voice frame's (commons settings_ui/p_voice.py)

JS = r"""
/* ---- Voice (settings_ui_p_voice.py) ---- */
/* the rows of the Voice page and of its search hits: FRONT.voice (settings_table.py) lists them; the listening and speaking engines read the brain the AI page reads (XLOAD.b) */
const vEng=k=>!k||!k.brain?'':k.brain.mode==='home'?T('MaiPai Home'):k.brain.mode?'Pollen\u2019s app':T(k.brain.label);
SET.push({id:'voice',page:'voice',label:'Voice',words:'voice speech speak talk listen hearing engine speaking listening stt tts',row:c=>vrow(T('Voice'),'vol','',()=>nav('voice',''))});
SET.push({id:'listening',page:'voice',label:'Listening engine',words:'listening hearing speech to text stt',x:['kit'],row:c=>vrow(T('Listening engine'),'mic',vEng(c.x.kit),()=>nav('ai',''),T('Not set'))});
SET.push({id:'speaking',page:'voice',label:'Speaking engine',words:'speaking voice text to speech tts speaker',x:['kit'],row:c=>vrow(T('Speaking engine'),'vol',vEng(c.x.kit),()=>nav('ai',''),T('Not set'))});
SET.push({id:'wakeword',page:'voice',label:'Wake word',words:'wake word phrase hey reachy name call listen',x:['kit'],row:c=>vrow(T('Wake word'),'mic',c.x.kit&&c.x.kit.brain&&c.x.kit.brain.mode?'Hey Reachy':(c.x.kit&&c.x.kit.brain?T(c.x.kit.brain.label):''),()=>nav('voice',''),T('Not set'))});
/* the page is the kit's card: what listens, what speaks and where the wake word comes from in the robot's real mode. The voice list and the wake word maker below belong to the Mini AI host (not available yet) and are not reached from here. */
PAGE2.voice=async v=>{const f=FRONT.voice;add(v,...lt(T(f.title),T(f.help)));await kitCard(v,'voice');const r=await api('/api/home'),k=r.ok&&r.d&&r.d.brain;if(k&&k.card)add(v,grp(null,rowEl({label:T('Wake word'),icon:'mic'})),h('p',{class:'sub'},T(k.card.wake)))};
/* the wake word maker is the shared one (commons settings_ui/p_voice.py), for the Mini AI host when it is available */
DETAIL['voice/wakeword']=wakeMakerView('voice');
"""
