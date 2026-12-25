# ruff: noqa: E501
# Placement: host dashboard (the System page)
"""The System page: the host's version and address, the status page, the phone login link and the button that keeps the host running (the rows of ``FRONT.system`` in the settings table, as ``SET.push`` registry rows).

Keep the host running asks first, then posts ``/api/reachy-mini/service/keep-running`` with ``confirm: true``; the row shows only while the host can still be installed as a service
(``service.can_install`` in ``GET /api/reachy-mini/health``). The phone login link (``#system/phone``) shows the QR code and the address of ``GET /api/reachy-mini/phone-link``, or says how to
switch it on."""

from __future__ import annotations

JS = r"""
/* ---- System (settings_ui_p_system.py) ---- */
/* the message line under the rows: what the host answered to Keep the host running (shown on the System page only) */
const SYSOUT=h('p',{class:'sub',role:'status',hidden:true});
XLOAD.hr=()=>api('/api/reachy-mini/health');
XLOAD.pl=()=>api('/api/reachy-mini/phone-link');
SET.push({id:'system',page:'system',label:'System',words:'system version host address about',row:c=>vrow(T('System'),'gear','',()=>nav('system',''))});
SET.push({id:'status',page:'system',label:'Status',words:'health status problem working ok check diagnose',row:c=>vrow(T('Status'),'check','',()=>{location.href='/health'})});
SET.push({id:'phone',page:'system',label:'phone.title',words:'phone qr code login link lan token open from phone',x:['pl'],row:c=>vrow(T('phone.title'),'phone',c.x.pl&&c.x.pl.enabled?T('On'):T('Off'),()=>nav('system','phone'),T('Off'))});
/* a hit in the search is not on the System page, so there the row opens the page instead of acting */
SET.push({id:'keeprunning',page:'system',label:'Keep the host running',words:'service keep running background startup login install restart',x:['hr'],row:c=>{const svc=c.x.hr&&c.x.hr.service;
 return svc&&svc.can_install?rowEl({label:T('Keep the host running'),icon:'gear',go:async()=>{
  if(!SYSOUT.isConnected){nav('system','');return}
  if(!await confirmBox({text:T('The host will start by itself when this computer starts and keep running when you close the window.'),okLabel:T('Keep it running'),danger:false}))return;
  const r=await api('/api/reachy-mini/service/keep-running',{confirm:true});const m=r.ok?(r.d.message||''):((r.d&&r.d.error)||T('net_error'));SYSOUT.textContent=m;SYSOUT.hidden=!m;if(!r.ok)toast(m,'bad')}}):null}});
PAGE2.system=async v=>{const f=FRONT.system;add(v,...lt(T(f.title)));SYSOUT.textContent='';SYSOUT.hidden=true;
 const c=await cx(true,needs(f.rows)),keep=rowOf('keeprunning',c);
 add(v,grp(null,rowEl({label:T('sys.host_version'),icon:'info',value:STATE.host_version||''}),STATE.host_address?rowEl({label:T('Host address'),icon:'box',value:STATE.host_address}):null),
  grp(null,rowOf('netrobots',c),rowOf('netcheck',c),rowOf('netaway',c)),
  grp(null,rowOf('time',c)),
  grp(null,rowOf('phone',c)),
  keep?grp(null,keep):null,SYSOUT)};
DETAIL['system/phone']=async v=>{add(v,...detailHead(T('phone.title'),'system'));
 const r=await api('/api/reachy-mini/phone-link');
 if(!r.ok){add(v,h('p',{class:'empty2'},(r.d&&r.d.error)||T('phone.error')));return}
 const d=r.d;
 if(!d.enabled){add(v,h('p',{class:'sub'},T(d.note||'The page is for this computer only.')));return}
 add(v,h('p',{class:'sub'},T('Scan this code with your phone to open this page there. Anyone who has the address can change these settings, so share it only with people you trust.')),
  h('div',{style:'display:flex;justify-content:center;margin:0 0 20px'},qrEl(d.url,T('phone.title'))),
  h('p',{class:'hint',style:'overflow-wrap:anywhere;text-align:center'},d.url))};
"""
