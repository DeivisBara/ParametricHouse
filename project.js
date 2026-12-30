// Project files: save and open the settings, materials and fixings as CSV, and a report to print or keep as PDF.
// The browser page and the desktop program use the same functions. HOUSE hands out text; it never touches a file itself.
{
const { esc, n0, eur, f1 } = D, $ = i => document.getElementById(i), KIND = 'parametric-house';
const pct = v => n0(v * 100) + ' %', today = () => { const d = new Date(); return [d.getFullYear(), d.getMonth() + 1, d.getDate()].map(v => String(v).padStart(2, '0')).join('-') };
const size = () => { const p = D.now().params; return `${f1(p.length)}x${f1(p.width)}` }, fileName = (what, end) => `house ${size()} ${what}.${end}`.replace(/\s+/g, ' ');

const project = () => { const [settings, plan] = D.settings(); return JSON.stringify({ kind: KIND, version: 1, plan, settings }, null, 1) };
function open(text) {                                               // returns what went wrong, or an empty string
  let o; try { o = JSON.parse(text) } catch { return 'This is not a project file: it cannot be read as JSON.' }
  if (!o || typeof o !== 'object' || Array.isArray(o)) return 'This is not a project file.';
  const s = o.kind === KIND ? o.settings : o;                         // settings copied with "Copy settings" work too
  if (o.kind === KIND && o.version > 1) return 'This project was saved by a newer version of the program.';
  if (!s || typeof s !== 'object' || !('length' in s && 'width' in s)) return 'This is not a project file: it has no house in it.';
  if (!D.ready()) return 'The calculation engine is still starting. Try again in a moment.';
  D.load(s, o.kind === KIND ? o.plan : 0); return '';
}

// ---- lists. A comma as decimal mark goes with a semicolon between the columns, as Excel expects in Latvia and most of Europe
function csv(rows) {
  const comma = (1.5).toLocaleString().includes(','), cell = v => typeof v === 'number' ? String(+v.toFixed(2)).replace('.', comma ? ',' : '.') : /[";,\n]/.test(v) ? '"' + v.replace(/"/g, '""') + '"' : v;
  return '\ufeff' + rows.map(r => r.map(v => cell(v ?? '')).join(comma ? ';' : ',')).join('\r\n') + '\r\n';
}
const materials = () => { const R = D.now(); return csv([['Group', 'Item', 'Quantity', 'Unit', 'Pieces', 'Hours', 'Materials, EUR without VAT', 'Weight, kg', 'When'],
  ...R.items.map(i => [i.group, i.name, i.qty, i.unit, i.pieces || '', i.hours, i.cost, i.kg, i.stage === 'now' ? 'now' : 'later'])]) };
function parts() {                                                   // every nail, screw and bracket of the joints, added up
  const all = new Map(); for (const j of D.now().joints) for (const [name, q, price] of j.kit) { const k = name + '|' + price, o = all.get(k) || { name, price, n: 0, where: [] }; o.n += q * j.amount; o.where.push(j.name); all.set(k, o) }
  return [...all.values()].sort((a, b) => a.name.localeCompare(b.name));
}
const fixings = () => csv([['Part', 'Quantity', 'About EUR each, without VAT', 'EUR', 'Used in'], ...parts().map(o => [o.name, Math.ceil(o.n - 1e-6), o.price, o.n * o.price, [...new Set(o.where)].join(', ')])]);

// ---- report
const INKS = '--bg:#fff;--ink:#1b1d1f;--dim:#5b6066;--line:#d9d6d0;--pine:#e9b75f;--pine2:#8a5a12;--wet:#cfe4ef;--floor:#faf3e4;--red:#b3261e;--ins:#f7dc94;--outer:#c9d3dc;--osb:#c98f4e;--stone:#c4c2be;--blue:#1f6f9c;--panel:#f5efe2';
function report(name) {
  const R = D.now(), s = R.structure, all = D.fields(), [st] = D.settings();
  const table = (head, rows, cls = '') => `<table class="${cls}"><thead><tr>${head.map(h => `<th>${esc(h)}</th>`).join('')}</tr></thead><tbody>${rows.map(r => `<tr${r.bold ? ' class="g"' : ''}>${r.map(c => `<td>${esc(c)}</td>`).join('')}</tr>`).join('')}</tbody></table>`;
  const sheet = (v, title) => { const { box, inside, note } = D.sheet(v); return `<figure><h2>${title}</h2><svg viewBox="${box.join(' ')}" role="img" aria-label="${title}">${inside}</svg><figcaption>${esc(note || '')}</figcaption></figure>` };
  const groups = [...new Set(all.map(f => f.group))], bold = (...a) => Object.assign(a, { bold: true });
  const key = [[eur(R.costs.all), 'built by a contractor, with VAT'], [eur(R.costs.own), 'without labour'], [f1(R.net) + ' m²', 'floor area'], [f1(R.footprint) + ' m²', 'footprint'], [n0(R.envelope.heat_m2) + ' kWh/m²', 'heating need a year'], [f1(R.weight / 1000) + ' t', 'weight of the house']];
  let g = ''; const items = R.items.flatMap(i => { const q = R.items.filter(x => x.group === i.group), h = i.group === g ? [] : [bold(i.group, '', n0(q.reduce((a, x) => a + x.hours, 0)), eur(q.reduce((a, x) => a + x.cost, 0)))]; g = i.group; return [...h, [i.name, `${i.qty < 10 ? f1(i.qty) : n0(i.qty)} ${i.unit}`, n0(i.hours), eur(i.cost)]] });
  const sums = [['materials', 'Materials'], ['labour', 'Labour'], ['transport', 'Transport and crane'], ['site', 'Site costs'], ['reserve', 'Reserve'], ['vat', 'VAT'], ['total', 'Total']];
  return `<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><title>${esc(name || 'Timber house ' + size())}</title><style>:root{color-scheme:light;${INKS}}
@page{size:A4;margin:16mm 15mm 18mm}*{box-sizing:border-box;-webkit-print-color-adjust:exact;print-color-adjust:exact}body{margin:0 auto;max-width:180mm;font:10.5pt/1.4 Barlow,"Segoe UI",Arial,sans-serif;color:#1b1d1f;background:#fff}
h1{font-size:25pt;line-height:1.1;margin:0 0 2mm}h2{font-size:14pt;margin:9mm 0 3mm;break-after:avoid}h3{font-size:11pt;margin:5mm 0 1mm;break-after:avoid}p{margin:0 0 2mm}.dim,figcaption{color:#5b6066}
.key{display:grid;grid-template-columns:repeat(3,1fr);gap:4mm;margin:6mm 0;border-top:1.5pt solid;border-bottom:1.5pt solid;padding:4mm 0}.key b{display:block;font-size:17pt;line-height:1.15}
table{width:100%;border-collapse:collapse}th,td{text-align:left;padding:1.1mm 3mm 1.1mm 0;border-bottom:.4pt solid #cfccc6;vertical-align:top}thead{display:table-header-group}tr{break-inside:avoid}.g td{font-weight:700;padding-top:3mm;break-after:avoid}
.num td:nth-child(n+2),.num th:nth-child(n+2){text-align:right;white-space:nowrap}figure{margin:0;break-inside:avoid}figure svg{width:100%;max-height:100mm;display:block}.set{columns:2;column-gap:9mm}.set div{break-inside:avoid;margin-bottom:4mm}.set h3{margin-top:0}.set td:last-child{text-align:right}.joint{break-inside:avoid}td:nth-child(2){white-space:nowrap}.set td:nth-child(2){white-space:normal}.over{color:#b3261e;font-weight:700}ol{margin:1mm 0 0;padding-left:5mm}</style></head><body>
<h1>${esc(name || 'Timber house')}</h1><p>${f1(R.params.length)} × ${f1(R.params.width)} m, ${esc(R.route.name)}: ${esc(R.route.detail)}. Printed ${today()}.</p>
<p><b>Concept stage only.</b> This is not a structural design, an energy certificate or a quote. A certified engineer has to confirm the structure and the joints, and the building authority the permit route.</p>
<div class="key">${key.map(([a, b]) => `<div><b>${esc(a)}</b>${esc(b)}</div>`).join('')}</div>
${R.warnings.length ? `<h2>Open points</h2><ul>${R.warnings.map(w => `<li>${esc(w)}</li>`).join('')}</ul>` : ''}
${sheet('Rooms', 'Floor plan')}${table(['Room', 'Area', 'Target'], R.plan.rooms.map(r => [r.name, f1(r.area) + ' m²', r.target ? f1(r.target) + ' m²' : '']), 'num')}
${sheet('Section', 'Section')}${sheet('Frame', 'Roof frame')}${sheet('Walls', 'Wall frames')}${sheet('Foundation', 'Foundation')}
<h2>Structural checks by hand rules</h2><table><thead><tr><th>Part</th><th>Used</th><th>How</th></tr></thead><tbody>${s.checks.map(c => `<tr><td>${esc(c.name)}</td><td class="${c.use > 1.004 ? 'over' : ''}">${pct(c.use)}</td><td class="dim">${esc(c.how)}</td></tr>`).join('')}</tbody></table>
<h2>Joints</h2>${R.joints.map(j => `<div class="joint"><h3>${esc(j.name)}: ${esc(j.way_name)}</h3><p>${n0(j.amount)} ${esc(j.amount_unit)}, <span class="${j.use > 1.004 ? 'over' : ''}">${pct(j.use)} used</span>. Parts for one ${esc(j.unit_cost || 'joint')}: ${esc(j.kit.map(([n, q]) => `${+q.toFixed(1)} × ${n}`).join('; '))}.</p><ol>${j.build.map(b => `<li>${esc(b)}</li>`).join('')}</ol></div>`).join('')}
<h2>Fixings to buy</h2>${table(['Part', 'Pieces'], parts().map(o => [o.name, n0(Math.ceil(o.n - 1e-6))]), 'num')}
<h2>Cost</h2>${table(['', 'Now', 'Later', 'Together'], sums.map(([k, n]) => (k === 'total' ? bold : Array.of)(n, eur(R.now[k]), eur(R.later[k]), eur(R.now[k] + R.later[k]))), 'num')}<p class="dim">Most prices and all working hours are estimates. Not included: design and permits, plot, road, terrace, fence and loan costs.</p>
<h2>Materials and work</h2>${table(['Item', 'Quantity', 'Hours', 'Materials'], items, 'num')}
<h2>Settings</h2><div class="set">${groups.map(q => `<div><h3>${esc(q)}</h3>${table([], all.filter(f => f.group === q).map(f => [f.label, D.say(f, st[f.key])]))}</div>`).join('')}</div></body></html>`;
}
self.HOUSE = { project, open, materials, fixings, report, fileName, ready: () => D.ready(), desktop: () => { $('file').hidden = true } };

// ---- File menu of the browser page. A published artifact may only save through Claude, and cannot print
const framed = self !== top, say = t => { $('filenote').textContent = t; $('filenote').hidden = !t; clearTimeout(say.t); if (t) say.t = setTimeout(() => say(''), 9000) };
let saver = null; if (framed) Promise.resolve(self.claude?.use?.('downloads')).then(d => saver = d).catch(() => { });
async function give(name, text, type) {
  if (framed) { if (!saver) return say('Saving files is not possible in this view. "Copy settings" still works, and so does the standalone version.'); try { await saver.save({ filename: name, data: text }); say('Saved ' + name) } catch (e) { say(e?.code === 'declined' ? 'Not saved.' : 'The file could not be saved here (' + (e?.code || e?.message || e) + ').') } return }
  const a = document.createElement('a'), url = URL.createObjectURL(new Blob([text], { type })); a.href = url; a.download = name; a.click(); setTimeout(() => URL.revokeObjectURL(url), 30000); say('Saved ' + name + ' to your downloads.');
}
function print() {
  if (framed) return give(fileName('report', 'html'), report(), 'text/html');
  $('paper')?.remove(); const f = document.createElement('iframe'); f.id = 'paper'; f.title = 'Report'; f.style.cssText = 'position:fixed;width:0;height:0;border:0;visibility:hidden'; f.onload = () => { f.contentWindow.focus(); f.contentWindow.print() }; f.srcdoc = report(); document.body.append(f);
}
const DO = { open: () => $('pickfile').click(), save: () => give(fileName('project', 'json'), project(), 'application/json'), materials: () => give(fileName('materials', 'csv'), materials(), 'text/csv'), fixings: () => give(fileName('fixings', 'csv'), fixings(), 'text/csv'), report: print };
$('file').addEventListener('click', e => { const b = e.target.closest('[data-file]'); if (!b) return; $('file').open = false; D.ready() || b.dataset.file === 'open' ? DO[b.dataset.file]() : say('The calculation engine is still starting.') });
document.addEventListener('click', e => { if (!$('file').contains(e.target)) $('file').open = false }); $('file').addEventListener('keydown', e => { if (e.key === 'Escape') { $('file').open = false; $('file').querySelector('summary').focus() } });
const read = async f => { if (!f) return; if (f.size > 1e6) return say('This file is too large to be a project.'); const bad = open(await f.text()); say(bad || 'Opened ' + f.name) };
$('pickfile').addEventListener('change', e => { read(e.target.files[0]); e.target.value = '' });
document.addEventListener('dragover', e => { if (e.dataTransfer?.types.includes('Files')) e.preventDefault() }); document.addEventListener('drop', e => { if (e.dataTransfer?.files.length) { e.preventDefault(); read(e.dataTransfer.files[0]) } });
}
