# ruff: noqa: E501
# Placement: host dashboard (the Home page)
"""Home, the first page of the dashboard: one status card of this host's robot and two or three rows.

The card shows the name, whether the robot is connected, its body and its id (``state.robot`` of ``GET /api/reachy-mini/settings``). Under it, the rows of ``FRONT.home`` in the settings table
(settings_table.py): AI (which way the robot thinks now, and the Mini AI chip while MaiPai Mini AI is installed), Voice, and Status (the status page). A phone also gets the dashboard language
control at the top (the shared dashlang module of maipai_bot_host.settings_ui)."""

from __future__ import annotations

CSS = """
.hero{display:flex;align-items:center;gap:16px;padding:18px;margin:0 0 24px;border-radius:20px;background:var(--grp)}
.hero .av{width:64px;height:64px;flex:none;border-radius:50%;background:var(--ac);color:var(--on-ac);display:grid;place-items:center}
.hero .av svg{width:32px;height:32px;stroke:currentColor;fill:none;stroke-width:1.8;stroke-linecap:round;stroke-linejoin:round}
.hero .hi{min-width:0}.hero .hn{font:700 28px/1.15 var(--font);letter-spacing:-.02em;overflow-wrap:anywhere}
.hero .hs{display:flex;align-items:center;flex-wrap:wrap;gap:6px;color:var(--mut);font-size:15px;line-height:1.5;overflow-wrap:anywhere}
.dotl{width:10px;height:10px;border-radius:50%;background:var(--mut);flex:none}.dotl.on{background:var(--ok)}
.hero .hm{margin-top:8px}
.banner{border-radius:14px;padding:12px 16px;margin:0 0 16px;background:color-mix(in srgb,var(--warn) 14%,var(--grp))}
.banner.bad{background:color-mix(in srgb,var(--bad) 12%,var(--grp))}
.srh{position:absolute;width:1px;height:1px;margin:-1px;padding:0;overflow:hidden;clip:rect(0 0 0 0);white-space:nowrap;border:0}
@media (max-width:760px){.hero{padding:14px}.hero .hn{font-size:24px}}
"""

JS = r"""
/* ---- Home (settings_ui_p_home.py) ---- */
/* the Mini AI chip (the shared aipaths module has the Updates block it opens): the tier name and one dot; green is current, amber an update, blue with the percent while it downloads, red a failed update. It shows only while MaiPai Mini AI is installed on this computer. */
function robotCard(rb,b){const on=!!rb.connected;
 return h('div',{class:'hero'},h('div',{class:'av'},SVG(IC.face)),h('div',{class:'hi'},h('div',{class:'hn'},rb.name||'Reachy Mini'),
  h('div',{class:'hs',role:'status'},h('span',{class:'dotl'+(on?' on':'')}),on?T('Connected'):T('Not connected')),
  rb.body?h('div',{class:'hs'},rb.body):null,rb.id?h('div',{class:'hs'},(S['settings.device_id']||'ID')+': '+rb.id):null,miniChip(b)))}
/* search finds the page by these words; the three rows under the card are registry rows (AI is settings_ui/p_aipaths.py, Voice is settings_ui_p_voice.py, Status is settings_ui_p_system.py) */
SET.push({id:'home',page:'home',label:'Home',words:'home status robot connected online overview reachy mini name',row:c=>vrow(T('Home'),'face','',()=>nav('home',''))});
PAGE2.home=async v=>{add(v,h('div',{class:'dltop'},dashLangPicker('top')),h('h1',{class:'srh'},T('Home')));
 const f=FRONT.home,[sr,c]=await Promise.all([api('/api/reachy-mini/settings'),cx(true,[...needs(['ai']),'b'])]);
 if(sr.ok)STATE=Object.assign(STATE,sr.d);
 /* the Mini AI chip is the Mini AI host's: never on a robot running the agent, whose kit says how it thinks */
 const rb=STATE.robot||{},b=!(c.x.kit&&c.x.kit.brain)&&c.x.b&&typeof c.x.b.mode==='string'?c.x.b:null;
 add(v,sr.ok?null:h('div',{class:'banner bad',role:'alert'},(sr.d&&sr.d.error)||T('net_error')),
  robotCard(rb,b),
  rb.connected===false&&sr.ok?h('p',{class:'sub'},T('The robot is not connected. Connect it, then try again.')):null,
  ...grpsFor('home',c))};
"""
