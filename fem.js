// 3D frame and sheet solver. Bars: 12 degrees of freedom, axial, bending both ways, torsion, hinges.
// Boards: every sheet is its own membrane (4-node plane stress elements) that touches the frame only through its nails, which are springs.
// The inside of each board is condensed out exactly, so the house equations stay small and the stresses inside every board come back afterwards.
// Units kN and m. Skyline LDL factorisation, linear statics, and linear buckling by the Lanczos method.
const FEM = (() => {
const sub = (a, b) => [a[0] - b[0], a[1] - b[1], a[2] - b[2]], dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2], cross = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]], unit = a => { const l = Math.hypot(...a); return a.map(v => v / l) };
const ROT = [[4, 5], [10, 11]];
function local(L, S) {                                                     // elastic stiffness, x along the bar, z along the depth
  const k = new Float64Array(144), set = (i, j, v) => { k[i * 12 + j] = v; k[j * 12 + i] = v }, ea = S.E * S.A / L, gj = S.G * S.J / L, y = S.E * S.Iy, z = S.E * S.Iz;
  set(0, 0, ea); set(6, 6, ea); set(0, 6, -ea); set(3, 3, gj); set(9, 9, gj); set(3, 9, -gj);
  for (const [w, r, I, s] of [[2, 4, y, -1], [1, 5, z, 1]]) { const a = 12 * I / L ** 3, b = s * 6 * I / L ** 2, c = 4 * I / L; set(w, w, a); set(w + 6, w + 6, a); set(w, w + 6, -a); set(w, r, b); set(w, r + 6, b); set(w + 6, r, -b); set(w + 6, r + 6, -b); set(r, r, c); set(r + 6, r + 6, c); set(r, r + 6, c / 2) }
  return k;
}
function geometric(L, N) {                                                 // effect of axial force N (tension positive) on stiffness
  const k = new Float64Array(144), set = (i, j, v) => { k[i * 12 + j] = v; k[j * 12 + i] = v }, a = 1.2 * N / L, b = N / 10, c = 2 * N * L / 15, d = -N * L / 30;
  for (const [w, r, s] of [[2, 4, -1], [1, 5, 1]]) { set(w, w, a); set(w + 6, w + 6, a); set(w, w + 6, -a); set(w, r, s * b); set(w, r + 6, s * b); set(w + 6, r, -s * b); set(w + 6, r + 6, -s * b); set(r, r, c); set(r + 6, r + 6, c); set(r, r + 6, d) }
  return k;
}
function hinge(k, rel) {                                                   // T: full local displacements from the ones that stay connected
  if (!rel) return null; const r = [...(rel & 1 ? ROT[0] : []), ...(rel & 2 ? ROT[1] : [])], n = r.length, M = r.map(i => [...r.map(j => k[i * 12 + j]), ...Array.from({ length: 12 }, (_, j) => r.includes(j) ? 0 : -k[i * 12 + j]), ...r.map(j => +(j === i))]);
  for (let i = 0; i < n; i++) { let p = i; for (let q = i; q < n; q++) if (Math.abs(M[q][i]) > Math.abs(M[p][i])) p = q; [M[i], M[p]] = [M[p], M[i]]; const v = M[i][i]; for (let c = i; c < M[i].length; c++) M[i][c] /= v; for (let q = 0; q < n; q++) if (q !== i && M[q][i]) { const f = M[q][i]; for (let c = i; c < M[q].length; c++) M[q][c] -= f * M[i][c] } }
  const T = new Float64Array(144); for (let i = 0; i < 12; i++) if (!r.includes(i)) T[i * 13] = 1; r.forEach((i, q) => { for (let j = 0; j < 12; j++) T[i * 12 + j] = M[q][n + j] });
  return { T, r, inv: M.map(q => q.slice(n + 12)) };
}
const tkt = (T, k) => { const a = new Float64Array(144), o = new Float64Array(144); for (let i = 0; i < 12; i++) for (let m = 0; m < 12; m++) { const v = k[i * 12 + m]; if (v) for (let j = 0; j < 12; j++) a[i * 12 + j] += v * T[m * 12 + j] } for (let i = 0; i < 12; i++) for (let m = 0; m < 12; m++) { const v = T[m * 12 + i]; if (v) for (let j = 0; j < 12; j++) o[i * 12 + j] += v * a[m * 12 + j] } return o };
const turn = (k, R) => { const T = new Float64Array(144); for (let b = 0; b < 4; b++) for (let i = 0; i < 3; i++) for (let j = 0; j < 3; j++) T[(b * 3 + i) * 12 + b * 3 + j] = R[i][j]; return tkt(T, k) };
const toLocal = (R, v) => { const o = new Float64Array(12); for (let b = 0; b < 4; b++) for (let i = 0; i < 3; i++) o[b * 3 + i] = R[i][0] * v[b * 3] + R[i][1] * v[b * 3 + 1] + R[i][2] * v[b * 3 + 2]; return o };
const toGlobal = (R, v) => { const o = new Float64Array(12); for (let b = 0; b < 4; b++) for (let i = 0; i < 3; i++) o[b * 3 + i] = R[0][i] * v[b * 3] + R[1][i] * v[b * 3 + 1] + R[2][i] * v[b * 3 + 2]; return o };
const fixedEnds = (L, q) => [q[0] * L / 2, q[1] * L / 2, q[2] * L / 2, 0, -q[2] * L * L / 12, q[1] * L * L / 12, q[0] * L / 2, q[1] * L / 2, q[2] * L / 2, 0, q[2] * L * L / 12, -q[1] * L * L / 12];

