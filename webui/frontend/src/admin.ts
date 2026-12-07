import './admin.css';
import skins from './assets/skins.json';

type User = {
  user_id: string;
  display_name: string;
  skin_id: string;
  active: boolean;
  online: boolean;
  created_at: string;
  last_seen: string;
};

const rows = document.querySelector<HTMLTableSectionElement>('#user-rows')!;
const count = document.querySelector<HTMLElement>('#user-count')!;
const statusLine = document.querySelector<HTMLElement>('#status-line')!;
const form = document.querySelector<HTMLFormElement>('#create-form')!;

function showStatus(message: string, error = false) {
  statusLine.textContent = message;
  statusLine.classList.toggle('error', error);
}

async function api<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(path, {
    ...init,
    headers: { 'Content-Type': 'application/json', ...init?.headers },
  });
  if (!response.ok) {
    const detail = await response.json().catch(() => ({}));
    throw new Error(detail.detail ?? `Request failed (${response.status})`);
  }
  return response.status === 204 ? undefined as T : response.json();
}

function date(value: string) {
  return new Intl.DateTimeFormat('zh-CN', { dateStyle: 'medium', timeStyle: 'short' }).format(new Date(value));
}

function render(users: User[]) {
  count.textContent = String(users.length);
  if (!users.length) {
    rows.innerHTML = '<tr><td colspan="5" class="empty">还没有用户。可从上方添加，或使用带 user_id 参数的游戏链接进入。</td></tr>';
    return;
  }
  rows.replaceChildren(...users.map((user) => {
    const row = document.createElement('tr');
    const identity = document.createElement('td');
    identity.className = 'identity-cell';
    const avatar = document.createElement('span');
    avatar.className = 'avatar';
    avatar.textContent = user.display_name.slice(0, 1).toUpperCase();
    const identityText = document.createElement('span');
    identityText.className = 'identity-text';
    const name = document.createElement('strong');
    name.textContent = user.display_name;
    const id = document.createElement('small');
    id.textContent = user.user_id;
    const skinSelect = document.createElement('select');
    skinSelect.className = 'skin-select';
    skinSelect.setAttribute('aria-label', `${user.display_name}的皮肤`);
    for (const [skinId, skin] of Object.entries(skins)) {
      const option = document.createElement('option');
      option.value = skinId;
      option.textContent = skin.name;
      option.selected = skinId === user.skin_id;
      skinSelect.append(option);
    }
    skinSelect.addEventListener('change', async () => {
      skinSelect.disabled = true;
      try {
        await api(`/api/admin/users/${encodeURIComponent(user.user_id)}`, { method: 'PATCH', body: JSON.stringify({ skin_id: skinSelect.value }) });
        user.skin_id = skinSelect.value;
        showStatus('皮肤已更新，在线角色已同步');
      } catch (error) { skinSelect.value = user.skin_id; showStatus(String(error), true); }
      finally { skinSelect.disabled = false; }
    });
    identityText.append(name, id, skinSelect);
    identity.append(avatar, identityText);

    const state = document.createElement('td');
    const badge = document.createElement('span');
    badge.className = `state-badge ${user.active ? 'enabled' : 'disabled'}`;
    badge.innerHTML = `<i class="${user.online ? 'online-dot' : 'offline-dot'}"></i>${user.online ? '在线' : user.active ? '可进入' : '已停用'}`;
    state.append(badge);

    const created = document.createElement('td'); created.textContent = date(user.created_at);
    const seen = document.createElement('td'); seen.textContent = date(user.last_seen);
    const actions = document.createElement('td'); actions.className = 'actions-cell';

    const edit = document.createElement('button');
    edit.className = 'action-button'; edit.textContent = '改名'; edit.title = `修改 ${user.user_id} 的显示名称`;
    edit.addEventListener('click', async () => {
      const display_name = window.prompt('输入新的显示名称', user.display_name)?.trim();
      if (!display_name || display_name === user.display_name) return;
      try { await api(`/api/admin/users/${encodeURIComponent(user.user_id)}`, { method: 'PATCH', body: JSON.stringify({ display_name }) }); await load(); showStatus('显示名称已更新'); }
      catch (error) { showStatus((error as Error).message, true); }
    });

    const toggle = document.createElement('button');
    toggle.className = 'action-button'; toggle.textContent = user.active ? '停用' : '启用';
    toggle.addEventListener('click', async () => {
      try { await api(`/api/admin/users/${encodeURIComponent(user.user_id)}`, { method: 'PATCH', body: JSON.stringify({ active: !user.active }) }); await load(); showStatus(user.active ? '用户已停用' : '用户已启用'); }
      catch (error) { showStatus((error as Error).message, true); }
    });

    const remove = document.createElement('button');
    remove.className = 'action-button danger'; remove.textContent = '删除';
    remove.addEventListener('click', async () => {
      if (!window.confirm(`确定删除用户 ${user.user_id} 并断开其连接？该 ID 日后再次进入游戏仍会自动创建；如需禁止进入，请使用停用。`)) return;
      try { await api(`/api/admin/users/${encodeURIComponent(user.user_id)}`, { method: 'DELETE' }); await load(); showStatus('用户已删除'); }
      catch (error) { showStatus((error as Error).message, true); }
    });
    const enter = document.createElement('a');
    enter.className = 'action-button enter-game';
    enter.textContent = '进入游戏';
    enter.href = `/?user_id=${encodeURIComponent(user.user_id)}`;
    actions.append(enter, edit, toggle, remove);
    row.append(identity, state, created, seen, actions);
    return row;
  }));
}

async function load() {
  rows.innerHTML = '<tr><td colspan="5" class="empty">正在加载用户…</td></tr>';
  try { render(await api<User[]>('/api/admin/users')); }
  catch (error) { rows.innerHTML = '<tr><td colspan="5" class="empty">无法加载用户列表</td></tr>'; showStatus((error as Error).message, true); }
}

form.addEventListener('submit', async (event) => {
  event.preventDefault();
  const data = new FormData(form);
  const submit = form.querySelector<HTMLButtonElement>('button[type="submit"]')!;
  submit.disabled = true;
  try {
    await api('/api/admin/users', { method: 'POST', body: JSON.stringify({ user_id: data.get('user_id'), display_name: data.get('display_name') }) });
    form.reset();
    await load();
    showStatus('用户已添加');
  } catch (error) { showStatus((error as Error).message, true); }
  finally { submit.disabled = false; }
});

document.querySelector('#refresh')?.addEventListener('click', () => { void load(); });
void load();
