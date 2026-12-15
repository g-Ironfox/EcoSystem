const $ = id => document.getElementById(id);
const fields = $('settings').elements;
const phases = {connecting:'连接中',reconnecting:'重连中',syncing:'同步中',eating:'进食',blocked:'等待条件',dead:'已死亡',tilling:'耕地',sowing:'播种',watering:'浇水',harvesting:'收割',threshing:'脱粒',storing:'入库',walking_to_storage:'前往仓库',walking_to_field:'前往田地',walking_to_machine:'前往机器',growing:'等待成熟',waiting_field:'等待耕地',waiting_seeds:'等待种子',waiting_tools:'等待工具',working_oven:'烘焙','working_stone-mill':'磨粉','working_prep-board':'揉面'};
let rows = [], editing, loading = false, saving = false, roomsRequest = 0;
let logRequest = 0;
const defaultAlgorithm = api('algorithm/default').then(result=>result.source);
const gameUiUrl = api('ui-config').then(result=>result.game_url);
async function api(path, options) {
  const res = await fetch('/api/'+path, options);
  const data = await res.json();
  if (!res.ok) throw Error(typeof data.detail === 'string' ? data.detail : Array.isArray(data.detail) ? data.detail.map(item=>item.msg).join(' / ') : '请检查参数范围');
  return data;
}

let promptDirty=false, promptSaving=false;
const taskPromptReady=api('iteration-prompt').then(data=>{
  if(!promptDirty) $('task-prompt').value=data.prompt;
  return true;
}).catch(error=>{$('prompt-state').textContent='提示词读取失败：'+error.message; return false;});
$('task-prompt').addEventListener('input',()=>{
  promptDirty=true;
  $('prompt-state').textContent='有未保存的修改';
});
async function saveTaskPrompt(force=false) {
  if(!await taskPromptReady) throw Error('提示词尚未加载，请刷新后重试');
  if(promptSaving) throw Error('正在保存提示词');
  if(!promptDirty && !force) return;
  const prompt=$('task-prompt').value;
  promptSaving=true;
  $('save-task-prompt').disabled=true;
  $('prompt-state').textContent='正在保存…';
  try {
    const result=await api('iteration-prompt',{method:'PUT',headers:{'Content-Type':'application/json'},body:JSON.stringify({prompt})});
    $('task-prompt').value=result.prompt;
    promptDirty=false;
    $('prompt-state').textContent='已保存';
  } finally {
    promptSaving=false;
    $('save-task-prompt').disabled=false;
  }
}
$('save-task-prompt').onclick=async()=>{try{await saveTaskPrompt(true)}catch(error){$('prompt-state').textContent=error.message}};
function state(row) {
  if (row.iteration) return row.phase==='stopping'?'下线中':'反思中';
  if (!row.config) return '未初始化';
  if (!row.config.enabled) return row.status ? '停用中' : '已停用';
  if (!row.status) return '离线';
  if (row.status.version !== row.version) return '应用中';
  return row.status.connected ? '在线' : '连接中';
}
function draft() {
  return {enabled:fields.enabled.checked, room:fields.room.value, speed:+fields.speed.value,
    tick_hz:+fields.tick_hz.value, seed:+fields.seed.value, algorithm:fields.algorithm.value};
}
function dirty() {
  return editing && Object.entries(draft()).some(([key,value])=>editing.config[key]!==value);
}
function renderStatus(row) {
  const s = row.status;
  $('status').textContent = [state(row), s?.room, phases[s?.phase] ?? s?.phase,
    s?.pid && 'PID '+s.pid, s?.last_error].filter(Boolean).join(' / ');
}
function render() {
  const selected = $('filter').value;
  const rooms = [...new Set(rows.map(r=>r.config?.room).filter(Boolean))];
  $('filter').replaceChildren(new Option('全部房间',''), ...rooms.map(r=>new Option(r,r)));
  if (rooms.includes(selected)) $('filter').value=selected;
  const visible = rows.filter(r=>!$('filter').value || r.config?.room===$('filter').value);
  $('summary').textContent = `${visible.length} 位住民　·　${visible.filter(r=>state(r)==='在线').length} 在线`;
  const focused = $('list').contains(document.activeElement) && document.activeElement.dataset.id;
  const buttons = visible.map(row=>{
    const el = document.createElement('button');
    el.type='button';
    el.className='resident';
    el.dataset.id=row.id;
    el.setAttribute('aria-pressed', String(editing?.id===row.id));
    el.innerHTML='<img alt=""><span class="identity"><b></b><small></small></span><span class="badge"></span>';
    const get = selector=>el.querySelector(selector);
    get('img').src=`/static/portraits/resident-48-${row.id}-down-0.png`;
    get('b').textContent=row.name;
    get('small').textContent=[row.id,row.config?.room,phases[row.status?.phase] ?? row.status?.phase].filter(Boolean).join(' · ');
    const label=state(row);
    get('.badge').textContent=label;
    get('.badge').classList.add(label==='在线'?'online':row.config?.enabled?'pending':'disabled');
    el.disabled=!row.config || saving;
    el.onclick=()=>{
      if(editing?.id===row.id || (dirty() && !confirm('放弃尚未保存的修改？'))) return;
      edit(row);
      if(matchMedia('(max-width: 700px)').matches) $('editor').scrollIntoView({block:'start'});
    };
    return el;
  });
  $('list').replaceChildren(...buttons);
  if(focused) buttons.find(button=>button.dataset.id===focused)?.focus({preventScroll:true});
}
async function refresh() {
  if (loading) return;
  loading=true;
  try {
    rows=await api('npcs');
    const selected = rows.find(row=>row.id===editing?.id);
    if(selected) {
      renderStatus(selected);
      if(!iterationBusy && !saving) pollIteration(selected);
    }
    if(!editing) {
      const first = rows.find(row=>row.config);
      if(first) edit(first);
    }
    render();
    if(editing) refreshLogs(editing.id);
    $('sync').textContent=rows.every(r=>r.config)?'已同步 '+new Date().toLocaleTimeString():'等待 NPC 服务初始化';
  } catch { $('sync').textContent='同步失败 · 显示上次数据'; }
  finally { loading=false; }
}
const logKinds={action:'决策',result:'结果',request:'请求',event:'事件'};
const logLabels={wait:'等待',move:'移动',till:'耕地',plant:'播种',water:'浇水',harvest:'收割',machine:'机器',eat:'进食',
  deposit:'入库',continue:'继续',interrupt:'中断',success:'成功',timeout:'超时',rejected:'被拒绝',interrupted:'已中断',
  player:'角色位置',inventory:'背包更新',state:'房间状态',welcome:'进入房间',heartbeat:'心跳',plot:'地块',map:'地图',
  action_result:'动作回执',settings:'房间设置',storage:'仓库',error:'错误',start:'开始',hold:'操作中',cancel:'取消',
  complete:'完成',working:'加工中',cancelled:'已取消',hoe:'耕地',seed:'播种',deposit_all:'全部存入'};