// symmetric matrix stored column by column from its first entry; LDL factors and solves
class Sky {
  constructor(first) { const n = this.n = first.length; this.first = first; this.start = new Float64Array(n + 1); for (let i = 0; i < n; i++) this.start[i + 1] = this.start[i] + i - first[i] + 1; this.K = new Float64Array(this.start[n]) }
  add(i, j, v) { if (i <= j) this.K[this.start[j] + i - this.first[j]] += v }
  factor(what) { const { n, first, start, K } = this; for (let j = 0; j < n; j++) { const mj = first[j], sj = start[j];
      for (let i = mj + 1; i < j; i++) { const mi = first[i], r0 = Math.max(mi, mj); let v = 0, p = start[i] + r0 - mi, q = sj + r0 - mj; for (const e = start[i] + i - mi; p < e; p++, q++) v += K[p] * K[q]; K[sj + i - mj] -= v }
      let d = K[sj + j - mj]; for (let i = mj; i < j; i++) { const q = sj + i - mj, l = K[q] / K[start[i + 1] - 1]; d -= l * K[q]; K[q] = l } if (!(d > 0)) throw Error(`unstable ${what} at ${j}`); K[sj + j - mj] = d } return this }
  solve(f) { const { n, first, start, K } = this, x = Float64Array.from(f); for (let j = 0; j < n; j++) { let v = x[j]; for (let i = first[j], q = start[j]; i < j; i++, q++) v -= K[q] * x[i]; x[j] = v } for (let j = 0; j < n; j++) x[j] /= K[start[j + 1] - 1]; for (let j = n - 1; j >= 0; j--) { const v = x[j]; if (v) for (let i = first[j], q = start[j]; i < j; i++, q++) x[i] -= K[q] * v } return x }
}

