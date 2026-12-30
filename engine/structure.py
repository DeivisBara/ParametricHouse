"""Approximate frame, wind bracing and foundation to Eurocode 5 ideas. Concept stage: simple spans, one house shape."""
import json, math, os
from . import soil, truss

CAT = json.load(open(os.path.join(os.path.dirname(__file__), "catalogue.json"), encoding="utf-8"))
KMOD, KWIND, G, Q = 0.8, 0.9, 1.35, 1.5
FLOOR_LIVE, FLOOR_DEAD = 2.0, 0.55   # kN/m2, floor without partitions
P = 0.045                            # plate thickness
KDEF, PSI2 = 0.6, 0.3                # creep in service class 1, long-term share of floor load


def strap_strength(size, aw):
    """Design tension of a steel strap: full section, net section at three nail holes, and its end nails."""
    b, t, n = size
    return min(b * t * 250 / 1000, 0.9 * (b - 3 * 4.5) * t * 330 / 1.25 / 1000, n * aw)


def zone(table, pitch):
    """Linear interpolation between pitch angles of EN 1991-1-4 table 7.4."""
    k = sorted(table)
    pitch = min(k[-1], max(k[0], pitch))
    a = max(x for x in k if x <= pitch); b = min(x for x in k if x >= pitch)
    return table[a] if a == b else table[a] + (table[b] - table[a]) * (pitch - a) / (b - a)


def wind_zones(pitch, ratio):
    """Outside pressure coefficients: walls of table 7.1 and duopitch roof of tables 7.4a and 7.4b."""
    k = min(1, max(0, (ratio - 0.25) / 0.75))
    z = dict(A=-1.2, B=-0.8, C=-0.5, D=0.7 + 0.1 * k, E=-0.3 - 0.2 * k)
    z.update(F=zone({5: -1.7, 15: -.9, 30: -.5, 45: 0}, pitch), G=zone({5: -1.2, 15: -.8, 30: -.5, 45: 0}, pitch), H=zone({5: -.6, 15: -.3, 30: -.2, 45: 0}, pitch), Hp=zone({5: 0, 15: .2, 30: .4, 45: .6}, pitch),
             I=zone({5: -.6, 15: -.4, 30: -.4, 45: -.2}, pitch), J=zone({5: -.6, 15: -1.0, 30: -.5, 45: -.3}, pitch), F90=zone({5: -1.6, 15: -1.3, 30: -1.1, 45: -1.1}, pitch), G90=zone({5: -1.3, 15: -1.3, 30: -1.4, 45: -1.4}, pitch),
             H90=zone({5: -.7, 15: -.6, 30: -.8, 45: -.9}, pitch), I90=zone({5: -.6, 15: -.5, 30: -.5, 45: -.5}, pitch))
    return {a: round(b, 2) for a, b in z.items()}


def beam_use(b, h, span, gk, qk, grade="C24", limit=300, psi=PSI2):
    """Utilisation in bending 6.1.6, shear 6.1.7, and deflection 7.2 at once (span/300) and after creep (span/250)."""
    m = CAT["timber"][grade]
    p, w = G * gk + Q * qk, gk + qk
    fd = lambda f: f * KMOD / m["gM"]
    bending = p * span ** 2 / 8 * 1e6 / (b * h * h / 6) / fd(m["fm"])
    shear = 1.5 * p * span / 2 * 1e3 / (0.67 * b * h) / fd(m["fv"])
    sag = 5 * w * (span * 1e3) ** 4 / (384 * m["E"] * b * h ** 3 / 12) / (span * 1e3 / limit)
    lasting = 5 * (gk * (1 + KDEF) + qk * (1 + psi * KDEF)) * (span * 1e3) ** 4 / (384 * m["E"] * b * h ** 3 / 12) / (span * 1e3 / 250)
    return max(bending, shear, sag, lasting)


def beam_how(b, h, span, gk, qk):
    return ("Simple beam, span {:.2f} m, own load {:.2f} and variable load {:.2f} kN/m. Bending M = (1.35g + 1.5q) × L² / 8 = {:.1f} kNm. "
            "The highest of bending, shear, sag at once (span/300) and sag after years (span/250) is shown.").format(span, gk, qk, (G * gk + Q * qk) * span ** 2 / 8)


PATTERNS = {}


def patterns(n):
    """Equal spans of 1 m, 1 kN/m: support moments for load on all spans, every second span, and pairs beside a support."""
    if n not in PATTERNS:
        sets = [[1] * n, [1 - i % 2 for i in range(n)], [i % 2 for i in range(n)]] + [[1 if j in (i, i + 1) or (j < i and (i - j) % 2 == 0) or (j > i + 1 and (j - i - 1) % 2 == 0) else 0 for j in range(n)] for i in range(n - 1)]
        PATTERNS[n] = [(w, [0.0] + (truss.solve([[4.0 if i == j else 1.0 if abs(i - j) == 1 else 0.0 for j in range(n - 1)] for i in range(n - 1)], [-(w[i] + w[i + 1]) / 4 for i in range(n - 1)]) if n > 1 else []) + [0.0]) for w in sets]
    return PATTERNS[n]


