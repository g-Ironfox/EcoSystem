const $ = id => document.getElementById(id);
const fields = $('settings').elements;
const phases = {connecting:'连接中',reconnecting:'重连中',syncing:'同步中',eating:'进食',blocked:'等待条件',dead:'已死亡',tilling:'耕地',sowing:'播种',watering:'浇水',harvesting:'收割',threshing:'脱粒',storing:'入库',walking_to_storage:'前往仓库',walking_to_field:'前往田地',walking_to_machine:'前往机器',growing:'等待成熟',waiting_field:'等待耕地',waiting_seeds:'等待种子',waiting_tools:'等待工具',working_oven:'烘焙','working_stone-mill':'磨粉','working_prep-board':'揉面'};
let rows = [], editing, loading = false, saving = false, roomsRequest = 0;
const defaultAlgorithm = api('algorithm/default').then(result=>result.source);
const gameUiUrl = api('ui-config').then(result=>result.game_url);
async function api(path, options) {
  const res = await fetch('/api/'+path, options);
  const data = await res.json();
  if (!res.ok) throw Error(typeof data.detail === 'string' ? data.detail : Array.isArray(data.detail) ? data.detail.map(item=>item.msg).join(' / ') : '请检查参数范围');
  return data;
}
function state(row) {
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
    if(selected) renderStatus(selected);
    if(!editing) {
      const first = rows.find(row=>row.config);
      if(first) edit(first);
    }
    render();
    $('sync').textContent=rows.every(r=>r.config)?'已同步 '+new Date().toLocaleTimeString():'等待 NPC 服务初始化';
  } catch { $('sync').textContent='同步失败 · 显示上次数据'; }
  finally { loading=false; }
}
async function edit(row) {
  editing=row;
  const request=++roomsRequest;
  const c=row.config;
  $('empty').hidden=true;
  $('settings').hidden=false;
  $('title').textContent=row.name+' · '+row.id;
  renderStatus(row);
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
refresh(); setInterval(refresh,2000);
