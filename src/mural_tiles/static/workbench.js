const labels = {"joined": "通过", "missing-tile": "缺图块", "not-adjacent": "不相邻", "edge-mismatch": "边线不符", "ready": "窗口合格", "too-short": "共同时间不足", "no-senior-paddler": "缺高等级划手", "paddler-already-paired": "划手已占艇位", "no-boat": "暂无艇位", "guide-limit": "超出带教容量", "advantage-not-established": "净胜未超要求", "evidence-incomplete": "证据不足", "fits": "可携运", "oversize": "超限", "missing-evidence": "缺有效规则", "conflict": "证据冲突", "dimensions-needed": "待补尺寸"};
const stages = ["restoration_edits", "wall_quadrants"];
const element = (id) => document.getElementById(id);
const context = (text) => { element('context').textContent = text; };
function line(target, value) {
  const row = document.createElement('li');
  row.textContent = value;
  element(target).append(row);
  return row;
}
function metric(...values) {
  values.forEach((value, index) => { element(`metric${index}`).textContent = value; });
}
async function request(url, options) {
  const response = await fetch(url, options);
  if (!response.ok) {
    const error = new Error(`HTTP ${response.status}`);
    error.status = response.status;
    try { error.detail = (await response.json()).detail; } catch (ignored) { /* 无业务详情 */ }
    throw error;
  }
  return response.json();
}
const post = (url, body) => request(url, {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body)});
function paint(report) {
  const {result} = report;
  const h = result.handoff;
  function at(name) {
    const row = report.stages.find((stage) => stage.stage === name && stages.includes(name));
    if (!row) throw new Error(`缺少核验阶段 ${name}`);
    return row.data;
  }
  element('inspection').replaceChildren();
  element('evidence').replaceChildren();
  element('decision').textContent = result.decision === 'switch-gallery' ? '切换图册' : '保留在用图册';
  element('decision').dataset.code = result.decision;
  const details = at('restoration_edits'); const index = at('wall_quadrants');
  metric(h.active_edition, index.indexed_tiles.length, details.sealed_tiles.length);
  context(`图册 ${h.active_edition} · 缩放层数 ${index.zoom_levels}`);
  for (const tile of index.indexed_tiles) line('inspection', `${tile.id} / ${tile.address} / 修复版 ${tile.rev}`);
  for (const tile of details.sealed_tiles) line('inspection', `${tile} / 已按版次遮盖`);
  for (const seam of h.seams) line('evidence', `${seam.left} ↔ ${seam.right} · ${labels[seam.status] ?? seam.status}`);
  if (!element('evidence').children.length) line('evidence', '本单据无可列出的记录');
  return index;
}

/* 片库框选检索 */
const wallView = {tiles: [], width: 0, height: 0, cell: 24, selection: null};
const paging = {cursor: null, seen: 0};
let currentValues = null;
let dragStart = null;