def run_through(n, L, g, q):
    """Continuous beam over n equal spans, factored loads g everywhere and q where it hurts most (three-moment equation)."""
    pats = patterns(n)
    M0 = pats[0][1]
    r = dict(hog=0.0, sag=0.0, V=0.0, R=0.0, end=0.0, bow=0.0)
    for w, m in pats:
        W, M = [g + q * a for a in w], [(g * a + q * b) * L * L for a, b in zip(M0, m)]
        left = [W[i] * L / 2 + (M[i + 1] - M[i]) / L for i in range(n)]
        right = [W[i] * L - left[i] for i in range(n)]
        r["hog"] = max(r["hog"], -min(M))
        r["sag"] = max(r["sag"], max(M[i] + left[i] ** 2 / 2 / W[i] if W[i] else 0 for i in range(n)))
        r["V"] = max(r["V"], max(map(abs, left + right)))
        r["R"] = max([r["R"]] + [right[i] + left[i + 1] for i in range(n - 1)])
        r["end"] = max(r["end"], left[0])
        r["bow"] = max(r["bow"], max(5 * W[i] * L ** 4 / 384 + (M[i] + M[i + 1]) * L * L / 16 for i in range(n)))      # times 1 / EI
    return r


def run_use(b, h, L, g, q, n, grade="GL24h"):
    m = CAT["timber"][grade]
    n = min(n, 6)
    f, now, late = run_through(n, L, G * g, Q * q), run_through(n, L, g, q), run_through(n, L, g * (1 + KDEF), q * (1 + 0.2 * KDEF))
    fd, EI = KMOD / m["gM"], m["E"] * b * h ** 3 / 12 / 1e9
    return max(max(f["hog"], f["sag"]) * 1e6 / (b * h * h / 6) / (m["fm"] * fd), 1.5 * f["V"] * 1e3 / (0.67 * b * h) / (m["fv"] * fd), now["bow"] / EI / (L / 300), late["bow"] / EI / (L / 250)), f


def i_rafter(h):
    """Typical I-beam: 60 x 39 mm veneer lumber flanges, 8 mm board web. Real values come from the maker's approval."""
    z = h - 39
    return dict(h=h, EI=2 * 60 * 39 * (z / 2) ** 2 * 13000 / 1e9, Mk=60 * 39 * z * 24 / 1e6, Vk={240: 11.0, 300: 13.0, 360: 14.5, 400: 15.5}[h], z=z)


def i_use(h, L, g, q, psi=0.0):
    s = i_rafter(h)
    w, r = G * g + Q * q, KMOD / 1.3
    sag = lambda v: 5 * v * L ** 4 / 384 / s["EI"]
    return max(w * L * L / 8 / (s["Mk"] * r), w * L / 2 / (s["Vk"] * r), sag(g + q) / (L / 300), sag(g * 1.6 + q * (1 + psi * .6)) / (L / 250))


def pick(sections, use, limit=1):
    for s in sections:
        u = use(*s)
        if u <= limit:
            return tuple(s), u
    return tuple(sections[-1]), u


def kc(depth, length):
    m = CAT["timber"]["C24"]
    lr = length * 1e3 / (depth / math.sqrt(12)) / math.pi * math.sqrt(m["fc0"] / m["E05"])
    k = 0.5 * (1 + 0.2 * max(0, lr - 0.3) + lr * lr)
    return min(1, 1 / (k + math.sqrt(max(0, k * k - lr * lr))))


def column_use(b, h, length, force, moment, kmod):
    """Axial force kN and bending kNm about the strong axis; sheathing or battens hold the weak axis."""
    m = CAT["timber"]["C24"]
    return force * 1e3 / (b * h) / (kc(h, length) * m["fc0"] * kmod / m["gM"]) + moment * 1e6 / (b * h * h / 6) / (m["fm"] * kmod / m["gM"])


def wind_pressure(vb, terrain, z):
    """Peak velocity pressure, kN/m2, EN 1991-1-4."""
    z0, zmin = {"II": (0.05, 2), "III": (0.3, 5)}[terrain]
    z = max(z, zmin)
    kr = 0.19 * (z0 / 0.05) ** 0.07
    vm = kr * math.log(z / z0) * vb
    return (1 + 7 / math.log(z / z0)) * 0.625 * vm * vm / 1000


def wall_frame(length, height, spacing, openings, height2=None):
    """Members of one stud wall as (kind, x, bottom, top). Openings are (centre, width, height, kind)."""
    top = lambda x: (height if height2 is None else height + (height2 - height) * x / length) - 2 * P
    grid = [i * spacing for i in range(int(length / spacing + 1e-6) + 1)]
    if length - grid[-1] > 0.05:
        grid.append(length)
    else:
        grid[-1] = length
    out = []
    spans = [(c - w / 2, c + w / 2, max(0, 2.1 - h) if h < 2 else 0, 2.1) for c, w, h, kind in openings]
    for x in grid:
        hit = next((s for s in spans if s[0] - 0.03 < x < s[1] + 0.03), None)
        if not hit:
            out.append(("stud", x, P, top(x)))
        elif hit[0] + 0.03 < x < hit[1] - 0.03:                     # short studs above and below an opening
            if hit[2] > 0:
                out.append(("cripple", x, P, hit[2] - P))
            if top(x) - hit[3] - 0.2 > 0.05:
                out.append(("cripple", x, hit[3] + 0.2, top(x)))
    for a, b, sill, head in spans:
        for x, s in ((a, -1), (b, 1)):
            out.append(("jack", x + s * P / 2, P, head))
            out.append(("stud", min(length, max(0, x + s * P * 1.5)), P, top(x)))
        out.append(("lintel", a, head, b))                          # x from, level, x to
        if sill:
            out.append(("sill", a, sill, b))
    return out


