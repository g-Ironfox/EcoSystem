const $ = id => document.getElementById(id);
const fields = $('settings').elements;
const phases = {connecting:'连接中',reconnecting:'重连中',syncing:'同步中',eating:'进食',blocked:'等待条件',dead:'已死亡',tilling:'耕地',sowing:'播种',watering:'浇水',harvesting:'收割',threshing:'脱粒',storing:'入库',walking_to_storage:'前往仓库',walking_to_field:'前往田地',walking_to_machine:'前往机器',growing:'等待成熟',waiting_field:'等待耕地',waiting_seeds:'等待种子',waiting_tools:'等待工具',working_oven:'烘焙','working_stone-mill':'磨粉','working_prep-board':'揉面'};
let rows = [], editing, loading = false;
async function api(path, options) {
  const res = await fetch('/api/'+path, options);
  const data = await res.json();
  if (!res.ok) throw Error(typeof data.detail === 'string' ? data.detail : '请检查参数范围');
  return data;
}
function state(row) {
  if (!row.config) return '未初始化';
  if (!row.config.enabled) return row.status ? '停用中' : '已停用';
  if (!row.status) return '离线';
  if (row.status.version !== row.version) return '应用中';
  return row.status.connected ? '在线' : '连接中';
}
function render() {
  const selected = $('filter').value;
  const rooms = [...new Set(rows.map(r=>r.config?.room).filter(Boolean))];
  $('filter').replaceChildren(new Option('全部房间',''), ...rooms.map(r=>new Option(r,r)));
  if (rooms.includes(selected)) $('filter').value=selected;
  const visible = rows.filter(r=>!$('filter').value || r.config?.room===$('filter').value);
  $('summary').textContent = `${visible.length} 位住民　·　${visible.filter(r=>state(r)==='在线').length} 在线`;
  $('list').replaceChildren(...visible.map(row=>{
    const el = document.createElement('article');
    el.innerHTML='<div class="person"><img alt=""><div><b></b><small></small></div></div><span class="badge"></span><span class="room"></span><span class="phase"></span><button>编辑</button>';
    const get = selector=>el.querySelector(selector);
    get('img').src=`/static/portraits/resident-48-${row.id}-down-0.png`;
    get('b').textContent=row.name;
    get('small').textContent=row.id;
    const label=state(row), phase=row.status?.phase;
    get('.badge').textContent=label;
    get('.badge').classList.add(label==='在线'?'online':row.config?.enabled?'pending':'disabled');
    get('.room').textContent=row.config?.room ?? '—';
    get('.phase').textContent=phases[phase] ?? phase ?? '—';
    get('button').disabled=!row.config;
    get('button').onclick=()=>edit(row);
    return el;
  }));
}
async function refresh() {
  if (loading) return;
  loading=true;
  try {
    rows=await api('npcs'); render();
    $('sync').textContent=rows.every(r=>r.config)?'已同步 '+new Date().toLocaleTimeString():'等待 NPC 服务初始化';
  } catch { $('sync').textContent='同步失败 · 显示上次数据'; }
  finally { loading=false; }
}
async function edit(row) {
  editing=row;
  const {config:c,status:s}=row;
  $('title').textContent=row.name+' · '+row.id;
  $('status').textContent=[state(row),s?.room,s?.pid && 'PID '+s.pid,s?.last_error].filter(Boolean).join(' / ');
  fields.enabled.checked=c.enabled;
  for(const key of ['speed','tick_hz','seed']) fields[key].value=c[key];
  fields.room.replaceChildren(new Option(c.room,c.room));
  $('error').textContent=''; $('editor').showModal();
  try {
    const rooms=await api('rooms');
    if(editing!==row) return;
    fields.room.replaceChildren(...rooms.map(r=>new Option(r,r)));
    if(!rooms.includes(c.room)) fields.room.add(new Option(c.room+'（不可用）',c.room));
    fields.room.value=c.room;
  } catch(e) { $('error').textContent=e.message+'，仍可停用住民'; }
}
$('settings').onsubmit=async event=>{
  event.preventDefault();
  const row=editing;
  const body={enabled:fields.enabled.checked,room:fields.room.value,speed:+fields.speed.value,tick_hz:+fields.tick_hz.value,seed:+fields.seed.value};
  $('save').disabled=true;
  try {
    await api(`npcs/${row.id}?version=${row.version}`,{method:'PUT',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});
    if(editing===row) $('editor').close();
    $('notice').textContent=row.name+' 的配置已保存，等待进程同步。';
    setTimeout(()=>$('notice').textContent='',4000);
    await refresh();
  } catch(e) { $('error').textContent=e.message; }
  finally { $('save').disabled=false; }
};
$('cancel').onclick=()=>$('editor').close();
$('filter').onchange=render;
refresh(); setInterval(refresh,2000);