// One board. n[i][j]: frame joints on its grid; c[i][j]: 1 where there is board, 0 where a window is cut out.
// hu[i][j], hv[i][j]: nail spacing (mm) on the frame piece along u or v, 0 where there is no timber behind.
const G2 = [[-1, -1], [1, -1], [1, 1], [-1, 1]].map(q => q.map(v => v / Math.sqrt(3)));
function board(m, o) {
  const T = m.types[o.t], nu = o.n.length, nv = o.n[0].length, at = (i, j) => m.nodes[o.n[i][j]], any = []; for (let i = 0; i < nu - 1; i++) for (let j = 0; j < nv - 1; j++) if (o.c[i][j]) any.push([i, j]);
  const [i0, j0] = any[0], O = at(i0, j0), e1 = unit(sub(at(i0 + 1, j0), O)), e3 = unit(cross(e1, sub(at(i0, j0 + 1), O))), e2 = cross(e3, e1), flat = p => [dot(sub(p, O), e1), dot(sub(p, O), e2)];
  const su = Array(nu - 1).fill(1), sv = Array(nv - 1).fill(1); for (const [i, j] of any) { const [p, q, s, t] = [at(i, j), at(i + 1, j), at(i + 1, j + 1), at(i, j + 1)]; su[i] = Math.max(su[i], Math.ceil(Math.hypot(...sub(q, p)) / o.h - .01)); sv[j] = Math.max(sv[j], Math.ceil(Math.max(Math.hypot(...sub(t, p)), Math.hypot(...sub(s, q))) / o.h - .01)) }
  const cu = [0], cv = [0]; su.forEach(v => cu.push(cu.at(-1) + v)); sv.forEach(v => cv.push(cv.at(-1) + v)); const NU = cu.at(-1) + 1, NV = cv.at(-1) + 1, id = new Int32Array(NU * NV).fill(-1), els = [], swap = NU < NV;
  for (const [i, j] of any) for (let a = 0; a < su[i]; a++) for (let b = 0; b < sv[j]; b++) { const p = (cu[i] + a) * NV + cv[j] + b; els.push([p, p + NV, p + NV + 1, p + 1, any.findIndex(q => q[0] === i && q[1] === j)]); for (const k of els.at(-1).slice(0, 4)) id[k] = 0 }
  let cnt = 0; const order = swap ? (f => { for (let v = 0; v < NV; v++) for (let u = 0; u < NU; u++) f(u * NV + v) }) : (f => { for (let k = 0; k < NU * NV; k++) f(k) }); order(k => { if (id[k] === 0) id[k] = cnt++ });
  const X = Array(cnt); for (const [i, j] of any) { const P = [at(i, j), at(i + 1, j), at(i + 1, j + 1), at(i, j + 1)].map(flat); for (let a = 0; a <= su[i]; a++) for (let b = 0; b <= sv[j]; b++) { const s = a / su[i], t = b / sv[j], w = [(1 - s) * (1 - t), s * (1 - t), s * t, (1 - s) * t]; X[id[(cu[i] + a) * NV + cv[j] + b]] ||= [0, 1].map(r => w.reduce((q, v, k) => q + v * P[k][r], 0)) } }
  for (const e of els) for (let k = 0; k < 4; k++) e[k] = id[e[k]];
  const first = new Int32Array(cnt * 2); for (let i = 0; i < cnt * 2; i++) first[i] = i; for (const e of els) { const lo = Math.min(e[0], e[1], e[2], e[3]) * 2; for (let k = 0; k < 4; k++) for (const r of [0, 1]) first[e[k] * 2 + r] = Math.min(first[e[k] * 2 + r], lo) } for (let i = 0; i < cnt; i++) first[2 * i + 1] = Math.min(first[2 * i + 1], 2 * i);
  const nu12 = T.nu, nu21 = nu12 * T.E2 / T.E1, q0 = 1 / (1 - nu12 * nu21), C = [T.E1 * q0, nu12 * T.E2 * q0, T.E2 * q0, T.G].map(v => v * T.t), S = new Sky(first), shape = (P, s, t) => { const d = [[-(1 - t), -(1 - s)], [1 - t, -(1 + s)], [1 + t, 1 + s], [-(1 + t), 1 - s]].map(q => q.map(v => v / 4)), J = [0, 0, 0, 0]; P.forEach((p, k) => { J[0] += d[k][0] * p[0]; J[1] += d[k][0] * p[1]; J[2] += d[k][1] * p[0]; J[3] += d[k][1] * p[1] }); const D = J[0] * J[3] - J[1] * J[2]; return [D, d.map(q => [(J[3] * q[0] - J[1] * q[1]) / D, (J[0] * q[1] - J[2] * q[0]) / D])] };
  for (const e of els) { const P = e.slice(0, 4).map(k => X[k]), k = new Float64Array(64); for (const [s, t] of G2) { const [D, N] = shape(P, s, t); for (let a = 0; a < 4; a++) for (let b = 0; b < 4; b++) { const [ax, ay] = N[a], [bx, by] = N[b]; k[(2 * a) * 8 + 2 * b] += D * (ax * C[0] * bx + ay * C[3] * by); k[(2 * a) * 8 + 2 * b + 1] += D * (ax * C[1] * by + ay * C[3] * bx); k[(2 * a + 1) * 8 + 2 * b] += D * (ay * C[1] * bx + ax * C[3] * by); k[(2 * a + 1) * 8 + 2 * b + 1] += D * (ay * C[2] * by + ax * C[3] * bx) } }
    for (let a = 0; a < 8; a++) for (let b = 0; b < 8; b++) S.add(e[a >> 1] * 2 + (a & 1), e[b >> 1] * 2 + (b & 1), k[a * 8 + b]) }
  // nails: springs between the board and the straight line between two frame joints
  const frame = [], fid = new Map(), F = n => { if (!fid.has(n)) { fid.set(n, frame.length); frame.push(n) } return fid.get(n) }, nail = new Map(), put = (mesh, a, b, w, k, len) => { const q = nail.get(mesh) || { k: 0, len: 0, w: new Map() }; q.k += k; q.len += len; for (const [n, v] of [[a, 1 - w], [b, w]]) if (v > 1e-9) q.w.set(n, (q.w.get(n) || 0) + v * k); nail.set(mesh, q) };
  const lay = (a, b, n, mesh, gap) => { const len = Math.hypot(...sub(m.nodes[b], m.nodes[a])); for (let i = 0; i <= n; i++) { const l = len / n * (i && i < n ? 1 : .5), k = T.k * l / (gap / 1000); put(mesh(i), F(a), F(b), i / n, k, l / (gap / 1000)) } };
  for (let i = 0; i < nu - 1; i++) for (let j = 0; j < nv; j++) if (o.hu[i][j]) lay(o.n[i][j], o.n[i + 1][j], su[i], a => id[(cu[i] + a) * NV + cv[j]], o.hu[i][j]);
  for (let i = 0; i < nu; i++) for (let j = 0; j < nv - 1; j++) if (o.hv[i][j]) lay(o.n[i][j], o.n[i][j + 1], sv[j], b => id[cu[i] * NV + cv[j] + b], o.hv[i][j]);
  const nails = [...nail].map(([mesh, q]) => ({ mesh, k: q.k, count: q.len, w: [...q.w].map(([n, v]) => [n, v / q.k]) })); for (const q of nails) for (const r of [0, 1]) S.add(q.mesh * 2 + r, q.mesh * 2 + r, q.k); S.factor('board');
  const nq = frame.length, Y = [], Kq = new Float64Array(4 * nq * nq); for (let c = 0; c < 2 * nq; c++) { const f = new Float64Array(cnt * 2), fr = c >> 1, r = c & 1; for (const q of nails) { const w = q.w.find(v => v[0] === fr); if (w) f[q.mesh * 2 + r] = q.k * w[1] } Y.push(S.solve(f)) }
  for (const q of nails) for (const [a, wa] of q.w) for (const r of [0, 1]) { for (const [b, wb] of q.w) Kq[(2 * a + r) * 2 * nq + 2 * b + r] += q.k * wa * wb; for (let c = 0; c < 2 * nq; c++) Kq[(2 * a + r) * 2 * nq + c] -= q.k * wa * Y[c][q.mesh * 2 + r] }
  return { o, T, frame, e1, e2, e3, X, els, nails, Y, Kq, nq, cells: any, O, shape };
}