def solid_parts(length, openings, height):
    """Full-height wall pieces between openings, long enough to work as bracing (at least a quarter of the height)."""
    edges, x = [], 0.0
    for c, w, *_ in sorted(openings):
        edges.append((x, c - w / 2)); x = c + w / 2
    edges.append((x, length))
    return [(a, b) for a, b in edges if b - a >= height / 4]


PART_BRACE = {"t70": 1.5, "t95": 1.5, "s75": 1.0, "s75osb": 3.0, "aac": 0.0, "lwa": 0.0}   # design kN per m of interior wall, assumptions


def inner_bracing(p, segs, doors, wall_h):
    """What interior walls could take in each direction, after taking out the doors."""
    out = dict(x=[], y=[])
    each = PART_BRACE[p["partition"]] if p["int_brace"] == "yes" else 0
    for x1, y1, x2, y2 in segs:
        d = "y" if abs(x1 - x2) < 1e-6 else "x"
        gone = sum(w for x, y, v, w in doors if (v and d == "y" and abs(x - x1) < .02 and y1 <= y <= y2) or (not v and d == "x" and abs(y - y1) < .02 and x1 <= x <= x2))
        L = abs(x2 - x1) + abs(y2 - y1) - gone
        if L >= wall_h / 4 and each:
            out[d].append(dict(line=(x1, y1, x2, y2), length=round(L, 2), capacity=round(L * each * min(1, L / (wall_h / 2)), 2)))
    return out


def bracing(p, walls, qp, wall_h, high, rise, mono, dead_line, inner, zones, gap=0, roof_q=0, closest=150):
    """Racking of the outside walls, EN 1995-1-1 9.2.4.2 method A. On a slab interior walls help. On beams and piles they give way with
    the floor, so they are not counted, and the wall sheets also carry the wall across the gap (m) between beams like a deep beam."""
    from . import fasteners
    L, W = p["length"], p["width"]
    peak = rise if not mono else 0
    from . import variants
    nail_rd, nail_mode = fasteners.sheathing_nail(kind=variants.way("sheet_edge", p)[0])
    aw = fasteners.angle_nail(ts=2.0)[0]
    size = variants.STRAPS[variants.way("strap", p)[0]]
    strap_rd = strap_strength(size, aw)
    side = 0.85 * (zones["D"] - zones["E"])                           # pressure and suction do not peak together, 7.2.2(3)
    mode = p["bracing"]
    out = {}
    for k, length, facade in (("S", L, W), ("N", L, W), ("W", W, L), ("E", W, L)):
        if k in "SN":                                                    # wind on a gable: wall and triangle
            area, roof_push = facade * (wall_h + high) / 4 + facade * peak / 2, 0
        else:
            area, roof_push = facade * (wall_h + high) / 4, facade * peak * max(0.3, zones["Hp"] - zones["I"])
        whole = 1.5 * qp * (side * area + roof_push)
        helpers = inner["x" if k in "SN" else "y"]
        tie = min(sum(w["capacity"] for w in helpers), whole / 3)          # what the joints of interior walls are made for
        helped = 0 if gap else min(sum(w["capacity"] for w in helpers), whole / 3)       # outside walls always keep at least two thirds
        force = (whole - helped) / 2
        h = high if k == "N" else wall_h if k == "S" else (wall_h + high) / 2
        solid = solid_parts(length, walls[k], h)
        nail, each, straps = None, None, 1
        # the wall stands right across the joists' gap; along the ground beams the beam takes half and the supports are about 2.4 m apart
        bridge = 0 if not gap or mode == "strap" else (1.35 * dead_line[k] * gap / 2 if k in "WE" else (1.35 * dead_line[k] + .75 * roof_q) * 2.4 / 4) / h
        if mode in ("corner", "strap"):
            width = 1.2 if mode == "corner" else min(2.4, h)
            parts = [(a, min(b, a + width)) for a, b in solid[:1]] + ([(max(a, b - width), b) for a, b in solid[-1:]] if solid else [])
            if len(solid) == 1 and length < 2 * width:
                parts = solid
        else:
            parts = solid
        eff = sum((b - a) * min(1, (b - a) / (h / 2)) for a, b in parts)
        if mode == "strap":
            for straps in (1, 2):                                        # a second strap on the other face of the studs when one is too weak
                cap = straps * sum(strap_rd * (b - a) / math.hypot(b - a, h) for a, b in parts)
                if cap >= force:
                    break
            each = strap_rd
        else:
            for nail in (n for n in (150, 100, 75, 50) if n <= closest):
                cap = max(0, nail_rd / (nail / 1000) - bridge) * eff
                if cap >= force:
                    break
        full = sum(b - a for a, b in parts)
        lift = max((max(0, force * (b - a) / full * h / (b - a) - 0.9 * dead_line[k] * (b - a) / 2) for a, b in parts), default=0) if full else 0
        out[k] = dict(whole=round(whole, 2), inner=round(helped, 2), tie=round(tie, 2), eff=round(eff, 2), height=round(h, 2), force=round(force, 2), capacity=round(cap, 2), use=round(min(9.99, force / cap), 3) if cap else 9.99, nail=nail, straps=straps, size=size, bridge=round(bridge, 2), flow=round(force / eff + bridge, 2) if eff else 0, nail_rd=round(nail_rd, 3), nail_mode=nail_mode, strap=round(strap_rd, 1),
                      strap_force=round(max((force / straps * (b - a) / full * math.hypot(b - a, h) / (b - a) for a, b in parts), default=0), 2) if mode == "strap" else None,
                      parts=[(round(a, 3), round(b, 3)) for a, b in parts], holddowns=2 * len(parts) if lift > 1 else 0, lift=round(lift, 2))
    return out


