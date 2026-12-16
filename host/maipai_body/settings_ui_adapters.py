# ruff: noqa: E501
# Placement: host dashboard (bot-side adapters over the shared settings engine)
"""Small bot-side adapters over the shared settings page engine (``maipai_bot_host.settings_ui``), where the engine has no hook. Each one is a commons gap: when commons grows the hook, delete the adapter.

1. ``STATE`` and ``HOOKS.boot``: the host's own state (version, address, robot) is read once at start; the engine has no place for it.
2. ``brainGo``: Reachy sends a person to the AI page; the shared one opens the brain wizard. (The ``brain`` row has the same gap: settings_ui_p_ai.py replaces it with its own ``ai`` row.)
3. ``score``: the search also reads the label in the dashboard language (the engine reads only the English label).
"""

from __future__ import annotations

JS = r"""
/* ---- adapters over the shared engine (settings_ui_adapters.py) ---- */
let STATE={host_address:'',host_version:'',language:LANG,robot:{id:'',name:'',body:'',connected:false}};
HOOKS.boot=async()=>{const r=await api('/api/reachy-mini/settings');if(r.ok)STATE=Object.assign(STATE,r.d);else toast(r.d.error||T('net_error'),'bad')};
function brainGo(){nav('ai','')}
function score(e,q){const l=T(e.label).toLowerCase(),w=(l+' '+e.label.toLowerCase()+' '+(e.words||'')+' '+(PATHS[e.at||e.page]||[]).join(' ')).toLowerCase();let s=0;for(const t of q.split(/\s+/).filter(Boolean)){if(l.startsWith(t))s+=4;else if(l.includes(t))s+=3;else if(w.split(/[\s,]+/).some(x=>x.startsWith(t)))s+=2;else if(w.includes(t))s+=1;else return 0}return s}
"""
