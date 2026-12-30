"""Typical Latvian soil profiles and foundation resistance to EN 1997-1, Design Approach 2 (A1 + M1 + R2)."""
import math

# layer: thickness m, name, unit weight, undrained strength cu (kPa) or None, friction angle, stiffness E (MPa). Assumed typical values.
SOILS = {
    "till": dict(label="Stiff sandy clay, glacial till", water=1.5, frost=1.12, layers=[(0.3, "Topsoil", 16, 0, 0, 2), (0.9, "Firm sandy clay", 20, 60, 27, 15), (9, "Stiff glacial till", 21, 110, 30, 30)]),
    "sand": dict(label="Medium dense sand", water=1.5, frost=1.34, layers=[(0.3, "Topsoil", 16, None, 0, 2), (9, "Medium dense sand", 18, None, 33, 30)]),
    "loose": dict(label="Loose fine sand, high groundwater", water=0.8, frost=1.34, layers=[(0.3, "Topsoil", 16, None, 0, 2), (9, "Loose fine sand", 17.5, None, 30, 15)]),
    "soft": dict(label="Soft clay below a firm crust", water=1.0, frost=1.12, layers=[(0.3, "Topsoil", 16, 0, 0, 2), (1.2, "Firm crust", 19, 45, 25, 8), (9, "Soft clay", 18, 25, 22, 4)]),
    "peat": dict(label="Peat over sand", water=0.4, frost=0.9, layers=[(1.8, "Peat", 11, 5, 0, 0.5), (9, "Medium dense sand", 18, None, 32, 25)])}
PILES = {"76": dict(label="76 mm tube, 250 mm plate", d=76.1, t=3.6, D=250, tp=8, price=0.88), "89": dict(label="89 mm tube, 300 mm plate", d=88.9, t=4.0, D=300, tp=8, price=1.0),
         "114": dict(label="114 mm tube, 350 mm plate", d=114.3, t=4.5, D=350, tp=10, price=1.4)}
XI, G_BASE, G_SHAFT, G_TENSION, G_PAD = 1.40, 1.1, 1.1, 1.15, 1.4
FY, ABOVE = 235, 0.35


def at(soil, z):
    top = 0.0
    for l in SOILS[soil]["layers"]:
        if z < top + l[0] - 1e-9:
            return l
        top += l[0]
    return SOILS[soil]["layers"][-1]


def stress(soil, z):
    """Vertical effective stress in kPa."""
    s, top, w = 0.0, 0.0, SOILS[soil]["water"]
    for h, _, g, *_ in SOILS[soil]["layers"]:
        b = min(z, top + h)
        if b > top:
            dry = max(0, min(b, w) - top)
            s += dry * g + (b - top - dry) * (g - 10)
        top += h
    return s


def nq(phi):
    p = math.radians(phi)
    return math.exp(math.pi * math.tan(p)) * math.tan(math.pi / 4 + p / 2) ** 2


def friction(soil, z, frost):
    """Unit shaft friction, kPa. Nothing is counted above the frost depth, or in the top metre, which dries out."""
    _, _, _, cu, phi, _ = at(soil, z)
    if z < max(1.0, frost) or phi == 0:
        return 0.0
    if cu is not None:
        return (0.5 if cu > 40 else 0.8) * cu * 0.6                       # adhesion, cut by 40 % for soil stirred by the plate
    return 0.8 * stress(soil, z) * math.tan(math.radians(0.75 * phi)) * 0.6