def inner_share(p, brace, inner, whole, axis, sides):
    """All walls of one direction move together, so the stiffer ones take more. On piles and pads too, as the 3D model shows. Highest use of the interior walls, with a third added for the uneven parts, as in the 3D model."""
    from . import fasteners, variants
    walls, each = inner[axis], PART_BRACE[p["partition"]]
    if not walls or not each or p["bracing"] == "strap":
        return 0
    f = fasteners.SHEET[variants.way("sheet_edge", p)[0]]
    soft = lambda gt, gap, k, h: 1 / (1 / gt + 2 * gap / k * (1 / 1.2 + 1 / h))              # kN/m for each metre: board shear and slip of its fixings
    out = sum(soft(1.08e6 * .012, brace[k]["nail"] / 1000, f["k"], brace[k]["height"]) * brace[k]["eff"] for k in sides)
    own = soft(.9e6 * .025, .25, 500 if each >= 1.5 else 300, p["height"])
    return 1.33 * whole * own / (out + own * sum(w["length"] for w in walls)) / each


CEILING = {"gypsum": 1.2, "osb": 4.0}                                  # design shear of the ceiling sheet, kN per m, assumptions


def roof_stay(p, raw, L, W, rise, wall_h, qp, zones, n_roof, sp, slope_len, mono, deck, roof_dead, snow):
    """Bracing in the roof plane, EN 1995-1-1 9.2.5: holds squeezed chords sideways and takes the wind on the gable."""
    from . import fasteners
    half = (W if mono else W / 2) / math.cos(math.radians(p["pitch"]))
    if "truss" in raw:
        N = raw["truss"]["ft"]
    else:                                                                # squeezed edge of a bent rafter, 9.36 with kcrit of 6.3.3
        d = raw["rafter"]
        lm = math.sqrt(24 / (0.78 * d["b"] ** 2 * 7400 / (d["h"] * 0.9 * d["span"] * 1e3)))
        kcrit = 0 if d["light"] else 1 if lm <= .75 else 1.56 - .75 * lm if lm <= 1.4 else 1 / lm ** 2
        N = (1 - kcrit) * (G * roof_dead + Q * snow) * sp * d["span"] ** 2 / 8 / (d["h"] / 1000)
    kl = min(1, math.sqrt(15 / (2 * half if not mono else half)))
    hold = kl * n_roof / 2 * N / 50                                    # 9.37 times the length, for each end of the house
    gable = 1.5 * qp * 0.85 * (zones["D"] - zones["E"]) * (W * rise / 2) / 2 * 0.5 if not mono else 0
    F = hold / (1 if mono else 2) + gable / 2
    steps = max(1, round(min(L / 2, half) / sp / 4)) * 4
    run = min(L, steps * sp)
    length = math.hypot(half, run)
    aw = fasteners.angle_nail(ts=2.0)[0]
    from . import variants
    way = variants.way("roof_brace", p)[0]
    size = variants.STRAPS["wide" if way == "wide" else "std"]
    strap = strap_strength(size, aw)
    pull = F * length / run
    pairs = 1 if deck else min(3, max(1, math.ceil(pull / strap)))
    pull /= pairs
    nail_rd, _ = fasteners.sheathing_nail(kind="screw" if way == "screws" else "std")
    flow = 2 * F / half
    screw, mode = fasteners.wood_screw(45, 100, d=5.0, core=3.2, t_gap=22)
    batten = N / 50
    lam = 350 / (45 / math.sqrt(12))
    if way == "nails":
        screw, _, mode = fasteners.ring_nail(45, 120, 3.4, t_gap=27)
    return dict(size=size, way=way, pairs=pairs, force=round(F, 2), hold=round(hold, 2), gable=round(gable, 2), N=round(N, 1), pull=round(pull, 2), strap=round(strap, 1), flow=round(flow, 2), flow_cap=round(nail_rd / 0.15, 2), run=round(run, 2), length=round(length, 2), batten=round(batten, 2), screw=round(screw, 2), mode=mode,
                kz=round(kc(45, 0.35), 3), slender=round(lam), use=round(max(flow / (nail_rd / 0.15) if deck else pull / strap, batten / screw), 3))


