# ruff: noqa: E501
# Placement: host dashboard (the AI page: what this robot adds to the shared AI page)
"""The AI page's own part. The page itself (the paths, the Mini AI panel, the updates) is the shared ``aipaths`` module of ``maipai_bot_host.settings_ui``.

This module adds what is this robot's: under the shared page a group "More settings" with the rows of ``FRONT.ai`` (interpreter, language coach, web search; each row is
registered by its shared module), and three search-only entries for switches that sit inside the Mini AI panel (smarter understanding, chats kept for review, chat memory),
so a search finds the page they live on. It also registers the one ``ai`` row (the page's own row on Home and in search): the shared ``brain`` row opens the brain wizard, where this robot
sends a person to the AI page, so that row and the shared ``speech`` row (it opens ``ai/speech``, a page this robot does not have) are dropped. Load it after the shared modules: it wraps ``PAGE2.ai``."""

from __future__ import annotations

JS = r"""
/* ---- AI, this robot's part (settings_ui_p_ai.py) ---- */
/* what the robot really runs: the kit's mode (Stock, MaiPai Agent, MaiPai Home) and what it does, from /api/home; never the Local host's own brain config */
XLOAD.kit=()=>api('/api/home');
/* one plain card for the Voice and AI pages: the mode, then the line of the part asked for (voice, wake, ai); the words come from the host (MODE_CARDS), so a page never describes the Mini AI host */
const kitCard=async(v,part,title)=>{const r=await api('/api/home'),k=r.ok&&r.d&&r.d.brain;
 if(!k){add(v,h('p',{class:'empty2'},T('Open this page on the computer next to the robot to see how it answers.')));return}
 if(!k.card){add(v,grp(null,rowEl({label:T('Robot not reachable'),icon:'brain'})),h('p',{class:'sub'},T((r.d&&r.d.help)||'Check that the robot is on the network and powered, then reload.')));return}
 add(v,grp(null,rowEl({label:T(title||'Now running')+': '+T(k.label),icon:'brain'})),h('p',{class:'sub'},T(k.card[part])))};
BRAIN_NOW=async()=>{const r=await api('/api/home'),k=r.ok&&r.d&&r.d.brain;if(!k)return null;const m=({stock:'stock',home:'home'})[k.mode]||'';return {path:m,label:k.mode?T('Now running')+': '+T(k.label):T(k.label)}};
/* rows that need the Mini AI host (not available yet) or that the shared AI page adds: not shown to a robot running the agent, not found by search */
for(const id of ['brain','speech','model','interpreter','coach','websearch','keeprunning']){const i=SET.findIndex(e=>e.id===id);if(i>=0)SET.splice(i,1)}
SET.push({id:'ai',page:'ai',label:'AI',words:'ai brain model llm home hub maipai think route stock spark pollen',x:['kit'],row:c=>{const k=c.x.kit;return vrow(T('AI'),'brain',k&&k.brain?T(k.brain.label):'',()=>nav('ai',''),T('Not set'))}});
/* the shared AI page (the paths, the Mini AI panel, the updates block): a server with no robot kit (the Mini AI host) keeps it as it is */
const sharedAiPage=PAGE2.ai;
PAGE2.ai=async v=>{const r=await api('/api/home'),k=r.ok&&r.d&&r.d.brain;if(!k){await sharedAiPage(v);return}add(v,...lt(T(FRONT.ai.title),T(FRONT.ai.help)));await kitCard(v,'ai')};
"""
