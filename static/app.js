const $ = (id) => document.getElementById(id);
let items = [];
let category = '전체';

// 캡션에서 온 글자는 믿을 수 없어서 textContent로만 넣는다.
function el(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined) node.textContent = text;
  return node;
}

function link(url, label) {
  let parsed;
  try { parsed = new URL(url); } catch { return null; }
  if (!['http:', 'https:'].includes(parsed.protocol)) return null;
  const a = el('a', '', label ?? parsed.hostname);
  a.href = parsed.href;
  a.target = '_blank';
  a.rel = 'noopener noreferrer';
  return a;
}

function dayLabel(days) {
  if (days === null) return null;
  const text = days < 0 ? '마감 지남' : days === 0 ? '오늘 마감' : days === 1 ? '내일 마감' : `${days}일 남음`;
  return el('span', `day${days < 0 ? ' past' : days <= 1 ? ' urgent' : ''}`, text);
}

function itemRow(item) {
  const row = el('details');
  row.id = `item-${item.id}`;
  const head = el('summary');
  const text = el('div');
  text.append(el('p', 'title', item.title), el('p', 'meta', [item.category, item.place, item.is_ad && '광고 의심'].filter(Boolean).join(', ')));
  head.append(text);
  const day = dayLabel(item.days_left);
  if (day) head.append(day);
  const body = el('div', 'body');
  body.append(el('p', '', item.summary));
  for (const a of [item.post_url && link(item.post_url, '원본 게시물'), ...item.links.map((u) => link(u))]) {
    if (a) body.append(a);
  }
  const remove = el('button', 'delete', '자료 삭제');
  remove.type = 'button';
  remove.setAttribute('aria-label', `${item.title} 삭제`);
  const error = el('p', 'delete-error');
  error.setAttribute('role', 'alert');
  remove.onclick = async () => {
    if (!window.confirm(`“${item.title}” 자료를 삭제할까요? 삭제하면 복구할 수 없어요.`)) return;
    remove.disabled = true;
    remove.textContent = '삭제 중…';
    error.textContent = '';
    $('status').textContent = '';
    try {
      const response = await fetch(`/api/items/${item.id}`, { method: 'DELETE' });
      // 다른 창에서 먼저 삭제한 경우에도 현재 목록을 다시 불러온다.
      if (response.status === 404) {
        const refresh = await fetch('/api/items');
        if (!refresh.ok) throw new Error(refresh.status);
        showData(await refresh.json());
      } else {
        if (!response.ok) throw new Error(response.status);
        showData(await response.json());
      }
      $('status').textContent = '자료를 삭제했어요.';
      $('all-title').focus({ preventScroll: true });
    } catch (err) {
      console.error(err);
      error.textContent = '삭제 결과를 확인하지 못했어요. 서버 연결을 확인하고 다시 시도해 주세요.';
      remove.disabled = false;
      remove.textContent = '다시 삭제';
    }
  };
  body.append(remove, error);
  row.append(head, body);
  return row;
}

function renderItems() {
  const word = $('search').value.trim().toLowerCase();
  const shown = items.filter((i) => (category === '전체' || i.category === category)
    && [i.title, i.summary, i.place, ...i.keywords].join(' ').toLowerCase().includes(word));
  $('items').replaceChildren(...(shown.length ? shown.map(itemRow)
    : [el('p', 'note', items.length ? '찾는 자료가 없어요.' : '아직 저장한 자료가 없어요. 인스타에서 릴스를 서비스 계정에 공유해 보세요.')]));
}

function renderCategories() {
  $('categories').replaceChildren(...['전체', ...new Set(items.map((i) => i.category))].map((name) => {
    const button = el('button', '', name);
    button.setAttribute('aria-pressed', name === category);
    button.onclick = () => {
      category = name;
      for (const b of $('categories').children) b.setAttribute('aria-pressed', b === button);
      renderItems();
    };
    return button;
  }));
}

function openItem(id) {
  $('search').value = '';
  category = '전체';
  renderCategories();
  renderItems();
  const row = $(`item-${id}`);
  row.open = true;
  row.scrollIntoView({ block: 'center' });
  row.querySelector('summary').focus({ preventScroll: true });
}

function renderAlerts(alerts) {
  $('alerts').replaceChildren(...(alerts.length ? alerts.map(({ item_id, reason }) => {
    const item = items.find((i) => i.id === item_id);
    const button = el('button', `alert${[0, 1].includes(item.days_left) ? ' urgent' : ''}`);
    button.append(el('strong', '', item.title), el('span', '', reason));
    button.onclick = () => openItem(item_id);
    return button;
  }) : [el('p', 'note', '지금 챙길 것은 없어요.')]));
}

function showData(data) {
  items = data.items;
  if (category !== '전체' && !items.some((i) => i.category === category)) category = '전체';
  renderAlerts(data.alerts);
  renderCategories();
  renderItems();
  $('tools').hidden = !items.length;
}

async function load() {
  try {
    const response = await fetch('/api/items');
    if (!response.ok) throw new Error(response.status);
    showData(await response.json());
  } catch (error) {
    console.error(error);
    const retry = el('button', 'retry', '다시 불러오기');
    retry.onclick = load;
    $('alerts').replaceChildren();
    $('items').replaceChildren(el('p', 'note', '자료를 불러오지 못했어요. 서버가 켜져 있는지 확인해 주세요.'), retry);
  }
}

function renderAnswer(data) {
  const box = $('answer');
  box.replaceChildren(el('p', 'answer-text', data.answer));
  for (const { item_id, reason } of data.picks) {
    const item = items.find((i) => i.id === item_id);
    if (!item) continue;
    const button = el('button', 'pick');
    button.append(el('strong', '', item.title), el('span', '', reason));
    button.onclick = () => openItem(item_id);
    box.append(button);
  }
}

$('ask-form').onsubmit = async (event) => {
  event.preventDefault();
  const question = $('question').value.trim();
  if (!question) return;
  $('ask-button').disabled = true;
  $('answer').replaceChildren(el('p', 'note', '저장한 자료에서 찾는 중이에요.'));
  try {
    const response = await fetch('/api/ask', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ question }),
    });
    if (!response.ok) {
      const detail = (await response.json().catch(() => ({}))).detail;
      throw new Error(typeof detail === 'string' ? detail : '답변을 만들지 못했어요. 잠시 뒤 다시 물어봐 주세요.');
    }
    renderAnswer(await response.json());
  } catch (error) {
    console.error(error);
    $('answer').replaceChildren(el('p', 'note error', error instanceof TypeError ? '서버에 연결하지 못했어요. 서버가 켜져 있는지 확인해 주세요.' : error.message));
  } finally {
    $('ask-button').disabled = false;
  }
};

$('search').oninput = renderItems;
load();