function build(m) {
  const n = m.nodes.length * 6, first = new Int32Array(n); for (let i = 0; i < n; i++) first[i] = i; const boards = (m.boards || []).map(o => board(m, o));
  const reach = ids => { const lo = Math.min(...ids) * 6; for (const a of ids) for (let i = a * 6; i < a * 6 + 6; i++) if (first[i] > lo) first[i] = lo };
  m.bars.forEach(b => reach([b[0], b[1]])); boards.forEach(b => reach(b.frame)); m.links.forEach(l => reach([l[0], l[1]]));
  const S0 = new Sky(first), add = (i, j, v) => S0.add(i, j, v);
  const bars = m.bars.map(([a, b, s, up, rel]) => { const S = m.secs[s], A = m.nodes[a], B = m.nodes[b], d = sub(B, A), L = Math.hypot(...d), x = d.map(v => v / L), u = m.ups[up], z = unit(sub(u, x.map(v => v * dot(u, x)))), y = cross(z, x), R = [x, y, z], k = local(L, S), h = hinge(k, rel), kl = h ? tkt(h.T, k) : k, dof = [...Array(6).keys()].map(i => a * 6 + i).concat([...Array(6).keys()].map(i => b * 6 + i)), kg = turn(kl, R);
    for (let i = 0; i < 12; i++) for (let j = 0; j < 12; j++) add(dof[i], dof[j], kg[i * 12 + j]); return { S, L, R, k, h, dof, a, b } });
  for (const B of boards) { const E = [B.e1, B.e2], N = B.nq * 2; for (let a = 0; a < N; a++) for (let b = 0; b < N; b++) { const v = B.Kq[a * N + b]; if (v) for (let r = 0; r < 3; r++) for (let q = 0; q < 3; q++) add(B.frame[a >> 1] * 6 + r, B.frame[b >> 1] * 6 + q, v * E[a & 1][r] * E[b & 1][q]) } }
  for (const [a, b, ...k] of m.links) k.forEach((v, r) => { const i = a * 6 + r, j = b * 6 + r; add(i, i, v); add(j, j, v); add(Math.min(i, j), Math.max(i, j), -v) });
  for (const [a, ...k] of m.springs) k.forEach((v, r) => add(a * 6 + r, a * 6 + r, v));
  for (let i = 0; i < n; i++) add(i, i, i % 6 < 3 ? 1e-4 : 1e-3);          // keeps free hinges solvable, far too soft to matter
  S0.factor('frame'); const solve = f => S0.solve(f);
  const sets = {}, vec = {}; for (const [name, s] of Object.entries(m.sets)) { const f = new Float64Array(n), q = new Map(); for (const [a, ...v] of s.nodes) v.forEach((w, r) => f[a * 6 + r] += w);
    for (const [i, gx, gy, gz] of s.bars) { const o = q.get(i) || [0, 0, 0]; q.set(i, [o[0] + gx, o[1] + gy, o[2] + gz]) }
    for (const [i, g] of q) { const b = bars[i], l = b.R.map(r => dot(r, g)), e = fixedEnds(b.L, l); let c = e; if (b.h) { c = new Float64Array(12); for (let i = 0; i < 12; i++) for (let j = 0; j < 12; j++) c[j] += b.h.T[i * 12 + j] * e[i] } const G = toGlobal(b.R, c); b.dof.forEach((d, i) => f[d] += G[i]); q.set(i, l) }
    sets[name] = { u: solve(f), q }; vec[name] = f }
  return { m, n, bars, boards, sets, vec, solve };
}