function drawWall() {
  const canvas = element('wall');
  if (!canvas || !wallView.width || !wallView.height) return;
  const cell = Math.max(18, Math.floor(Math.min(560 / wallView.width, 360 / wallView.height)));
  wallView.cell = cell;
  canvas.width = cell * wallView.width;
  canvas.height = cell * wallView.height;
  const pen = canvas.getContext('2d');
  pen.fillStyle = '#102127';
  pen.fillRect(0, 0, canvas.width, canvas.height);
  for (const tile of wallView.tiles) {
    pen.fillStyle = '#1a3037';
    pen.fillRect(tile.x * cell + 1, tile.y * cell + 1, cell - 2, cell - 2);
    pen.fillStyle = '#51d7be';
    pen.font = `${Math.max(11, cell * 0.4)}px Consolas, monospace`;
    pen.textBaseline = 'middle';
    pen.textAlign = 'center';
    pen.fillText(tile.id, (tile.x + 0.5) * cell, (tile.y + 0.5) * cell);
  }
  pen.strokeStyle = '#35544e';
  pen.lineWidth = 1;
  for (let x = 0; x <= wallView.width; x++) {
    pen.beginPath(); pen.moveTo(x * cell + 0.5, 0); pen.lineTo(x * cell + 0.5, canvas.height); pen.stroke();
  }
  for (let y = 0; y <= wallView.height; y++) {
    pen.beginPath(); pen.moveTo(0, y * cell + 0.5); pen.lineTo(canvas.width, y * cell + 0.5); pen.stroke();
  }
  const frame = wallView.selection;
  if (frame) {
    pen.fillStyle = 'rgba(81, 215, 190, 0.18)';
    pen.fillRect(frame.x * cell, frame.y * cell, frame.width * cell, frame.height * cell);
    pen.strokeStyle = '#c1f5a0';
    pen.lineWidth = 2;
    pen.strokeRect(frame.x * cell + 1, frame.y * cell + 1, frame.width * cell - 2, frame.height * cell - 2);
  }
}
function cellAt(event) {
  const rect = element('wall').getBoundingClientRect();
  return {
    x: Math.min(wallView.width - 1, Math.max(0, Math.floor((event.clientX - rect.left) / wallView.cell))),
    y: Math.min(wallView.height - 1, Math.max(0, Math.floor((event.clientY - rect.top) / wallView.cell))),
  };
}
function selectTo(point) {
  wallView.selection = {
    x: Math.min(dragStart.x, point.x),
    y: Math.min(dragStart.y, point.y),
    width: Math.abs(dragStart.x - point.x) + 1,
    height: Math.abs(dragStart.y - point.y) + 1,
  };
  drawWall();
}
function showSelection() {
  const frame = wallView.selection;
  element('selection').textContent = frame ? `(${frame.x}, ${frame.y}) · ${frame.width}×${frame.height}` : '—';
}
function resetPaging(message) {
  paging.cursor = null;
  paging.seen = 0;
  element('hits').replaceChildren();
  element('next').disabled = true;
  element('page-status').textContent = message || '';
}
async function refreshLibrary() {
  try {
    const status = await request('/api/library');
    element('library-status').textContent = status.has_release
      ? `片库版次 ${status.generation} · ${status.tiles} 块 · 图幅 ${status.extent.join('×')}`
      : '片库未发布';
  } catch (error) {
    element('library-status').textContent = error.message;
  }
}
async function publishLibrary() {
  if (!currentValues) return;
  element('publish').disabled = true;
  try {
    const outcome = await post('/api/library/publish', currentValues);
    element('library-status').textContent = outcome.released
      ? `已发布 ${outcome.active_edition} · 片库版次 ${outcome.generation} · ${outcome.library_tiles} 块`
      : `发布被冻结（${outcome.reason}）· 片库版次 ${outcome.generation} 未变`;
    resetPaging(outcome.index_updated ? '片库索引已更新，请重新检索' : '');
  } catch (error) {
    element('library-status').textContent = (error.detail && error.detail.detail) || error.message;
  } finally {
    element('publish').disabled = false;
  }
}
async function searchLibrary(fresh) {
  const frame = wallView.selection;
  if (!frame) { element('page-status').textContent = '请先在壁画上框选区域'; return; }
  const batch = Number(element('batch').value) || 1;
  const payload = {frame, batch};
  if (!fresh && paging.cursor) payload.cursor = paging.cursor;
  element('search').disabled = true;
  element('next').disabled = true;
  try {
    const page = await post('/api/library/query', payload);
    if (fresh) resetPaging();
    paging.cursor = page.cursor;
    paging.seen += page.returned;
    for (const tile of page.tiles) line('hits', `${tile.id} / ${tile.address} / 修复版 ${tile.rev}`);
    element('page-status').textContent = page.done
      ? `已翻完 · 框内共 ${page.total} 块 · 片库版次 ${page.generation}`
      : `已翻 ${paging.seen} / 共 ${page.total} 块 · 片库版次 ${page.generation}`;
    element('next').disabled = page.done;
  } catch (error) {
    paging.cursor = null;
    element('page-status').textContent = (error.detail && error.detail.detail) || error.message;
  } finally {
    element('search').disabled = false;
  }
}
async function calculate() {
  const mode = element('scenario').value;
  const route = '/api/scenarios/' + mode;
  element('source').href = route;
  element('run').disabled = true;
  element('scenario').disabled = true;
  element('status').textContent = '正在核验';
  try {
    const packet = await request(route);
    const report = await post('/api/run', packet.values);
    const index = paint(report);
    currentValues = packet.values;
    wallView.tiles = index.indexed_tiles;
    wallView.width = packet.values.width;
    wallView.height = packet.values.height;
    wallView.selection = null;
    showSelection();
    resetPaging();
    drawWall();
    element('status').textContent = `核验凭据 ${report.receipt_sha256.slice(0,20)}`;
  } catch (error) {
    delete element('decision').dataset.code;
    element('decision').textContent = '核验失败';
    element('inspection').replaceChildren();
    element('evidence').replaceChildren();
    metric('—', '—', '—');
    context('');
    element('status').textContent = error.message;
  } finally {
    element('run').disabled = false;
    element('scenario').disabled = false;
  }
}
element('run').addEventListener('click', calculate);
element('print')?.addEventListener('click', () => window.print());
element('publish').addEventListener('click', publishLibrary);
element('search').addEventListener('click', () => searchLibrary(true));
element('next').addEventListener('click', () => searchLibrary(false));
element('wall').addEventListener('mousedown', (event) => {
  if (!wallView.width) return;
  dragStart = cellAt(event);
  wallView.selection = null;
  drawWall();
  event.preventDefault();
});
element('wall').addEventListener('mousemove', (event) => { if (dragStart) selectTo(cellAt(event)); });
window.addEventListener('mouseup', () => {
  if (!dragStart) return;
  dragStart = null;
  showSelection();
  resetPaging();
});
calculate();
refreshLibrary();
