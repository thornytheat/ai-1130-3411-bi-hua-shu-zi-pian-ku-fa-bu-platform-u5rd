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
  if (!response.ok) throw new Error(`HTTP ${response.status}`);
  return response.json();
}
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
    const report = await request('/api/run', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify(packet.values)});
    paint(report);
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
calculate();