// stresses (N/mm2, tension positive) at the mesh points of one board, force on every nail (kN), and the force the board puts on each frame joint
function membrane(B, u) {
  const { T, X, els, nq, Y, nails } = B, E = [B.e1, B.e2], N = X.length, q = new Float64Array(nq * 2), d = new Float64Array(N * 2); B.frame.forEach((f, i) => { for (const r of [0, 1]) q[2 * i + r] = E[r][0] * u[f * 6] + E[r][1] * u[f * 6 + 1] + E[r][2] * u[f * 6 + 2] }); for (let c = 0; c < nq * 2; c++) { const v = q[c], y = Y[c]; if (v) for (let i = 0; i < N * 2; i++) d[i] += v * y[i] }
  const n12 = T.nu, n21 = n12 * T.E2 / T.E1, q0 = 1 / (1 - n12 * n21) / 1000, s = new Float64Array(N * 3), w = new Float64Array(N), cell = B.cells.map(() => ({ s: [0, 0, 0], A: 0 }));
  for (const e of els) { const P = [0, 1, 2, 3].map(k => X[e[k]]), [D, G] = B.shape(P, 0, 0); let ex = 0, ey = 0, g = 0; for (let k = 0; k < 4; k++) { const a = d[2 * e[k]], b = d[2 * e[k] + 1]; ex += G[k][0] * a; ey += G[k][1] * b; g += G[k][1] * a + G[k][0] * b } const t = [T.E1 * q0 * (ex + n21 * ey), T.E2 * q0 * (ey + n12 * ex), T.G / 1000 * g]; const c = cell[e[4]]; c.A += D; for (let r = 0; r < 3; r++) { c.s[r] += t[r] * D; for (let k = 0; k < 4; k++) s[e[k] * 3 + r] += t[r] * D } for (let k = 0; k < 4; k++) w[e[k]] += D }
  for (let i = 0; i < N; i++) for (let r = 0; r < 3; r++) s[i * 3 + r] /= w[i]; for (const c of cell) { c.s = c.s.map(v => v / c.A); c.flow = c.s[2] * T.t * 1000 }
  const F = new Float64Array(nq * 2), pin = nails.map(p => { let a = -d[2 * p.mesh], b = -d[2 * p.mesh + 1]; for (const [n, v] of p.w) { a += v * q[2 * n]; b += v * q[2 * n + 1] } for (const [n, v] of p.w) { F[2 * n] += v * p.k * a; F[2 * n + 1] += v * p.k * b } return { mesh: p.mesh, f: [a, b].map(v => v * p.k / p.count) } });
  const rows = {}; B.cells.forEach(([i, j], k) => { const o = rows[j] ||= [0, 0], c = cell[k]; o[0] += c.flow * c.A; o[1] += c.A }); const flow = Math.max(...Object.values(rows).map(([a, b]) => Math.abs(a / b)));
  return { s, d, cell, pin, F, flow, use: flow / T.cap, nail: Math.max(0, ...pin.map(p => Math.hypot(...p.f))) / T.nail };
}