let logPage=[], logLive=true, logBusy=false, logDay='';
function gameStamp(entry) {
  if(entry.game_ms==null) return '时间待同步';
  const seconds=Math.floor(entry.game_ms/1000);
  const pad=n=>String(n).padStart(2,'0');
  return `${entry.estimated?'≈ ':''}第 ${1+Math.floor(seconds/86400)} 天 ${pad(Math.floor(seconds/3600)%24)}:${pad(Math.floor(seconds/60)%60)}:${pad(seconds%60)}`;
}
function describeLog(d) {
  const pos=d.player ?? d.plot ?? d;
  const parts=[d.type,d.action,d.outcome,d.state].filter(Boolean).map(k=>logLabels[k] ?? k);
  parts.push(d.actorId ?? d.player?.id, d.machineId ?? d.machine_id ?? d.storage_id ?? d.item_id);
  if(d.target!=null) parts.push(`目标 ${d.target}`);
  if(pos.x!=null && pos.y!=null) parts.push(`(${pos.x}, ${pos.y})`);
  if(d.inventory) parts.push(`饱食度 ${d.inventory.satiety ?? '—'}`);
  return [...parts,d.message].filter(Boolean).join(' · ');
}
function renderLogs() {
  const filter=$('log-filter').value;
  const visible=logPage.filter(e=>!filter || (filter==='policy' ? ['action','result'].includes(e.kind) : e.kind===filter));
  const nodes=visible.map(entry=>{
    const item=document.createElement('li');
    const disclosure=document.createElement('details');
    const heading=document.createElement('summary');
    const stamp=document.createElement('time');
    stamp.textContent=gameStamp(entry);
    const kind=document.createElement('b');
    kind.textContent=logKinds[entry.kind] ?? entry.kind;
    kind.className=entry.kind;
    heading.append(stamp,kind,`${entry.room} · ${describeLog(entry.detail)}`);
    disclosure.append(heading);
    disclosure.ontoggle=()=>{
      if(!disclosure.open) return;
      setLive(false);
      if(disclosure.childElementCount===1) {
        const detail=document.createElement('pre');
        detail.textContent=JSON.stringify(entry.detail,null,2);
        disclosure.append(detail);
      }
    };
    item.append(disclosure);
    return item;
  });
  $('logs').replaceChildren(...nodes);
  $('logs').scrollTop=0;
  $('log-sync').textContent=logPage.length ? `${visible.length} / ${logPage.length} 条` : '暂无记录';
  $('log-older').disabled=logPage.length<150;
}
function setLive(value) {
  logLive=value;
  $('log-live').textContent=value?'暂停刷新':'返回实时';
  if(!value) { ++logRequest; logBusy=false; }
}
async function refreshLogs(npcId, before='') {
  if(!$('activity').open || logBusy || (!logLive && !before)) return;
  const request=++logRequest;
  logBusy=true;
  try {
    const params=new URLSearchParams({limit:150, before});
    if(logDay) params.set('day',logDay);
    const entries=await api(`npcs/${encodeURIComponent(npcId)}/logs?${params}`);
    if(request!==logRequest || editing?.id!==npcId) return;
    if(before && !entries.length) { $('log-older').disabled=true; $('log-sync').textContent='已到最早记录'; return; }
    logPage=entries;
    renderLogs();
  } catch(e) {
    if(request===logRequest) $('log-sync').textContent='日志读取失败 · '+e.message;
  } finally { if(request===logRequest) logBusy=false; }
}
$('activity').ontoggle=()=>{ if(editing) refreshLogs(editing.id); };
function changeLogDay() {
  const input=$('log-day');
  if(!input.reportValidity()) { input.value=logDay; return; }
  logDay=input.value ? String(input.valueAsNumber) : '';
  ++logRequest; logBusy=false; logPage=[]; setLive(true); renderLogs();
  $('log-sync').textContent='正在读取…';
  refreshLogs(editing.id);
}
$('log-day').onchange=changeLogDay;
$('log-day').onkeydown=event=>{
  if(event.key==='Enter') { event.preventDefault(); event.target.blur(); }
};
$('log-all-days').onclick=()=>{ $('log-day').value=''; changeLogDay(); };
$('log-filter').onchange=renderLogs;
$('log-live').onclick=()=>{ setLive(!logLive); if(logLive) refreshLogs(editing.id); };
$('log-older').onclick=()=>{ setLive(false); refreshLogs(editing.id,logPage.at(-1).id); };
$('logs').onscroll=()=>{ if(logLive && $('logs').scrollTop>10) setLive(false); };
async function edit(row) {
  editing=row;
  const request=++roomsRequest;
  const c=row.config;
  ++logRequest; logBusy=false; logPage=[]; setLive(true); renderLogs();
  refreshLogs(row.id);
  $('empty').hidden=true;
  $('settings').hidden=false;
  $('title').textContent=row.name+' · '+row.id;
  renderStatus(row);
  showIteration({phase:row.phase,token:row.iteration});
  pollIteration(row);
  fields.enabled.checked=c.enabled;
  for(const key of ['speed','tick_hz','seed']) fields[key].value=c[key];
  const [algorithm, gameUrl]=await Promise.all([c.algorithm || defaultAlgorithm, gameUiUrl]);
  if(request!==roomsRequest) return;
  const observeUrl=new URL('/', gameUrl);
  observeUrl.search=new URLSearchParams({room_id:c.room,user_id:row.id,mode:'observer'});
  $('observe').href=observeUrl.href;
  fields.algorithm.value=algorithm;
  if(!c.algorithm) editing={...row,config:{...c,algorithm}};
  fields.room.replaceChildren(new Option(c.room,c.room));
  $('error').textContent=''; $('notice').textContent='';
  render();
  try {
    const rooms=await api('rooms');
    if(request!==roomsRequest) return;
    const selected=fields.room.value;
    fields.room.replaceChildren(...rooms.map(r=>new Option(r,r)));
    if(!rooms.includes(c.room)) fields.room.add(new Option(c.room+'（不可用）',c.room));
    fields.room.value=rooms.includes(selected) ? selected : c.room;
  } catch(e) { if(request===roomsRequest) $('error').textContent=e.message+'，仍可停用住民'; }
}
$('settings').onsubmit=async event=>{
  event.preventDefault();
  const row=editing;
  if(!row || saving) return;
  const body=draft();
  saving=true;
  $('error').textContent=''; $('notice').textContent='';
  $('inputs').disabled=$('save').disabled=$('cancel').disabled=true;
  render();
  try {
    const {version}=await api(`npcs/${row.id}?version=${row.version}`,{method:'PUT',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});
    editing={...row,config:body,version};
    rows=rows.map(current=>current.id===row.id && current.version<version ? {...current,config:body,version} : current);
    $('notice').textContent=row.name+' 的配置已保存，等待进程同步。';
    await refresh();
  } catch(e) { $('error').textContent=e.message; }
  finally {
    saving=false;
    $('inputs').disabled=$('save').disabled=$('cancel').disabled=false;
    render();
  }
};
$('cancel').onclick=()=>edit(rows.find(row=>row.id===editing.id && row.config) ?? editing);
$('filter').onchange=render;
let iterationBusy=false, iterationRequest=0, session={};
const iterationPhases={stopping:'正在等待 NPC 下线', preparing:'正在整理策略和活动记录', editing:'模型正在修改策略', testing:'正在执行离线测试', review:'已通过测试，等待确认'};
const stepNames={stopping:'NPC 下线', preparing:'读取策略与活动记录', editing:'模型修改策略', testing:'离线测试', review:'确认并应用策略'};
const stepStates={running:'进行中', done:'已完成', passed:'通过', rejected:'未通过', failed:'失败', cancelled:'已取消'};
function renderSteps(next) {
  const steps=next.steps?.length ? next.steps : (next.reports || []).map((detail,i)=>({phase:'testing', round:i+1, detail}));
  $('reports').replaceChildren(...steps.map(step=>{
    const li=document.createElement('li');
    li.dataset.state=step.status || '';
    const badge=document.createElement('span');
    badge.textContent=step.phase==='review' && step.status==='running' ? '待确认' : stepStates[step.status] || '';
    li.append(badge, (step.round ? `第 ${step.round} 轮 · ` : '')+stepNames[step.phase]);
    if(step.detail) {
      const detail=document.createElement('div');
      detail.textContent=step.detail;
      li.append(detail);
    }
    return li;
  }));
}
function showIteration(next) {
  session=next;
  const active=!!next.token;
  const review=next.phase==='review' && !!next.candidate;
  $('iterate').hidden=active;
  $('abort').hidden=!active;
  $('approve').hidden=$('review').hidden=!review;
  $('inputs').disabled=$('save').disabled=$('cancel').disabled=active || saving || iterationBusy;
  $('iteration-state').textContent=active ? [iterationPhases[next.phase], next.round && `第 ${next.round} 轮`,
    review && `剩余 ${Math.ceil(next.ttl/60)} 分钟，超时保留原策略`].filter(Boolean).join(' · ')
    : next.phase==='approved' ? '新策略已保存，反思结束。'
    : next.phase==='cancelled' ? '已取消反思，保留原策略。'
    : next.error ? `${next.error}，已保留原策略` : '该住民将暂时下线。模型最多修改 3 轮，测试通过后由你确认。';
  renderSteps(next);
  if($('candidate').textContent!==(next.candidate || '')) {
    $('candidate').textContent=next.candidate || '';
    $('review').open=review;
  }
}
async function pollIteration(row) {
  const request=++iterationRequest;
  try {
    const next=await api(`npcs/${row.id}/iteration`);
    if(request!==iterationRequest || editing?.id!==row.id || iterationBusy) return;
    if(row.version!==editing.version && !dirty() && !saving) { edit(row); return; }
    showIteration(next);
  } catch(e) { if(request===iterationRequest) $('iteration-state').textContent=e.message; }
}
async function iterationCommand(action) {
  if(iterationBusy || saving || !editing) return;
  if(action==='start' && dirty()) { $('error').textContent='请先保存或重置修改。'; return; }
  const row=editing;
  iterationBusy=true; ++iterationRequest;
  $('error').textContent=$('notice').textContent='';
  const params=new URLSearchParams({version:row.version,token:session.token || ''});
  try {
    if(!await taskPromptReady) throw Error('提示词尚未加载，请刷新后重试');
    if(action==='start') await saveTaskPrompt();
    const next=await api(`npcs/${row.id}/iteration/${action}?${params}`,{method:'POST'});
    if(editing?.id!==row.id) return;
    showIteration(next);
    if(action==='approve') {
      const current=(await api('npcs')).find(r=>r.id===row.id);
      if(editing?.id===row.id) await edit(current);
    }
  } catch(e) { if(editing?.id===row.id) $('error').textContent=e.message; }
  finally {
    iterationBusy=false;
    showIteration(session);
    refresh();
  }
}
$('iterate').onclick=()=>iterationCommand('start');
$('abort').onclick=()=>iterationCommand('cancel');
$('approve').onclick=()=>iterationCommand('approve');
refresh(); setInterval(refresh,2000);