def screw_pile(soil, kind, length):
    q, s = PILES[kind], SOILS[soil]
    d, D = q["d"] / 1000, q["D"] / 1000
    zb = length - 0.1
    _, name, _, cu, phi, E = at(soil, zb)
    A = math.pi * (D * D) / 4
    sv = stress(soil, zb)
    if cu is not None:
        qb, rule = 9 * cu, "9 × cu = 9 × {:.0f}".format(cu)
    else:
        qb = min(5000, nq(phi) * (1 + math.sin(math.radians(phi))) * sv)
        rule = "Nq × sq × σ'v = {:.1f} × {:.2f} × {:.0f}".format(nq(phi), 1 + math.sin(math.radians(phi)), sv)
    end = max(0, zb - D)                                                  # the plate loosens about one diameter above itself
    n = 40
    dz = end / n if end else 0
    shaft = sum(friction(soil, (i + .5) * dz, s["frost"]) * math.pi * d * dz for i in range(n))
    base = qb * A
    Rcd = base / XI / G_BASE + shaft / XI / G_SHAFT
    # pull-out: soil cylinder on the plate or local failure above it
    cyl = sum((cu2 * 0.5 if (cu2 := at(soil, (i + .5) * dz)[3]) else 0 if cu2 == 0 else 0.7 * stress(soil, (i + .5) * dz) * math.tan(math.radians(at(soil, (i + .5) * dz)[4]))) * math.pi * D * dz for i in range(n))
    Rt = min(cyl + sv * A * 0.9, base * 0.8)
    Rtd = Rt / XI / G_TENSION
    # steel, 1.2 mm lost to rust
    do, t = q["d"] - 2.4, q["t"] - 1.2
    di = do - 2 * t
    As, I = math.pi * (do * do - di * di) / 4, math.pi * (do ** 4 - di ** 4) / 64
    ry = math.sqrt(I / As)
    lam = 2.0 * (ABOVE + 0.5) * 1000 / ry / 93.9
    ph = 0.5 * (1 + 0.49 * (lam - 0.2) + lam * lam)
    chi = min(1, 1 / (ph + math.sqrt(max(0, ph * ph - lam * lam))))
    Nrd = chi * As * FY / 1.0 / 1000
    Mrd = I / (do / 2) * FY / 1e6
    # sideways: rigid-pile resistance after Broms
    _, _, g, cu1, ph1, _ = at(soil, min(1.0, zb))
    if cu1 is None or cu1 == 0 and ph1:
        Kp = math.tan(math.pi / 4 + math.radians(ph1 or 25) / 2) ** 2
        H = 0.5 * (g - 5) * d * zb ** 3 * Kp / (ABOVE + zb)
        fix = 0.8
    else:
        c = max(cu1, 5)
        H = 9 * c * d * max(0.1, zb - 1.5 * d) * 0.3
        fix = 1.5 * d + 0.3
    Hsoil = H / 1.4
    Hrd = min(Hsoil, Mrd / (ABOVE + fix) * 0.8)
    zs = [round(length * i / 24, 3) for i in range(25)]
    return dict(kind="pile", soil=s["label"], layers=[(round(l[0], 2), l[1], l[2], l[3], l[4]) for l in s["layers"]], water=s["water"], frost=s["frost"], length=length, tube=q["d"], wall=q["t"], plate=q["D"], plate_t=q["tp"],
                tip=name, qb=round(qb), rule=rule, base=round(base, 1), shaft=round(shaft, 1), Rcd=round(Rcd, 1), Rtd=round(Rtd, 1), Nrd=round(Nrd, 1), Mrd=round(Mrd, 2), Hrd=round(Hrd, 2), Hsoil=round(Hsoil, 2), arm=round(ABOVE + fix, 2), chi=round(chi, 2),
                area=round(A, 4), E=E, capacity=round(min(Rcd, Nrd, q["tp"] ** 2 / 4 * FY * 2 * A * 1000 / ((q["D"] - q["d"]) / 2) ** 2), 1), deep=length > s["frost"] + 0.2,
                z=zs, stress=[round(stress(soil, z), 1) for z in zs], fs=[round(friction(soil, z, s["frost"]) if z < end else 0, 1) for z in zs])


def heave(pile):
    """Upward grip of frozen soil on the tube, kN: 60 kPa over 70 % of frost depth, a common simplification."""
    return 60 * math.pi * pile["tube"] / 1000 * pile["frost"] * 0.7


def pad(soil, size):
    """Square concrete pad founded below frost, EN 1997-1 annex D."""
    s = SOILS[soil]
    depth = round(math.ceil((s["frost"] + 0.05) * 10) / 10, 1)
    _, name, g, cu, phi, E = at(soil, depth + 0.1)
    q, A = stress(soil, depth), size * size
    if cu is not None:
        qu, rule = (math.pi + 2) * cu * 1.2 + q, "5.14 × cu × 1.2 + σ'v = 5.14 × {:.0f} × 1.2 + {:.0f}".format(cu, q)
    else:
        N = nq(phi)
        Ng = 2 * (N - 1) * math.tan(math.radians(phi))
        qu = q * N * (1 + math.sin(math.radians(phi))) + 0.5 * (g - 10 if depth > s["water"] - size else g) * size * Ng * 0.7
        rule = "σ'v Nq sq + ½ γ' B Nγ sγ, Nq = {:.1f}".format(N)
    R = qu * A / G_PAD
    return dict(kind="pad", soil=s["label"], layers=[(round(l[0], 2), l[1], l[2], l[3], l[4]) for l in s["layers"]], water=s["water"], frost=s["frost"], size=size, depth=depth, tip=name, qb=round(qu), rule=rule, Rcd=round(R, 1), own=round(1.35 * 24 * A * 0.3 + 1.35 * 25 * 0.09 * (depth - .3), 1),
                capacity=round(max(1, R - 1.35 * 24 * A * 0.3 - 1.35 * 25 * 0.09 * (depth - .3)), 1), Rtd=round(0.9 * (24 * A * .3 + (A - .09) * 17 * (depth - .3)), 1), Hrd=round(0.35 * R * .5, 1), area=A, E=E, deep=True)