// one load case: a mix of the solved load sets
function combine(M, mix) {
  const u = new Float64Array(M.n), P = 4, f = new Float64Array(M.n); for (const [k, v] of Object.entries(mix)) if (v) for (let i = 0; i < M.n; i++) { u[i] += v * M.sets[k].u[i]; f[i] += v * M.vec[k][i] }
  const bars = M.bars.map((b, id) => { const q = [0, 0, 0]; for (const [k, v] of Object.entries(mix)) { const l = v && M.sets[k].q.get(id); if (l) for (let i = 0; i < 3; i++) q[i] += v * l[i] }
    const L = b.L, e = fixedEnds(L, q), g = toLocal(b.R, b.dof.map(d => u[d])); if (b.h) { const { T, r, inv } = b.h, o = new Float64Array(12); for (let i = 0; i < 12; i++) for (let j = 0; j < 12; j++) o[i] += T[i * 12 + j] * g[j]; r.forEach((i, a) => r.forEach((j, c) => o[i] += inv[a][c] * e[j])); g.set(o) }
    const F = new Float64Array(12); for (let i = 0; i < 12; i++) { let v = -e[i]; for (let j = 0; j < 12; j++) v += b.k[i * 12 + j] * g[j]; F[i] = v }
    const pts = []; for (let i = 0; i <= P; i++) { const z = i / P, x = z * L, H = [1 - 3 * z * z + 2 * z ** 3, L * (z - 2 * z * z + z ** 3), 3 * z * z - 2 * z ** 3, L * (z ** 3 - z * z)], sag = x * x * (L - x) ** 2 / 24, w = H[0] * g[2] - H[1] * g[4] + H[2] * g[8] - H[3] * g[10] + q[2] * sag / (b.S.E * b.S.Iy), v = H[0] * g[1] + H[1] * g[5] + H[2] * g[7] + H[3] * g[11] + q[1] * sag / (b.S.E * b.S.Iz), a = g[0] + (g[6] - g[0]) * z;
      pts.push({ N: -F[0] - q[0] * x, Vz: F[2] + q[2] * x, Vy: F[1] + q[1] * x, My: F[2] * x + F[4] + q[2] * x * x / 2, Mz: F[1] * x - F[5] + q[1] * x * x / 2, d: [0, 1, 2].map(k => b.R[0][k] * a + b.R[1][k] * v + b.R[2][k] * w) }) }
    if (b.S.strap) for (const p of pts) p.N = Math.max(0, 2 * p.N); return { pts, ends: F } });
  const boards = M.boards.map(b => membrane(b, u));
  const react = M.m.springs.map(([a, ...k]) => k.map((v, r) => -v * u[a * 6 + r])), load = [0, 0, 0]; for (let i = 0; i < M.n; i++) if (i % 6 < 3) load[i % 6] += f[i];
  return { u, bars, boards, react, load };
}

