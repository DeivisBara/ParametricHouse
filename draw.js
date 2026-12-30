// Small drawing helpers shared by app.js and views.js.
const D = (() => {
const esc = s => String(s).replace(/[&<>"']/g, c => '&#' + c.charCodeAt() + ';');
const n0 = v => Math.round(v).toLocaleString('en-GB').replace(/,/g, ' '), eur = v => n0(v) + ' €', f1 = v => (+v).toFixed(1);
const how = t => t ? ` data-how="${esc(t)}" tabindex="0"` : '';
const line = (a, b, c, d, s, w, x = '') => `<line x1="${a}" y1="${b}" x2="${c}" y2="${d}" stroke="${s}" stroke-width="${w}" ${x}/>`;
const rect = (x, y, w, h, f, x2 = '') => `<rect x="${x}" y="${y}" width="${Math.max(0, w)}" height="${Math.max(0, h)}" fill="${f}" ${x2}/>`;
const text = (x, y, s, z = .26, x2 = '') => `<text x="${x}" y="${y}" font-size="${z}" text-anchor="middle" fill="var(--ink)" ${x2}>${esc(s)}</text>`;
const poly = (pts, f, x = '') => `<polygon points="${pts.map(q => q.join(',')).join(' ')}" fill="${f}" ${x}/>`;
const arrow = (x, y, dx, dy, c, w = .045) => { const l = Math.hypot(dx, dy) || 1, u = dx / l, v = dy / l, a = Math.min(Math.max(.16, w * 2.4), l * .5), X = x + dx, Y = y + dy; return line(x, y, X - u * a, Y - v * a, c, w) + poly([[X, Y], [X - u * a - v * a * .5, Y - v * a + u * a * .5], [X - u * a + v * a * .5, Y - v * a - u * a * .5]], c) };

function dims(L, W, z) {
  const c = 'var(--dim)', y = W + 1.55; return line(0, y, L, y, c, .015) + line(0, y - .15, 0, y + .15, c, .015) + line(L, y - .15, L, y + .15, c, .015) + rect(L / 2 - .8, y - .2, 1.6, .4, 'var(--bg)') + text(L / 2, y + .09, f1(L) + ' m', z) +
    line(-1.1, 0, -1.1, W, c, .015) + line(-1.22, 0, -.98, 0, c, .015) + line(-1.22, W, -.98, W, c, .015) + rect(-1.3, W / 2 - .7, .4, 1.4, 'var(--bg)') + text(-1.02, W / 2, f1(W) + ' m', z, `transform="rotate(-90 -1.02 ${W / 2})"`);
}

return { esc, n0, eur, f1, how, line, rect, text, poly, arrow, dims, views: {}, pages: {}, ui: { last: {}, sky: 'cloudy', mode3: 'type', clear: 'yes', lcase: 'snow', force: 'model', slice: 'truss', comp: 'tau', axial: 'diagram', bmode: '0', loads: 'yes', jcase: 'weight', windback: 'no', glass: 'no', day: null, show: { roof: true, walls: true, brace: true, inner: true, floor: true, base: true }, date: 'mar', hour: 12, check: '', joint: '', flow: 'weight' } };
})();