def build(p, openings, wall_kg, part_kg, segs, doors):
    """openings: wall letter -> (centre along wall, width, height, kind). part_kg: weight of interior walls, kg per m2 of floor."""
    L, W, pitch = p["length"], p["width"], math.radians(p["pitch"])
    roofing, ins = CAT["roofing"][p["roofing"]], CAT["insulation"][p["ins_roof"]]
    wall_h, full = p["height"] + 0.15 + (0.03 if p["floor_zone"] == "ready" else 0), W * math.tan(math.radians(p["pitch"]))
    mono = p["roof"] == "mono"
    rise = full if mono else full / 2
    high = wall_h + full if mono else wall_h
    warn, checks = [], []

    def check(name, use, how):
        checks.append(dict(name=name, use=round(use, 3), how=how))

    # loads, kN/m2 on plan
    mu = 0.8 if p["pitch"] <= 30 else 0.8 * (60 - p["pitch"]) / 30
    snow = mu * p["snow"]
    roof_dead = (roofing["kg"] / 100 + 0.12) / math.cos(pitch) + 0.25 + p["roof_ins"] / 1000 * ins["kg"] / 100
    wall_dead = wall_kg / 100
    qp = wind_pressure(p["wind"], p["terrain"], wall_h + rise + 0.6)
    zones = wind_zones(p["pitch"], (wall_h + rise) / W)
    base = soil.pad(p["soil"], p["pad_size"]) if p["foundation"] == "pads" else soil.screw_pile(p["soil"], p["pile_type"], p["pile_len"])
    cap = p["support_cap"] if p["cap_mode"] == "own" else base["capacity"]

    # roof members
    sp = p["roof_spacing"] / 1000
    n_roof = math.ceil(L / sp - 1e-6) + 1
    ridge_line, rafter, chord, raw = False, None, None, {}
    slope_len = (W + 2 * p["overhang"]) / math.cos(pitch)
    if mono:
        light = p["rafter_type"] == "ijoist"
        use = lambda s: (lambda b, h: i_use(h, s, roof_dead * sp, snow * sp) if light else beam_use(b, h, s, roof_dead * sp, snow * sp))
        span, sizes = W, CAT["sections"]["irafter" if light else "rafter"]
        rafter, u = pick(sizes, use(span))
        if u > 1:
            ridge_line, span = True, W / 2
            rafter, u = pick(sizes, use(span))
            warn.append("Rafters need a line of support along the middle of the house, so one interior wall or beam becomes load-bearing.")
        check("Rafter {}×{}, {:.1f} m span".format(*rafter, span), u, beam_how(*rafter, span, roof_dead * sp, snow * sp))
        raw["rafter"] = dict(b=rafter[0], h=rafter[1], span=span, g=roof_dead * sp, q=snow * sp, grade="C24", light=light)
        reach = (W / 4 if ridge_line else W / 2) + p["overhang"]
        roof_m3 = n_roof * slope_len * (2 * 60 * 39 + (rafter[1] - 78) * 8 if light else rafter[0] * rafter[1]) / 1e6
    else:
        ceiling = (0.25 + p["roof_ins"] / 1000 * ins["kg"] / 100) * sp
        top, bot = (G * (roof_dead - ceiling / sp) + Q * snow) * sp, G * ceiling
        nodes, bars, react = truss.forces(W, max(0.4, rise), top, bot, p["truss"])
        bays = {k: max(x["length"] for x in bars if x["kind"] == k) for k in ("top", "bottom")}
        bay = bays["top"]
        ft, fb = max(-x["force"] for x in bars if x["kind"] == "top"), max(x["force"] for x in bars if x["kind"] == "bottom")
        plan = bay * math.cos(pitch)
        mt, mb = top * plan ** 2 / (8 if p["truss"] == "king" else 10), bot * bays["bottom"] ** 2 / (8 if bays["bottom"] > .45 * W else 10)
        m24 = CAT["timber"]["C24"]
        tie = lambda b, h: fb * 1e3 / (b * h) / (14.5 * KMOD / m24["gM"]) + mb * 1e6 / (b * h * h / 6) / (m24["fm"] * KMOD / m24["gM"])
        chord, u = pick(CAT["sections"]["chord"], lambda b, h: max(column_use(b, h, bay, ft, mt, KMOD), tie(b, h)), .92)          # a little in reserve: the 3D model finds more in the end trusses
        for x in bars:
            f, area = x["force"], (45 * 95 if x["kind"] == "web" else chord[0] * chord[1])
            x["use"] = column_use(*chord, bay, -f, mt, KMOD) if x["kind"] == "top" else tie(*chord) if x["kind"] == "bottom" else f * 1e3 / area / (14.5 * KMOD / 1.3) if f > 0 else -f * 1e3 / area / (kc(45, x["length"]) * 21 * KMOD / 1.3)
        web = max(x["use"] for x in bars if x["kind"] == "web")
        raw["truss"] = dict(nodes=nodes, bars=bars, reaction=react, top=top, bottom=bot, chord=chord, bay=bay, ft=ft, fb=fb, mt=mt, mb=mb, kc=kc(chord[1], bay), web=web, tie=tie(*chord), comp=column_use(*chord, bay, ft, mt, KMOD), kind=p["truss"], label=truss.KINDS[p["truss"]]["label"], rise=max(0.4, rise))
        check("Truss {}×{}".format(*chord), max(u, web), "Forces from the balance of every joint. Rafter {:.1f} kN compression, ceiling tie {:.1f} kN tension. The truss maker does the real design, including the nail plates.".format(ft, fb))
        reach = W / 2 + p["overhang"]
        roof_m3 = n_roof * ((slope_len + W) * chord[0] * chord[1] + 1.1 * sum(x["length"] for x in bars if x["kind"] == "web") * 45 * 95) / 1e6
    roof_g, roof_q = roof_dead * reach, snow * reach                 # kN per m of long wall
    mid_g, mid_q = (roof_dead * W / 2, snow * W / 2) if ridge_line else (0, 0)

    # walls
    ss = p["stud_spacing"] / 1000
    walls = {"S": wall_frame(L, wall_h, ss, openings["S"]), "N": wall_frame(L, high, ss, openings["N"]),
             "W": wall_frame(W, wall_h, ss, openings["W"], high if mono else None), "E": wall_frame(W, wall_h, ss, openings["E"], high if mono else None)}
    axial, axial_w = (G * roof_g + Q * roof_q) * ss, (G * roof_g + Q * 0.5 * roof_q) * ss
    cw = max(zones["D"] + 0.3, 0.2 - zones["A"])                       # pressure plus inside suction, or corner suction plus inside pressure
    mw = 1.5 * cw * qp * ss * high ** 2 / 8
    u1, u2 = column_use(45, p["stud"], high, axial, 0, KMOD), column_use(45, p["stud"], high, axial_w, mw, KWIND)
    check("Wall stud 45×{}".format(p["stud"]), max(u1, u2), "Roof load {:.1f} kN per stud with buckling = {:.0f} %. With half the snow and wind bending of {:.2f} kNm = {:.0f} %. The higher one counts.".format(axial, u1 * 100, mw, u2 * 100))
    widest = max((o[1] for k in "SN" for o in openings[k]), default=1.0)
    lintel, u = pick(CAT["sections"]["lintel"], lambda b, h: beam_use(b, h, widest + 0.1, roof_g, roof_q))
    check("Widest lintel {}×{}, {:.1f} m".format(*lintel, widest), u, beam_how(*lintel, widest + 0.1, roof_g, roof_q))
    raw["stud"] = dict(b=45, h=p["stud"], length=high, axial=axial, axial_w=axial_w, moment=mw, kc=kc(p["stud"], high), u1=u1, u2=u2, wind=1.5 * cw * qp * ss, cw=cw, spacing=ss, roof_g=roof_g, roof_q=roof_q)
    raw["lintel"] = dict(b=lintel[0], h=lintel[1], span=widest + 0.1, g=roof_g, q=roof_q, grade="C24")
    dead_line = dict(S=roof_g + wall_dead * wall_h, N=roof_g + wall_dead * high, W=wall_dead * (wall_h + rise / 2), E=wall_dead * (wall_h + rise / 2))
    inner = inner_bracing(p, segs, doors, wall_h)
    for closest in (150, 100, 75, 50):                                  # closer nails make the outside walls stiffer, so they relieve the interior ones
        brace = bracing(p, openings, qp, wall_h, high, rise, mono, dead_line, inner, zones, 0 if p["foundation"] == "slab" else W / math.ceil(W / p["max_joist"] - 1e-6), roof_q, closest)
        share = max((inner_share(p, brace, inner, brace[a]["whole"], x, a + c) for a, c, x in (("S", "N", "x"), ("W", "E", "y"))), default=0)
        if share <= 1:
            break
    worst = max(brace, key=lambda k: brace[k]["use"])
    side = dict(S="entrance side", N="back", W="left end", E="right end")
    b = brace[worst]
    check("Wind bracing, " + side[worst], b["use"], "Wind pushes {:.1f} kN into this wall, after the interior walls take their share. {} solid piece{} between openings resist{} {:.1f} kN{}.".format(
        b["force"], len(b["parts"]), "" if len(b["parts"]) == 1 else "s", "s" if len(b["parts"]) == 1 else "", b["capacity"], ", nails every {} mm".format(b["nail"]) if b["nail"] else " with steel straps"))
    if share:
        check("Interior walls, their share of the wind", share, "All walls in one direction move together, so stiff interior walls take more than soft outside ones. Closer nails in the outside boards relieve them, so the tool picks the spacing for this too.")
    # wind lifting the roof, EQU/STR: 0.9 G + 1.5 W. Inside pressure +0.2, and pressure below the eaves equal to the wall
    def lift(c):
        return 1.5 * qp * ((0.2 - c) * W / 2 + (zones["D"] - zones["G90"]) * p["overhang"]) * sp - 0.9 * roof_dead * (W / 2 + p["overhang"]) * sp
    mid_lift, end_lift = lift(zones["H90"]), lift((zones["F90"] + zones["G90"] + zones["H90"]) / 3) * 0.5 + 0.25 * lift(zones["H90"])
    net_lift = max(0, mid_lift, end_lift)
    suction = 1.5 * qp * (0.2 - zones["A"])

    # floor and supports
    res = dict(lines=[], supports=[], joists=0, joist=None, beam=None, support_total=0)
    dead = FLOOR_DEAD + max(0.10, part_kg / 100)
    if p["foundation"] != "slab":
        n_lines = math.ceil(W / p["max_joist"] - 1e-6) + 1
        js = W / (n_lines - 1)
        joist, u = pick(CAT["sections"]["joist"], lambda b, h: beam_use(b, h, js, dead * 0.6, FLOOR_LIVE * 0.6))
        raw["joist"] = dict(b=joist[0], h=joist[1], span=js, g=dead * 0.6, q=FLOOR_LIVE * 0.6, grade="C24")
        check("Floor joist {}×{}, {:.1f} m span".format(*joist, js), u, beam_how(*joist, js, dead * 0.6, FLOOR_LIVE * 0.6))
        loads = []
        for i in range(n_lines):
            edge = i in (0, n_lines - 1)
            trib = js / 2 if edge else js
            g, q = dead * trib + 0.15, FLOOR_LIVE * trib
            if edge:
                g += roof_g + wall_dead * (high if i else wall_h); q = max(q + 0.5 * roof_q, 0.7 * q + roof_q)     # one leading load, EN 1990 6.10
            else:
                g += mid_g; q = max(q + 0.5 * mid_q, 0.7 * q + mid_q)
            loads.append((g, q))
        gable_wall = wall_dead * ((wall_h + high) / 2 + (0 if mono else rise / 2))
        best = None
        flush = p["joist_level"] == "flush"
        for b_, h_ in CAT["sections"]["beam"]:                       # cheapest mix of beam size and supports
            if flush and h_ < joist[1]:
                continue
            total, lines = 0, []
            for i, (g, q) in enumerate(loads):
                trib = js / 2 if i in (0, n_lines - 1) else js
                n = max(2, math.ceil(L / 3.6) + 1)
                while n < 60:
                    s = L / (n - 1)
                    ub, f = run_use(b_, h_, s, g, q, n - 1)                   # the beam runs through over its supports
                    Rend = f["end"] + G * gable_wall * trib
                    R = f["R"] if n > 2 else Rend
                    up = max(R, Rend) / cap
                    if ub <= .92 and up <= 1:
                        break
                    n += 1
                total += n
                lines.append(dict(n=n, spacing=s, load=max(R, Rend), beam_use=ub, support_use=up, total=(G * g + Q * q) * L + 2 * G * gable_wall * trib, g=g, q=q))
            pr = CAT["price"]
            unit = pr["pile_m"] * p["pile_len"] if p["foundation"] == "piles" else pr["pad"]
            unit *= soil.PILES[p["pile_type"]]["price"] if p["foundation"] == "piles" else p["pad_size"] ** 2 / 0.25
            cost = total * unit + n_lines * L * b_ * h_ / 1e6 * pr["gl"]
            if best is None or cost < best[0]:
                best = (cost, (b_, h_), lines)
        _, beam, lines = best
        wb, wl = max(lines, key=lambda l: l["beam_use"]), max(lines, key=lambda l: l["support_use"])
        check("Ground beam {}×{} glulam".format(*beam), wb["beam_use"], "One beam running over {} supports, {:.2f} m apart, with people and snow on the worst mix of spans.".format(wb["n"], wb["spacing"]))
        check("Most loaded {}, {:.0f} kN".format("pile" if p["foundation"] == "piles" else "pad", wl["load"]), wl["support_use"],
              "Line load (1.35 × {:.1f} + 1.5 × {:.1f}) kN/m × {:.2f} m between supports, with the extra that inner supports of a continuous beam take, against {} kN capacity. Supports are added until every one passes.".format(wl["g"], wl["q"], wl["spacing"], cap))
        raw["beam"] = dict(b=beam[0], h=beam[1], span=wb["spacing"], g=wb["g"], q=wb["q"], grade="GL24h", n=wb["n"])
        raw["pile"] = dict(load=wl["load"], capacity=cap, spacing=wl["spacing"], g=wl["g"], q=wl["q"])
        res.update(joist=joist, beam=beam, joists=math.ceil(L / 0.6 - 1e-6) + 1, support_total=round(sum(l["total"] for l in lines), 1),
                   lines=[dict(y=i * js, **{k: round(v, 3) for k, v in l.items()}) for i, l in enumerate(lines)],
                   supports=[(round(j * L / (l["n"] - 1), 3), round(i * js, 3)) for i, l in enumerate(lines) for j in range(l["n"])])
    if p["foundation"] != "slab":
        n_sup = len(res["supports"])
        up_wall = 0.9 * (roof_g + wall_dead * wall_h + dead * W / 4 + 0.15) + min(0, -1.5 * qp * ((0.2 - zones["H90"]) * W / 2 + (zones["D"] - zones["G90"]) * p["overhang"]))
        lines0 = res["lines"][0]
        push = max(brace["S"]["whole"], brace["W"]["whole"]) / n_sup
        frozen = soil.heave(base) if base["kind"] == "pile" and p["soil"] in ("till", "soft", "loose") else 0
        hold = 0.9 * (roof_g + wall_dead * wall_h + dead * W / 4 + .15) * lines0["spacing"] + base["Rtd"]
        base.update(net_up=round(max(0, -up_wall) * lines0["spacing"], 1), push=round(push, 2), heave=round(frozen, 1), hold=round(hold, 1), cap=cap, own=p["cap_mode"] == "own", settle=round(wl["load"] / 1.4 / base["area"] * math.sqrt(base["area"]) * 0.8 / base["E"], 1))
        check("Pile or pad pushed sideways", push / base["Hrd"], "Wind {:.1f} kN shared by {} supports, against {:.1f} kN each from soil and steel.".format(push * n_sup, n_sup, base["Hrd"]))
        if frozen:
            check("Frost lifting a pile", frozen / hold, "Frozen soil grips the tube with {:.0f} kN. The house weight and the plate in unfrozen soil hold {:.0f} kN.".format(frozen, hold))
        if not base["deep"]:
            warn.append("The screw plate sits in soil that can freeze. Use longer piles.")
        if n_sup > 1.2 * L * W / 1.5:
            warn.append("This soil needs a support every metre or so. Consider longer piles, a larger plate or a slab.")
    if not mono and W > 10:
        warn.append("Trusses this wide are outside the easy range. Ask a truss supplier early.")
    if p["pitch"] < roofing["min_pitch"]:
        warn.append("The pitch is low for {}. About {}° or more is usual.".format(roofing["label"].lower(), roofing["min_pitch"]))
    warn += [c["name"] + " is overloaded in this rough check." for c in checks if c["use"] > 1]

    zb = 0.35
    zf = 0.0 if p["foundation"] == "slab" else zb + (max(res["beam"][1], res["joist"][1]) if p["joist_level"] == "flush" else res["beam"][1] + res["joist"][1]) / 1000
    deck = p["roof_brace"] == "deck" or p["roofing"] == "shingle"
    stay = roof_stay(p, raw, L, W, rise, wall_h, qp, zones, n_roof, sp, slope_len, mono, deck, roof_dead, snow)
    check("Roof bracing, " + ("boarded roof" if deck else "steel straps"), stay["use"], "Keeps the rafters upright and takes wind on the gable: {:.1f} kN on each slope at each end.".format(stay["force"]))
    if stay["use"] > 1:
        warn.append("The roof bracing is overloaded in this rough check.")
    side_push = .75 * max(brace[k]["force"] for k in "WE") / W          # the braced roof slopes carry the rest straight to the gables; the 3D model gives them a third to a half
    ceil_cap = CEILING[p["ceil_sheet"]]
    ceil = dict(flow=round(side_push, 2), cap=ceil_cap, use=round(side_push / ceil_cap, 3), moment=round((brace["W"]["whole"] - brace["W"]["inner"]) * L / 8, 1), chord=round((brace["W"]["whole"] - brace["W"]["inner"]) * L / 8 / W, 1))
    check("Ceiling as a stiff sheet", ceil["use"], "Hands three quarters of the push on a long wall to the end walls, the braced roof the rest: {:.2f} kN on each metre of its edge, against {:.1f} kN.".format(side_push, ceil_cap))
    if ceil["use"] > 1:
        warn.append("The ceiling sheet is overloaded by wind. Choose an OSB ceiling.")
    roof_area = (L + 0.6) * slope_len
    res.update(raw=raw, zones=zones, base=base if p["foundation"] != "slab" else None, mid_lift=round(max(0, mid_lift), 2), end_lift=round(max(0, end_lift), 2), suction=round(suction, 2), ceiling_dead=0.25 + p["roof_ins"] / 1000 * ins["kg"] / 100, ridge_line=ridge_line, roof_g=roof_g, roof_q=roof_q, inner=inner, inner_use=round(share, 3), walls=walls, brace=brace, uplift_tie=round(net_lift, 2), lintel=lintel, rafter=rafter, chord=chord, roof_m3=roof_m3, roof_count=n_roof, roof_spacing=sp, mono=mono,
               wall_h=wall_h, high=high, rise=rise, slope_len=slope_len, roof_area=roof_area, wall_gross=(L + W) * (wall_h + high), gables=0 if mono else W * rise,
               zf=round(zf, 3), zb=zb, flush=p["joist_level"] == "flush" and p["foundation"] != "slab", deck=deck, stay=stay, ceil=ceil, light=bool(mono and p["rafter_type"] == "ijoist"),
               diagonals=0 if deck else (4 if mono else 8) * stay["pairs"], diag_len=stay["length"], diag_run=stay["run"],
               snow=snow, roof_dead=roof_dead, qp=qp, wall_dead=wall_dead, floor_load=dead + FLOOR_LIVE, checks=checks, warnings=warn)
    return res
