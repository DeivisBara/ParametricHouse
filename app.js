// Interface and drawings only. Every number comes from the Python engine.
{
const $ = i => document.getElementById(i), { esc, n0, eur, f1, how, line, rect, text, poly, arrow, dims } = D;
const CDN = 'https://cdn.jsdelivr.net/pyodide/v314.0.8/full/', KEY = 'parametric-house-2', ui = D.ui;
const FILES = ['__init__.py', 'params.py', 'layout.py', 'structure.py', 'envelope.py', 'quantities.py', 'model.py', 'climate.py', 'energy.py', 'moisture.py', 'systems.py', 'truss.py', 'checks.py', 'joints.py', 'fasteners.py', 'soil.py', 'fem.py', 'fire.py', 'modular.py', 'schedule.py', 'sequence.py', 'variants.py', 'alternatives.py', 'comfort.py', 'furnish.py', 'catalogue.json'];
const TREE = { Plan: ['Rooms', 'Daylight'], Services: ['Heating', 'Ventilation', 'Water', 'Electricity'], Structure: ['3D model', 'Section', 'Frame', 'Walls', 'Foundation', 'Load cases', 'Calculations', 'Joints', 'Fire'], Energy: ['Build-ups', 'Heat balance'], Build: ['Building sequence', 'Programme', 'Construction'], Decide: ['Savings', 'Replace later', 'Influence'] };
const DRAWN = ['Rooms', 'Section', 'Frame', 'Walls', 'Foundation'], TABS = Object.values(TREE).flat(), groupOf = v => Object.keys(TREE).find(g => TREE[g].includes(v));
const NOTES = {
  Rooms: 'Furniture and appliances are drawn at real size with space to use them. Point at a room to see what fits. Dashed outline: edge of the roof.',
  Section: 'Drawn to scale. Arrows show snow and wind load.',
  Frame: 'Yellow: trusses or rafters. Brown: boards joining them. Blue crosses: steel straps on top of the rafters. Thick blue: walls that resist wind.',
  Walls: 'Red: lintels.',
  Foundation: 'Red: piles or pads. Brown: ground beams. Yellow: joists.'};
let schema = [], st = {}, choice = 0, view = 'Rooms', R = null, call = null, last = 'snow', ref = null, refKey = '', refTime = 0, part = 'wall', target = 'cost', rankRun = 0, rankFor = '';
const field = k => schema.find(f => f.key === k);
const save = () => { try { localStorage.setItem(KEY, JSON.stringify({ st, choice, view })) } catch { } };
self.claude?.hot?.snapshot?.(() => ({ st, choice, view }));

// ---- settings panel
const unit = f => f.unit === '%' || f.unit === '°' ? f.unit : f.unit ? ' ' + f.unit : '';
const say = (f, v) => f.type === 'select' ? (f.options.find(o => String(o.value) === String(v)) || {}).label : (f.step < 1 ? +(+v).toFixed(2) : v) + unit(f);
const options = f => f.options.map(o => `<option value="${o.value}">${o.label}</option>`).join('');
function form() {
  const groups = [...new Set(schema.map(f => f.group))];
  $('fields').innerHTML = groups.map((g, i) => `<details ${i ? '' : 'open'}><summary><i>${g}</i><span data-g="${g}"></span></summary>${schema.filter(f => f.group === g).map(f =>
    `<div class="f"><label for="${f.key}"${f.how ? ` data-how="${esc(f.how)}"` : ''}><u>${f.label}</u><output id="o_${f.key}"></output></label>${f.type === 'select' ? `<select id="${f.key}">${options(f)}</select>` : `<input type="range" id="${f.key}" min="${f.min}" max="${f.max}" step="${f.step}">`}</div>`).join('')}</details>`).join('');
}
const BRIEF = { Joints: () => { const n = schema.filter(f => f.group === 'Joints' && st[f.key] !== f.default).length; return n ? `${n} changed` : 'usual ways' }, Size: () => `${f1(st.length)} × ${f1(st.width)} m`, Site: () => `snow ${st.snow}, wind ${st.wind} m/s`, Rooms: () => st.bedrooms + (st.bedrooms === 1 ? ' bedroom' : ' bedrooms'), 'Room plan priorities': () => '', 'Outside walls': () => `${st.stud} mm studs`, Windows: () => say(field('window'), st.window), 'Construction and cost': () => say(field('method'), st.method) };
function sync() {
  for (const f of schema) { $(f.key).value = st[f.key]; $('o_' + f.key).textContent = f.type === 'range' ? say(f, st[f.key]) : '' }
  document.querySelectorAll('[data-g]').forEach(e => { const g = e.dataset.g; e.textContent = BRIEF[g] ? BRIEF[g]() : say(schema.find(f => f.group === g), st[schema.find(f => f.group === g).key]) });
}

const VIEWS = {
  Foundation() {
    const p = R.params, L = p.length, W = p.width, s = R.structure, Y = y => W - y, z = Math.max(.2, L / 46); let g = rect(0, 0, L, W, p.foundation === 'slab' ? 'var(--stone)' : 'none', 'stroke="var(--dim)" stroke-width=".03"');
    if (p.foundation === 'slab') g += text(L / 2, W / 2, `Concrete slab on ${200 + p.under} mm EPS`, .35);
    else {
      for (let i = 0; i < s.joists; i++) { const x = Math.min(L, i * .6); g += line(x, 0, x, W, 'var(--pine)', Math.max(.045, s.joist[0] / 1000)) }
      for (const l of s.lines) g += line(0, Y(l.y), L, Y(l.y), 'var(--pine2)', s.beam[0] / 1000 + .03);
      const per = Object.fromEntries(s.lines.map(l => [l.y.toFixed(2), l]));
      for (const [x, y] of s.supports) { const l = per[y.toFixed(2)] || s.lines[0], h = how(`${n0(l.load)} kN at most in this row, ${n0(l.support_use * 100)} % of capacity. Spacing ${l.spacing.toFixed(2)} m.`); g += p.foundation === 'piles' ? `<circle cx="${x}" cy="${Y(y)}" r=".17" fill="var(--red)" ${h}/>` : rect(x - .2, Y(y) - .2, .4, .4, 'var(--red)', h) }
    }
    return [g + dims(L, W, z), [-1.35, -.4, L + 1.9, W + 2.5]];
  },
  Walls() {
    const p = R.params, L = p.length, W = p.width, s = R.structure, T = s.mono ? s.high : s.wall_h, G = s.mono ? s.high : s.wall_h + s.rise, total = Math.max(L, 2 * W + 1 + 2 * p.overhang), sp = 1 + 2 * p.overhang, gap = 1.1, z = Math.max(.24, total / 55), oh = p.overhang; let g = '';
    const put = (k, name, len, x0, base) => {
      const q = y => base - y, end = k === 'W' || k === 'E', h2 = end && s.mono ? s.high : k === 'N' ? s.high : s.wall_h, h1 = s.mono && k === 'N' ? s.high : s.wall_h, B = s.brace[k];
      for (const [a, b] of B.parts) {
        const ha = h1 + (h2 - h1) * a / len, hb = h1 + (h2 - h1) * b / len, top = Math.min(ha, hb) - .05;
        if (p.bracing === 'strap') g += line(x0 + a, q(.05), x0 + b, q(top), 'var(--blue)', .06) + line(x0 + a, q(top), x0 + b, q(.05), 'var(--blue)', .06);
        else { const n = Math.max(1, Math.round((b - a) / 1.25)), w = (b - a) / n; g += poly([[x0 + a, q(0)], [x0 + b, q(0)], [x0 + b, q(hb)], [x0 + a, q(ha)]], 'var(--osb)', 'fill-opacity=".45"');
          for (let i = 0; i < n; i++) g += rect(x0 + a + i * w, q(top), w, top - .05, 'none', 'stroke="var(--pine2)" stroke-width=".02"') + [.05, w - .05].map(d => line(x0 + a + i * w + d, q(.1), x0 + a + i * w + d, q(top), 'var(--ink)', .035, 'stroke-dasharray=".01 .15" stroke-linecap="round"')).join('') }
        if (B.holddowns) for (const [x, d] of [[a, 1], [b, -1]]) g += poly([[x0 + x, q(0)], [x0 + x + d * .22, q(0)], [x0 + x, q(.35)]], 'var(--red)');
      }
      g += text(x0 + len / 2, base + .42, `${name}: wind ${f1(B.force)} kN, bracing ${f1(B.capacity)} kN` + (B.nail ? `, nails every ${B.nail} mm` : ''), z);
      g += line(x0, q(.022), x0 + len, q(.022), 'var(--pine2)', .045) + line(x0, q(h1) + .05, x0 + len, q(h2) + .05, 'var(--pine2)', .09);
      for (const m of s.walls[k]) { if (m[0] === 'lintel') g += rect(x0 + m[1] - .045, q(m[2] + s.lintel[1] / 1000), m[3] - m[1] + .09, s.lintel[1] / 1000, 'var(--red)'); else if (m[0] === 'sill') g += rect(x0 + m[1], q(m[2]), m[3] - m[1], .045, 'var(--pine2)'); else g += rect(x0 + m[1] - .03, q(m[3]), .06, m[3] - m[2], m[0] === 'cripple' ? 'var(--pine2)' : 'var(--pine)') }
      if (end && !s.mono) { const d = oh * s.rise / (len / 2); g += `<path d="M${x0 - oh} ${q(s.wall_h - d)}L${x0 + len / 2} ${q(s.wall_h + s.rise)}L${x0 + len + oh} ${q(s.wall_h - d)}" fill="none" stroke="var(--ink)" stroke-width=".07"/>` }
      if (end && s.mono) { const d = oh * (s.high - s.wall_h) / len; g += line(x0 - oh, q(s.wall_h - d) - .1, x0 + len + oh, q(s.high + d) - .1, 'var(--ink)', .09) }
    };
    put('S', 'Entrance side', L, (total - L) / 2, s.wall_h); put('N', 'Back', L, (total - L) / 2, s.wall_h + gap + T);
    const b = s.wall_h + gap + T + gap + G; put('W', 'Left end', W, (total - 2 * W - sp) / 2, b); put('E', 'Right end', W, (total - 2 * W - sp) / 2 + W + sp, b);
    return [g, [-1.1, -.3, total + 2.2, b + 1.1]];
  },
  Section() {
    const p = R.params, W = p.width, s = R.structure, la = R.layers, slab = p.foundation === 'slab', t = R.plan.offset, k0 = R.plan.skin, stud = p.stud / 1000, oh = p.overhang, tan = Math.tan(p.pitch * Math.PI / 180); let g = '';
    const clear = .35, bh = slab ? 0 : s.beam[1] / 1000, jh = slab ? 0 : s.joist[1] / 1000, und = p.under / 1000, base = slab ? .3 : s.zf, jz = base - jh, deep = slab ? .5 : p.foundation === 'piles' ? p.pile_len : 1.2, Y = y => -y;
    const R4 = (x, y, w, h, f, x2) => rect(x, Y(y + h), w, h, f, x2);
    g += R4(-2.2, -deep - .3, W + 4.4, deep + .3, 'var(--floor)') + line(-2.2, 0, W + 2.2, 0, 'var(--dim)', .04);
    if (slab) g += R4(-.1, base - .1 - .2 - und, W + .2, .2 + und, 'var(--outer)') + R4(-.05, base - .1, W + .1, .1, 'var(--stone)');
    else {
      for (const l of s.lines) { g += p.foundation === 'piles' ? R4(l.y - .045, -deep, .09, deep + clear, 'var(--red)') + R4(l.y - .16, -deep + .1, .32, .05, 'var(--red)') : R4(l.y - .2, -deep, .4, deep + clear, 'var(--stone)'); }
      g += R4(0, jz, W, jh, 'var(--ins)', 'stroke="var(--pine2)" stroke-width=".03"' + how(`Joists ${s.joist.join('×')} filled with insulation`)); if (und) g += R4(0, jz - und, W, und, 'var(--outer)', 'fill-opacity=".85"'); for (const l of s.lines) g += R4(l.y - .06, clear, .12, bh, 'var(--pine2)', how(`Ground beam ${s.beam.join('×')}. ${s.flush ? 'Joists hang between the beams.' : 'Joists rest on top.'}`));
      g += R4(0, base, W, .022, 'var(--osb)');
    }
    const wall = (x, h, dir) => {                                       // dir +1: outside is towards smaller x
      const at = (d, w, f, x2) => R4(dir > 0 ? x + d : x - d - w, base, w, h, f, x2), outer = +la.wall.find(l => l.kind === 'outer')?.mm / 1000 || 0;
      g += at(0, stud, 'var(--ins)', 'stroke="var(--pine2)" stroke-width=".025"' + how(`Studs 45×${p.stud}, insulation ${p.stud} mm`)); g += at(stud, t - stud, 'var(--osb)');
      if (outer) g += at(-outer, outer, 'var(--outer)', how(`Extra outside insulation ${outer * 1000} mm`)); g += at(-k0, .035, 'var(--ink)');
    };
    wall(0, s.wall_h, 1); wall(W, s.high, -1);
    const top = base + s.wall_h, ins = p.roof_ins / 1000, th = .06; let peak;
    if (!s.mono) {
      const c = s.chord[1] / 1000, surf = x => top + (W / 2 - Math.abs(x - W / 2)) * tan, pts = [[t, top]];
      for (let i = 0; i <= 20; i++) { const x = t + (W - 2 * t) * i / 20; pts.push([x, Math.min(top + ins, surf(x) + .02)]) } pts.push([W - t, top]);
      g += poly(pts.map(q => [q[0], Y(q[1])]), 'var(--ins)', how(`Loose insulation ${p.roof_ins} mm on the ceiling; thinner at the eaves where the roof comes down`));
      for (const q of s.raw.truss.bars) if (q.kind === 'web') { const [u, v] = [s.raw.truss.nodes[q.a], s.raw.truss.nodes[q.b]]; g += line(u[0], Y(top + u[1]), v[0], Y(top + v[1]), 'var(--pine)', .07) }
      g += line(0, Y(top + c / 2), W, Y(top + c / 2), 'var(--pine)', c); for (const d of [-1, 1]) { const e = W / 2 + d * (W / 2 + oh); g += line(W / 2, Y(surf(W / 2) + .03), e, Y(top - oh * tan + .03), 'var(--pine)', c, how(`Truss chord ${s.chord.join('×')}`)) + line(W / 2, Y(surf(W / 2) + .03 + c / 2 + th), e - 0, Y(top - oh * tan + .03 + c / 2 + th), 'var(--ink)', th) }
      peak = surf(W / 2) + .2;
    } else {
      const c = s.rafter[1] / 1000, y = x => top + x * tan; g += line(-oh, Y(y(-oh) + c / 2), W + oh, Y(y(W + oh) + c / 2), 'var(--ins)', c, 'stroke-linecap="butt"') + line(-oh, Y(y(-oh)), W + oh, Y(y(W + oh)), 'var(--pine)', .05) + line(-oh, Y(y(-oh) + c), W + oh, Y(y(W + oh) + c), 'var(--pine)', .05) + line(-oh, Y(y(-oh) + c + .08), W + oh, Y(y(W + oh) + c + .08), 'var(--ink)', th); peak = y(W) + c + .2;
    }
    const roofY = x => s.mono ? top + x * tan + s.rafter[1] / 1000 + .15 : top + (W / 2 - Math.abs(x - W / 2)) * tan + .2, sl = s.snow * .7;
    for (let i = 0; i <= 8; i++) { const x = W * i / 8; g += arrow(x, Y(roofY(x) + sl + .08), 0, sl, 'var(--blue)') } g += text(W / 2, Y(peak + sl + .25), `Snow on the roof ${s.snow.toFixed(2)} kN/m²`, .24);
    const wl = Math.min(1.4, s.qp * 1.8); for (let i = 0; i < 5; i++)g += arrow(-k0 - oh * 0 - .08 - wl, Y(base + .3 + i * (s.wall_h - .5) / 4), wl, 0, 'var(--blue)'); g += text(-1.15, Y(base + s.wall_h * .5) + .05, `Wind ${s.qp.toFixed(2)}`, .22, 'paint-order="stroke" stroke="var(--bg)" stroke-width=".12"');
    const inTop = base + .03 + p.height; g += line(W * .62, Y(base + .03), W * .62, Y(inTop), 'var(--dim)', .02) + text(W * .62 + .55, Y(base + p.height / 2), p.height.toFixed(2) + ' m', .24) + text(W / 2 - .6, Y(base + 1.5), `Inside ${f1(W - 2 * t)} m`, .24);
    if (!slab) g += text(W / 2, Y(-deep) + .25, p.foundation === 'piles' ? `Screw piles ${p.pile_len} m, ${n0(s.base.cap)} kN each` : `Concrete pads, ${n0(s.base.cap)} kN each`, .24);
    g += text(W + 1.3, Y(top - oh * tan - .55), `Overhang ${f1(oh)} m`, .22);
    const y0 = peak + sl + .6; return [g, [-2.2, -y0, W + 4.6, y0 + deep + .45]];
  }
};
// ---- table-like views
const COL = { board: 'var(--stone)', air: 'var(--bg)', ins: 'var(--ins)', osb: 'var(--osb)', foil: 'var(--red)', outer: 'var(--outer)', barrier: 'var(--blue)', gap: 'var(--bg)', clad: 'var(--pine2)', stone: 'var(--stone)', steel: 'var(--dim)' };
const PAGES = {
  'Build-ups'() {
    const ls = R.layers[part], U = R.envelope.U[part], sum = ls.reduce((a, l) => a + Math.max(l.mm, 0), 0), H = 720, w = l => Math.max(l.mm, l.kind === 'foil' || l.kind === 'barrier' ? 5 : 2), tot = ls.reduce((a, l) => a + w(l), 0); let x = 0, g = '';
    for (const l of ls) { const q = w(l); g += rect(x, 0, q, H, COL[l.kind], 'stroke="var(--ink)" stroke-width="1"' + how(`${l.name}, ${l.mm} mm` + (l.lam ? `, conductivity ${l.lam} W/mK` : ''))); if (l.wood) for (let y = 45; y < H; y += l.wood[1]) g += rect(x, y, q, l.wood[0], 'var(--pine)', 'stroke="var(--ink)" stroke-width="1"'); if (l.kind === 'gap') g += arrow(x + q / 2, H * .7, 0, -H * .4, 'var(--blue)', 3).replace(/stroke-width="3"/, 'stroke-width="3"'); x += q }
    const names = { wall: 'Outside wall', roof: 'Roof', floor: 'Floor', partition: 'Interior wall' };
    return `<div class="row">${Object.entries(names).map(([k, n]) => `<button type="button" data-part="${k}" aria-pressed="${k === part}">${n}</button>`).join('')}</div>
      <h3>${names[part]}, ${n0(sum)} mm${U ? `, U-value ${U.toFixed(2)} (limit ${R.envelope.limits[part].toFixed(2)})` : ''}</h3>
      <svg id="bu" viewBox="-4 -4 ${Math.max(tot, 420) + 8} ${H + 8}" style="max-height:300px" role="img" aria-label="Horizontal cut through the layers">${g}</svg>
      ${D.dewChart(R, part, st)}
      <p class="dim" style="font-size:14px">Horizontal cut, inside on the left. ${part === 'wall' ? `The warm side is ${R.envelope.vapour_ratio >= 100 ? 'over 100' : R.envelope.vapour_ratio} times as vapour-tight as the cold side; 5 or more is the usual rule.` : ''}</p>
      ${ls.map((l, i) => { const f = l.key && field(l.key); return `<div class="lay"><i style="background:${COL[l.kind]}"></i>${f && f.type === 'select' ? `<select data-x="${f.key}" id="x_${part}_${i}" aria-label="${esc(f.label)}">${f.options.map(o => `<option value="${o.value}" ${String(o.value) === String(st[f.key]) ? 'selected' : ''}>${esc(f.label)}: ${o.label}</option>`).join('')}</select>` : `<span>${esc(l.name)}</span>`}<b>${l.mm < 1 ? '–' : n0(l.mm) + ' mm'}</b></div>` }).join('')}
      ${({ wall: ['cavity', 'outer', 'vapour', 'bracing'], roof: ['roof_ins', 'ins_roof'], floor: ['under', 'ins_floor'], partition: ['part_ins'] })[part].filter(k => !ls.some(l => l.key === k)).map(k => { const f = field(k); return `<div class="lay"><i></i><select data-x="${k}" id="x_add_${k}" aria-label="${esc(f.label)}">${f.options.map(o => `<option value="${o.value}" ${String(o.value) === String(st[k]) ? 'selected' : ''}>${esc(f.label)}: ${o.label}</option>`).join('')}</select><b>–</b></div>` }).join('')}`;
  },
  Construction() {
    const m = R.methods, best = (k, a) => Math.min(...a.map(x => x[k])), rows = [['total', 'Cost now, with VAT', v => eur(v)], ['weeks', `Weeks of crew work, ${R.params.crew} people`, v => f1(v)], ['site_hours', 'Hours on site', n0], ['shop_hours', 'Hours in the workshop', n0], ['pieces', 'Pieces handled on site', n0], ['lifts', 'Crane lifts', n0], ['heaviest', 'Heaviest piece', (v, x) => `${n0(v)} kg, ${x.heaviest_name}`], ['trucks', 'Truck loads', n0], ['crane_days', 'Crane days', v => v], ['transport', 'Transport and crane', eur]];
    return `<h3>Three ways to build it</h3><div class="scroll"><table><thead><tr><th>House of ${f1(R.weight / 1000)} tonnes</th>${m.map(x => `<th${x.key === R.params.method ? ' style="color:var(--red)"' : ''}>${x.name}</th>`).join('')}</tr></thead><tbody>${rows.map(([k, n, f]) => `<tr><td>${n}</td>${m.map(x => `<td style="${x[k] === best(k, m) && k !== 'shop_hours' ? 'font-weight:700' : ''}"${k === 'total' || k === 'site_hours' ? how(x.how) : ''}>${f(x[k], x)}</td>`).join('')}</tr>`).join('')}</tbody></table></div>
      <p class="dim" style="margin-top:10px">Bold marks the lowest value in each row. ${m.filter(x => x.note).map(x => `${x.name}: ${x.note}`).join(' ')}</p><div class="row" style="margin-top:12px">${m.map(x => `<button type="button" data-method="${x.key}" aria-pressed="${x.key === R.params.method}">${x.name}</button>`).join('')}</div>`;
  },
  Influence() {
    if (!call) return '<p>Waiting for the calculation engine…</p>';
    const I = call('influence', [st, last, choice]), f = field(last), on = new Map(I.nodes.filter(n => Math.abs(n.change) >= .05).map(n => [n.id, n])), cols = [180, 400, 620, 830], pos = {}; let g = '';
    for (let c = 1; c <= 4; c++) { const a = I.nodes.filter(n => n.col === c); a.forEach((n, i) => pos[n.id] = [cols[c - 1], 50 + (i + .5) * 500 / a.length]) }
    const link = (x1, y1, x2, y2, ch, lit) => `<path d="M${x1} ${y1}C${(x1 + x2) / 2} ${y1} ${(x1 + x2) / 2} ${y2} ${x2} ${y2}" fill="none" stroke="${lit ? ch > 0 ? 'var(--red)' : 'var(--blue)' : 'var(--line)'}" stroke-width="${lit ? 1.5 + Math.min(9, 1.6 * Math.sqrt(Math.abs(ch))) : 1}" ${lit ? 'stroke-opacity=".75"' : ''}/>`;
    const edges = I.edges.map(([a, b]) => ({ a, b, lit: on.has(a) && on.has(b) })).sort((x, y) => x.lit - y.lit);
    for (const e of edges) { const [a, b] = [pos[e.a], pos[e.b]]; if (a[0] < b[0]) g += link(a[0] + 150, a[1], b[0], b[1], on.get(e.b)?.change || 0, e.lit); else if (e.lit) g += `<path d="M${a[0] + 150} ${a[1]}c26 0 26 ${b[1] - a[1]} 0 ${b[1] - a[1]}" fill="none" stroke="var(--red)" stroke-width="2"/>` }
    const fed = new Set(edges.filter(e => e.lit).map(e => e.b)); for (const [id, n] of on) if (!fed.has(id)) g += link(120, 300, pos[id][0], pos[id][1], n.change, true);
    g += rect(0, 262, 130, 76, 'var(--ink)', 'rx="6"') + f.label.match(/.{1,17}(\s|$)/g).slice(0, 2).map((w, i) => `<text x="65" y="${285 + i * 17}" text-anchor="middle" font-size="14" font-weight="600" fill="var(--bg)">${esc(w.trim())}</text>`).join('') + `<text x="65" y="326" text-anchor="middle" font-size="12" fill="var(--bg)">${esc((f.type === 'range' ? I.before + ' → ' + say(f, I.after) : 'other option').slice(0, 24))}</text>`;
    for (const n of I.nodes) { const [x, y] = pos[n.id], c = on.get(n.id), d = n.unit === '€' ? 0 : 1; g += `<g${how(`${n.label}: ${(+n.before).toFixed(n.before < 5 ? 2 : d)} → ${(+n.after).toFixed(n.before < 5 ? 2 : d)} ${n.unit}`)}>` + rect(x, y - 21, 150, 42, 'var(--bg)', `rx="6" stroke="${c ? c.change > 0 ? 'var(--red)' : 'var(--blue)' : 'var(--line)'}" stroke-width="${c ? 2 : 1}"`) + `<text x="${x + 75}" y="${y + (c ? -3 : 5)}" text-anchor="middle" font-size="14" fill="${c ? 'var(--ink)' : 'var(--dim)'}">${n.label}</text>` + (c ? `<text x="${x + 75}" y="${y + 14}" text-anchor="middle" font-size="14" font-weight="700" fill="${c.change > 0 ? 'var(--red)' : 'var(--blue)'}">${c.change > 0 ? '+' : '−'}${Math.abs(c.change).toFixed(1)} %</text>` : '') + '</g>' }
    [['Loads and size', 255], ['Members', 475], ['Quantities', 695], ['Results', 905]].forEach(([w, x]) => g += `<text x="${x}" y="26" text-anchor="middle" font-size="14" fill="var(--dim)">${w}</text>`);
    return `<div class="lay" style="grid-template-columns:minmax(0,1fr);border:0"><select id="inkey" aria-label="Setting to test">${schema.map(q => `<option value="${q.key}" ${q.key === last ? 'selected' : ''}>${q.group}: ${q.label}</option>`).join('')}</select></div>
      <p class="dim" style="font-size:14px">What happens when this one setting moves one step from ${esc(say(f, I.before))} to ${esc(say(f, I.after))}. Red goes up, blue goes down, thicker lines mean a bigger change.</p>
      <div class="scroll"><svg id="net" viewBox="0 0 990 560" role="img" aria-label="Network of influences">${g}</svg></div>
      <h3>Which settings matter most</h3><div class="row"><select id="rankfor" aria-label="Result to rank">${[['cost', 'Total cost'], ['heat', 'Heating need'], ['hours', 'Hours on site'], ['weight', 'Weight'], ['sup', 'Number of piles'], ['joints', 'Joints']].map(([k, n]) => `<option value="${k}" ${k === target ? 'selected' : ''}>${n}</option>`).join('')}</select></div><div id="rank" style="margin-top:12px"><p class="dim">Testing every setting…</p></div>`;
  }
};
D.peek = what => moreCache.k === JSON.stringify([st, choice]) ? moreCache[what] : undefined; D.more = what => { if (!call) return null; const k = JSON.stringify([st, choice]); if (moreCache.k !== k) moreCache = { k }; return moreCache[what] ??= call('more', [st, what, choice]) };
D.ready = () => !!call; D.redraw = v => { if (view === v) draw() };
Object.assign(VIEWS, D.views); Object.assign(PAGES, D.pages);
let moreCache = {}; let rankData = [];
function rank() {
  if (view !== 'Influence' || !call) return; const key = JSON.stringify([st, choice, target]), unitOf = { cost: '€', heat: 'kWh/m²', hours: 'h', weight: 't', sup: 'pcs', joints: '' }[target];
  const paint = done => { const a = rankData.filter(x => Math.abs(x.diff) >= .05).sort((x, y) => Math.abs(y.diff) - Math.abs(x.diff)).slice(0, 14), m = Math.max(...a.map(x => Math.abs(x.diff)), 1e-9); if ($('rank')) $('rank').innerHTML = a.map(x => { const f = field(x.key), w = Math.abs(x.diff) / m * 50; return `<div class="two"><span>${esc(f.label)}: ${esc(say(f, x.before))} → ${esc(say(f, x.after))}</span><b>${x.diff > 0 ? '+' : '−'}${Math.abs(x.diff) >= 100 ? n0(Math.abs(x.diff)) : f1(Math.abs(x.diff))} ${unitOf}</b><div><i style="${x.diff > 0 ? 'left:50%' : `right:50%`};width:${w}%;background:${x.diff > 0 ? 'var(--red)' : 'var(--blue)'}"></i></div></div>` }).join('') + (done ? '' : '<p class="dim">Testing the rest…</p>') };
  if (key === rankFor) return paint(true);
  const run = ++rankRun, keys = schema.map(f => f.key).filter(k => !['crew'].includes(k)); let i = 0; rankData = []; rankFor = '';
  const next = () => { if (run !== rankRun || view !== 'Influence') return; rankData.push(...call('ranking', [st, keys.slice(i, i + 3), target, choice])); i += 3; paint(i >= keys.length); if (i < keys.length) setTimeout(next, 10); else rankFor = key }; setTimeout(next, 350);
}

// ---- everything around the drawing
function draw() {
  const drawn = DRAWN.includes(view); $('svgbox').hidden = !drawn; $('note').hidden = !drawn; $('view').hidden = drawn;
  if (drawn) { const [g, box] = VIEWS[view](R); $('svg').setAttribute('viewBox', box.join(' ')); $('svg').innerHTML = g; $('note').textContent = (view === 'Walls' ? D.braceNote(R) + ' ' : '') + NOTES[view]; $('view').innerHTML = '' }
  else { const id = document.activeElement?.id, old = id && $(id); if (old && old.type === 'range' && old.dataset.x && $('view').contains(old) && D.dewUpdate) { D.dewUpdate(R, part, st); return } D.scenes = []; $('view').innerHTML = PAGES[view](R); D.mount3d?.(); if (id && $(id) && $('view').contains($(id))) $(id).focus(); if (view === 'Influence') rank() }
  if (drawn) D.scenes = [];
}
const figures = r => { const s = r.structure, m = r.methods.find(x => x.key === r.params.method); return [
  ['Total cost, with VAT', r.costs.all, eur, r.how.all], ['Without labour', r.costs.own, eur, r.how.own], ['Without labour, finishes and extras', r.costs.shell, eur, r.how.shell], ['Running cost a year', r.bill.total_cost, eur, `All electricity${r.bill.fuel === 'firewood' ? ' and firewood' : ''} at ${r.bill.price.electricity} € a kWh. See Heat balance.`],
  ['Floor area', r.net, v => f1(v) + ' m²', r.how.net], ['Footprint', r.footprint, v => f1(v) + ' m²', r.how.footprint],
  ['Wall studs', s.stud_count, n0, r.how.studs], [s.mono ? 'Rafters' : 'Trusses', s.roof_count, n0, r.how.roof], [r.params.foundation === 'piles' ? 'Screw piles' : r.params.foundation === 'pads' ? 'Pads' : 'Piles (slab)', s.support_count, n0, r.how.supports],   ['Hours on site', m.site_hours, n0, r.how.hours], ['Heating need a year', r.envelope.heat_m2, v => n0(v) + ' kWh/m²', r.envelope.how]] };
function show() {
  const s = R.structure, e = R.envelope, row = (a, b, h) => `<dt${how(h)}>${esc(a)}</dt><dd>${esc(b)}</dd>`;
  const G = groupOf(view); $('tabs').innerHTML = Object.keys(TREE).map(g => `<button type="button" data-t="${TREE[g].includes(ui.last[g]) ? ui.last[g] : TREE[g][0]}" aria-pressed="${g === G}">${g}</button>`).join('');
  $('subs').innerHTML = TREE[G].map(t => `<button type="button" data-t="${t}" aria-pressed="${t === view}">${t}</button>`).join('');
  $('alts').hidden = !['Rooms', 'Daylight', 'Frame', 'Walls', 'Heating', 'Ventilation', 'Water', 'Electricity'].includes(view);
  $('alts').innerHTML = R.plan.options.map((o, i) => `<button type="button" data-c="${i}" aria-pressed="${i === R.plan.choice}"${` data-how="${esc(`Average distances: kitchen to wet rooms ${o.wet_distance} m, entrance to kitchen and bathroom ${o.entry_distance} m, bedroom to bathroom ${o.walk} m. ${o.wall_count} straight interior walls. Lower score is better: ${o.score}.`)}"`}>Plan ${i + 1}: ${o.name.toLowerCase()}<br>${f1(o.wall_length)} m of interior wall</button>`).join('');
  $('route').innerHTML = `<b>${esc(R.route.name)}</b> <span class="dim">${esc(R.route.detail)}. Confirm with the building authority.</span>`;
  const old = ref && figures(ref); $('figs').innerHTML = figures(R).map(([n, v, f, h], i) => { const d = old ? v - old[i][1] : 0, t = Math.abs(d) >= (f === eur ? 1 : .05) ? (d > 0 ? '+' : '−') + f(Math.abs(d)) : ''; return `<div><b>${esc(f(v))}</b><span${how(h)}>${esc(n)}</span><em>${esc(t)}</em></div>` }).join('');
  $('warn').innerHTML = R.warnings.map(w => `<li>${esc(w)}</li>`).join(''); $('warn').hidden = !R.warnings.length;
  const bar = (a, b, w, bad, h) => `<div class="bar ${bad ? 'bad' : ''}"><span${how(h)}>${esc(a)}</span><b>${esc(b)}</b><div><i style="width:${Math.min(100, w)}%"></i></div></div>`;
  const tg = R.plan.rooms.filter(r => r.target); $('sizes').innerHTML = tg.map(r => bar(`${r.name}, target ${r.target} m²`, r.area + ' m²', r.area / r.target * 66, r.area < r.min, `${r.note ? r.note + '. ' : ''}Smallest accepted ${r.min} m². The bar is two-thirds full when the room matches its target.`)).join('');
  $('spare').innerHTML = tg.length ? `<span${how(R.how.spare)}>${R.spare > 5 ? `The house is about <b>${n0(R.spare)} m² larger</b> than your room list needs. That space goes to the living room and bedrooms.` : R.spare < -5 ? `The rooms are about <b>${n0(-R.spare)} m² below</b> your targets in total.` : 'The house size matches your room list.'}</span>` : '';
  $('checks').innerHTML = s.checks.map(c => bar(c.name, n0(c.use * 100) + ' %', c.use * 100, c.use > 1, c.how)).join('');
  const parts = [...e.parts].sort((a, b) => b.value - a.value), mx = parts[0].value; $('heat').innerHTML = parts.map(x => bar(x.name, x.value + ' W/K', x.value / mx * 100, 0, x.how)).join('');
  $('uvals').innerHTML = Object.entries(e.U).map(([k, u]) => row(`U-value, ${k} (limit ${e.limits[k].toFixed(2)})`, u.toFixed(2), k === 'window' ? 'From the chosen glazing' : 'Mean of the upper and lower limit method of ISO 6946, with timber as a cold bridge. See Build-ups for the layers.')).join('');
  $('serv').innerHTML = R.services.rows.map(x => row(x.name, x.value, x.how)).join('');
  const C = [['materials', 'Materials'], ['labour', 'Labour'], ['transport', 'Transport and crane'], ['site', 'Site costs, 8 %'], ['reserve', 'Reserve, 10 %'], ['vat', 'VAT, 21 %'], ['total', 'Total']];
  $('sum').innerHTML = `<thead><tr><th></th><th>Now</th><th>Later</th><th>Together</th></tr></thead><tbody>${C.map(([k, n]) => `<tr${k === 'total' ? ' class="g"' : ''}><td>${n}</td><td>${eur(R.now[k])}</td><td>${eur(R.later[k])}</td><td>${eur(R.now[k] + R.later[k])}</td></tr>`).join('')}<tr><td>For each m² of floor</td><td>${eur(R.now.total / R.net)}</td><td>${eur(R.later.total / R.net)}</td><td>${eur((R.now.total + R.later.total) / R.net)}</td></tr></tbody>`;
  $('sum3').innerHTML = [['Total, built by a contractor', R.costs.all, R.how.all], ['Without labour', R.costs.own, R.how.own], ['Without labour, finishes and extras', R.costs.shell, R.how.shell]].map(([n, v, h]) => `<div><b>${eur(v)}</b><span${how(h)}>${n}</span></div>`).join('');
  let g = ''; $('items').innerHTML = R.items.map(i => { const q = R.items.filter(x => x.group === i.group), h = i.group !== g ? `<tr class="g"><td>${esc(i.group)}</td><td></td><td>${n0(q.reduce((a, x) => a + x.hours, 0))}</td><td>${eur(q.reduce((a, x) => a + x.cost, 0))}</td></tr>` : ''; g = i.group; return h + `<tr><td${how(i.how)}>${esc(i.name)}${i.stage === 'later' ? ' (later)' : ''}</td><td>${i.unit === 'm³' ? i.qty.toFixed(2) : n0(i.qty)} ${i.unit}</td><td>${n0(i.hours)}</td><td>${eur(i.cost)}</td></tr>` }).join('');
  draw();
}

D.now = () => R; D.settings = () => [st, choice]; D.fields = () => schema; D.say = say; let due = 0;
const known = o => { const out = base(); for (const f of schema) { const v = o?.[f.key]; if (v != null && (f.type === 'range' ? Number.isFinite(v) && v >= f.min && v <= f.max : f.options.some(q => q.value === v))) out[f.key] = v } return out };      // only settings that exist, within their limits
D.load = (o, plan) => { ref = R; refKey = ''; st = known(o); choice = Number.isInteger(plan) && plan >= 0 ? plan : 0; run() };
D.sheet = v => { const [inside, box] = VIEWS[v](R); return { inside, box, note: v === 'Walls' ? D.braceNote(R) : v === 'Rooms' ? '' : NOTES[v] } };
function run() { save(); sync(); if (!call || due) return; due = requestAnimationFrame(() => { due = 0; try { R = call('compute', [st, choice]); choice = R.plan.choice; show() } catch (e) { $('status').textContent = 'Calculation failed: ' + e.message; $('status').hidden = false } }) }
function set(key, value) {
  const now = Date.now(); if (key !== refKey || now - refTime > 4000) ref = R; refKey = key; refTime = now;   // figures show the change since this control was picked up
  st[key] = value; last = key; if (key === 'roof') st.pitch = value === 'mono' ? 8 : 22;
  if (['length', 'width', 'bedrooms', 'utility', 'wc', 'store'].includes(key) || /^[wt]_/.test(key)) choice = 0; run();
}
const pick = e => { const f = field(e.target.dataset.x || e.target.id); if (f) set(f.key, f.type === 'range' ? +e.target.value : f.options[e.target.selectedIndex].value) };
$('form').addEventListener('input', pick); $('form').addEventListener('submit', e => e.preventDefault());
$('view').addEventListener('change', e => { if (e.target.id === 'inkey') { last = e.target.value; draw() } else if (e.target.id === 'rankfor') { target = e.target.value; rank() } else if (e.target.dataset.x && e.target.type !== 'range') pick(e) });
$('view').addEventListener('input', e => { if (e.target.dataset.x && e.target.type === 'range') return pick(e); if (e.target.dataset.ui) { ui[e.target.dataset.ui] = e.target.type === 'range' ? +e.target.value : e.target.value; if (e.target.id === 'day') D.dayUpdate(R); else if (e.target.type === 'range' && $('sunsvg')) D.sunUpdate(R); else draw() } });
$('view').addEventListener('click', e => { const ap = e.target.closest('[data-apply]'); if (ap && call) { ref = R; refKey = ''; Object.assign(st, JSON.parse(ap.dataset.apply)); run(); return } const u = e.target.closest('[data-set]'); if (u) { ui[u.dataset.set] = u.dataset.v; draw() } const tg = e.target.closest('[data-toggle]'); if (tg) { ui.show[tg.dataset.toggle] = !ui.show[tg.dataset.toggle]; draw() } const a = e.target.closest('[data-part]'), m = e.target.closest('[data-method]'); if (a) { part = a.dataset.part; draw() } if (m && call) set('method', m.dataset.method) });
for (const n of ['tabs', 'subs']) $(n).addEventListener('click', e => { const b = e.target.closest('[data-t]'); if (b && R) { view = b.dataset.t; ui.last[groupOf(view)] = view; save(); show() } });
$('alts').addEventListener('click', e => { const b = e.target.closest('[data-c]'); if (b && call) { ref = R; refKey = 'plan'; choice = +b.dataset.c; run() } });
const base = () => Object.fromEntries(schema.map(f => [f.key, f.default])), preset = o => () => { ref = R; refKey = ''; st = { ...base(), ...o }; choice = 0; run() };
$('p60').onclick = preset({ length: 7.8, width: 7.2, bedrooms: 2, utility: 'no' }); $('p3').onclick = preset({ length: 12, width: 8.4, bedrooms: 3 }); $('reset').onclick = preset({});
$('fit').onclick = () => { if (!call) return; $('fit').textContent = 'Searching…'; setTimeout(() => { const f = call('smallest', [st]); $('fit').textContent = f ? 'Find the smallest house that fits' : 'Nothing up to 18 × 10.8 m fits'; if (f) { ref = R; refKey = ''; st.length = f.length; st.width = f.width; choice = f.choice; run() } }, 30) };
$('copy').onclick = async () => { try { await navigator.clipboard.writeText(JSON.stringify(st, null, 1)); $('copy').textContent = 'Copied' } catch { $('copy').textContent = 'Copy blocked' } setTimeout(() => $('copy').textContent = 'Copy settings', 1500) };

// ---- explanations on hover, keyboard focus or tap
const tip = $('tip'), hide = () => tip.hidden = true;
const tell = e => { const t = e.target.closest?.('[data-how]'); if (!t) return hide(); tip.textContent = t.dataset.how; tip.hidden = false; const b = t.getBoundingClientRect(), w = tip.offsetWidth, h = tip.offsetHeight, x = e.clientX || b.left, y = e.clientY || b.bottom; tip.style.left = Math.max(8, Math.min(innerWidth - w - 8, x + 12)) + 'px'; tip.style.top = (y + h + 24 > innerHeight ? Math.max(8, y - h - 14) : y + 18) + 'px' };
for (const n of ['pointerover', 'focusin', 'click']) document.addEventListener(n, tell); addEventListener('keydown', e => e.key === 'Escape' && hide()); addEventListener('scroll', hide, { passive: true });

// ---- start
const script = u => new Promise((ok, no) => { const s = document.createElement('script'); s.src = u; s.onload = () => ok(u.replace(/pyodide\.js$/, '')); s.onerror = () => no(Error('could not load ' + u)); document.head.append(s) });
async function boot(kept) {
  let old = kept; if (!old?.st) try { old = JSON.parse(localStorage.getItem(KEY)) } catch { }
  const start = await (await fetch('start.json')).json(); schema = start.schema; st = known(old?.st);
  if (TABS.includes(old?.view)) view = old.view; choice = old?.choice | 0;
  form(); sync(); R = start.result; show(); $('fields').disabled = true;
  try {
    const dir = self.PACKED ? 'pyodide/' : await script('pyodide/pyodide.js').catch(() => script(CDN + 'pyodide.js')), P = await loadPyodide({ indexURL: dir }); P.FS.mkdir('engine');
    await Promise.all(FILES.map(async f => { const r = await fetch('engine/' + f); if (!r.ok) throw Error('engine/' + f + ' is missing'); P.FS.writeFile('engine/' + f, await r.text()) }));
    P.runPython('import sys; sys.path.insert(0, ".")\nfrom engine.model import call'); const c = P.globals.get('call'); call = (n, a) => JSON.parse(c(n, JSON.stringify(a)));
    $('fields').disabled = false; $('status').hidden = true; run();
  } catch (e) { $('status').textContent = 'The calculation engine did not start (' + e.message + '). The page shows the default house.' }
}
const h = self.claude?.hot; h?.ready ? h.ready(boot) : boot(h?.data);
}