// how many times the case could grow before the frame buckles, and the shapes it would take, the first four
function buckle(M, res, steps = 45) {
  const n = M.n, kg = M.bars.map((b, i) => { const N = b.S.strap ? 0 : res.bars[i].pts[2].N; if (Math.abs(N) < .01) return null; const k = geometric(b.L, N); return turn(b.h ? tkt(b.h.T, k) : k, b.R) });
  const mul = x => { const y = new Float64Array(n); M.bars.forEach((b, e) => { const k = kg[e]; if (k) for (let i = 0; i < 12; i++) { let v = 0; for (let j = 0; j < 12; j++) v += k[i * 12 + j] * x[b.dof[j]]; y[b.dof[i]] -= v } }); return y };
  const V = [], KV = [], al = [], be = [], inner = (a, b) => { let s = 0; for (let i = 0; i < n; i++) s += a[i] * b[i]; return s };
  let f = new Float64Array(n), s = 7; for (let i = 0; i < n; i++) { s = s * 16807 % 2147483647; f[i] = i % 6 < 3 ? s / 2147483647 - .5 : 0 } let v = M.solve(f), nr = Math.sqrt(inner(v, f)); v = v.map(a => a / nr); let kv = f.map(a => a / nr);
  for (let j = 0; j < steps; j++) { V.push(v); KV.push(kv); let kw = mul(v), a = inner(kw, v); al.push(a); let w = M.solve(kw); for (let t = 0; t < 2; t++) for (let i = 0; i < V.length; i++) { const c = inner(w, KV[i]); for (let r = 0; r < n; r++) { w[r] -= c * V[i][r]; kw[r] -= c * KV[i][r] } } const b = Math.sqrt(Math.max(0, inner(w, kw))); if (b < 1e-12) break; be.push(b); v = w.map(x => x / b); kv = kw.map(x => x / b) }
  const m = al.length, A = Array.from({ length: m }, (_, i) => Array.from({ length: m }, (_, j) => i === j ? al[i] : Math.abs(i - j) === 1 ? be[Math.min(i, j)] : 0)), Q = A.map((_, i) => A.map((_, j) => +(i === j)));
  for (let it = 0; it < 60; it++) { let off = 0; for (let p = 0; p < m; p++) for (let q = p + 1; q < m; q++) { const x = A[p][q]; off += x * x; if (Math.abs(x) < 1e-15) continue; const th = (A[q][q] - A[p][p]) / 2 / x, t = Math.sign(th || 1) / (Math.abs(th) + Math.hypot(th, 1)), c = 1 / Math.hypot(t, 1), z = t * c; for (let k = 0; k < m; k++) { const a = A[k][p], b = A[k][q]; A[k][p] = c * a - z * b; A[k][q] = z * a + c * b } for (let k = 0; k < m; k++) { const a = A[p][k], b = A[q][k]; A[p][k] = c * a - z * b; A[q][k] = z * a + c * b } for (let k = 0; k < m; k++) { const a = Q[k][p], b = Q[k][q]; Q[k][p] = c * a - z * b; Q[k][q] = z * a + c * b } } if (off < 1e-22) break }
  const modes = []; for (const k of A.map((_, i) => i).sort((x, y) => A[y][y] - A[x][x]).slice(0, 4)) { if (!(A[k][k] > 1e-9)) break; if (modes.some(q => Math.abs(q.factor * A[k][k] - 1) < 1e-6)) continue; const shape = new Float64Array(n); for (let j = 0; j < m; j++) for (let i = 0; i < n; i++) shape[i] += Q[j][k] * V[j][i]; let mx = 0; for (let i = 0; i < n; i++) if (i % 6 < 3) mx = Math.max(mx, Math.abs(shape[i])); modes.push({ factor: 1 / A[k][k], shape: shape.map(x => x / mx) }) }
  return modes.length ? { ...modes[0], modes } : { factor: Infinity, shape: new Float64Array(n), modes: [] };
}

// share of strength used along one bar, EN 1995-1-1 6.1.7, 6.2.3, 6.2.4 and 6.3.2; steel to EN 1993-1-1 6.2
function used(S, pts, kmod) {
  const f = S.f; if (!f) return null; if (f.steel) return Math.max(...pts.map(p => Math.abs(p.N) / f.Nrd + Math.hypot(p.My, p.Mz) / (f.Mrd || 1e9)));
  const r = kmod / f.gM, kc = (i, l) => { if (!l) return 1; const lr = l / i / Math.PI * Math.sqrt(f.fc / f.E05), k = .5 * (1 + .2 * Math.max(0, lr - .3) + lr * lr); return Math.min(1, 1 / (k + Math.sqrt(Math.max(0, k * k - lr * lr)))) }, A = S.A * 1e6, ky = kc(Math.sqrt(S.Iy / S.A), S.ly), kz = kc(Math.sqrt(S.Iz / S.A), S.lz), Wy = S.Wy * 1e9, Wz = S.Wz * 1e9; let m = 0;
  for (const p of pts) { const my = Math.abs(p.My) * 1e6 / Wy / f.fm, mz = Math.abs(p.Mz) * 1e6 / Wz / f.fm, n = Math.abs(p.N) * 1e3 / A, N = p.N > 0 ? n / f.ft : n / f.fc / Math.min(ky, kz); m = Math.max(m, (N + Math.max(my + .7 * mz, .7 * my + mz)) / r, 1.5 * Math.hypot(p.Vy, p.Vz) * 1e3 / (.67 * A) / f.fv / r) }
  return m;
}
return { build, combine, buckle, used };
})();
if (typeof module !== 'undefined') module.exports = FEM;
