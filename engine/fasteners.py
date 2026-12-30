"""Nails, screws and bolts to EN 1995-1-1 section 8. Units N and mm; results in kN."""
import math

RHO = dict(C24=350, GL24h=385)
GAMMA = 1.3


def bearing(rho, d, bored=False):
    return 0.082 * (1 - 0.01 * d) * rho if bored or d > 8 else 0.082 * rho * d ** -0.3        # 8.15, 8.16, 8.32


def bearing_osb(d, t):
    return 65 * d ** -0.7 * t ** 0.1                                                          # 8.22


def yielding(d, fu=600):
    return 0.3 * fu * d ** 2.6                                                                # 8.14, 8.30


def wood_wood(t1, t2, f1, f2, My, d, rope=0.0, share=0.15):
    """Single shear between two timber parts, 8.6. rope is the withdrawal strength in N."""
    b = f2 / f1
    q = t2 / t1
    base = {
        "wood crushes in the first part": f1 * t1 * d, "wood crushes in the second part": f2 * t2 * d,
        "fastener tilts": f1 * t1 * d / (1 + b) * (math.sqrt(b + 2 * b * b * (1 + q + q * q) + b ** 3 * q * q) - b * (1 + q)),
        "fastener bends in the second part": 1.05 * f1 * t1 * d / (2 + b) * (math.sqrt(2 * b * (1 + b) + 4 * b * (2 + b) * My / (f1 * d * t1 * t1)) - b),
        "fastener bends in the first part": 1.05 * f1 * t2 * d / (1 + 2 * b) * (math.sqrt(2 * b * b * (1 + b) + 4 * b * (1 + 2 * b) * My / (f1 * d * t2 * t2)) - b),
        "fastener bends in both parts": 1.15 * math.sqrt(2 * b / (1 + b)) * math.sqrt(2 * My * f1 * d)}
    out = {k: v + (0 if "crush" in k else min(rope / 4, share * v)) for k, v in base.items()}
    m = min(out, key=out.get)
    return out[m] / 1000, m


def steel_wood(ts, t1, f, My, d, rope=0.0, share=0.5):
    """Single shear, steel plate outside, 8.9 and 8.10, between thin and thick plate."""
    k = min(rope / 4, 1e9)
    add = lambda v: v + min(k, share * v)
    thin = min((0.4 * f * t1 * d, "wood crushes"), (add(1.15 * math.sqrt(2 * My * f * d)), "fastener bends"))
    thick = min((f * t1 * d, "wood crushes"), (add(f * t1 * d * (math.sqrt(2 + 4 * My / (f * d * t1 * t1)) - 1)), "fastener bends once"), (add(2.3 * math.sqrt(My * f * d)), "fastener bends twice"))
    x = min(1, max(0, (ts - 0.5 * d) / (0.5 * d)))
    return (thin[0] + (thick[0] - thin[0]) * x) / 1000, (thick if x > 0.5 else thin)[1]


def steel_wood_steel(t2, f, My, d):
    """Bolt in double shear with thin steel plates outside, per shear plane, 8.12."""
    a, b = 0.5 * f * t2 * d, 1.15 * math.sqrt(2 * My * f * d)
    return min(a, b) / 1000, "wood crushes" if a < b else "bolt bends"


def wood_steel_wood(t1, f, My, d, rope=0.0, share=0.25):
    """Bolt through wood, a steel plate in a slot and wood again, per shear plane, 8.11."""
    out = {"wood crushes": f * t1 * d, "bolt bends once": f * t1 * d * (math.sqrt(2 + 4 * My / (f * d * t1 * t1)) - 1), "bolt bends twice": 2.3 * math.sqrt(My * f * d)}
    out = {k: v + (0 if k == "wood crushes" else min(rope / 4, share * v)) for k, v in out.items()}
    m = min(out, key=out.get)
    return out[m] / 1000, m


def smooth_nail(t1, length, d, kmod=0.9, t_gap=0.0):
    """Round smooth nail, wood to wood: (shear, pull, mode). fax,k = 20e-6 rho^2, 8.25."""
    t2 = length - t1 - t_gap
    v, m = wood_wood(t1, t2, bearing(350, d), bearing(350, d), yielding(d), d, 20e-6 * 350 ** 2 * d * t2)
    return design(v, kmod), design(20e-6 * 350 ** 2 * d * t2 / 1000, kmod), m


def ring_nail(t1, length, d, kmod=0.9, t_gap=0.0, bored=False):
    """Ring nail, wood to wood: (shear, pull, mode)."""
    t2 = length - t1 - t_gap
    pull = anchor_nail_pull(d, t2 - d)
    v, m = wood_wood(t1, t2, bearing(350, d, bored), bearing(350, d, bored), yielding(d), d, pull, .5)
    return design(v, kmod), design(pull / 1000, kmod), m


def head_pull(dh, rho=350, kmod=0.9):
    """Screw head pulled through the wood, 8.40b with 10 N/mm2 for a washer head."""
    return design(10 * dh * dh * (rho / 350) ** .8 / 1000, kmod)


def anchor_nail_pull(d, lef, rho=350):
    return 50e-6 * rho * rho * d * lef                                                        # profiled nail, fax from tests or product class


def screw_pull(d, lef, rho=350, angle=90):
    f = 0.52 * d ** -0.5 * lef ** -0.1 * rho ** 0.8                                           # 8.39
    a = math.radians(angle)
    return f * d * lef * min(d / 8, 1) / (1.2 * math.cos(a) ** 2 + math.sin(a) ** 2)          # 8.38


def design(rk, kmod=0.9):
    return rk * kmod / GAMMA


SHEET = {  # fixings of the boards: name, diameter, length, slip N/mm, price, hours for one, legs
    "std": dict(name="ring nail 2.5×60", d=2.5, length=60, k=300, price=.012, hours=.0021, legs=1),
    "nail28": dict(name="ring nail 2.8×65", d=2.8, length=65, k=328, price=.015, hours=.0021, legs=1),
    "screw": dict(name="screw 3.5×50", d=3.5, length=50, k=393, price=.022, hours=.0045, legs=1),
    "staple": dict(name="staple 1.53×50", d=1.53, length=50, k=76, price=.004, hours=.0009, legs=2)}


def sheathing_nail(t=12, kind="std", kmod=0.9):
    """Design shear of one fixing through OSB into a stud, with the 1.2 of 9.2.4.2(5). A staple set across the grain counts as two nails, 8.4(5)."""
    q = SHEET[kind]
    d = 1.1 * 2.4 if kind == "screw" else q["d"]                             # a screw bends at its thread, 8.7.1(3)
    v, m = wood_wood(t, q["length"] - t, bearing_osb(q["d"], t), bearing(350, d), yielding(d, 800 if kind in ("screw", "staple") else 600), d if kind == "screw" else q["d"])
    return design(v, kmod) * 1.2 * q["legs"], m


def angle_nail(kmod=0.9, d=4.0, length=40, ts=2.5):
    """4x40 anchor nail through a steel angle: (shear, withdrawal), design kN."""
    pen = length - ts
    pull = anchor_nail_pull(d, pen - d)
    v, _ = steel_wood(ts, pen, bearing(350, d), yielding(d), d, pull)
    return design(v, kmod), design(pull / 1000, kmod)


def wood_screw(t1, length, d=6.0, core=3.9, kmod=0.9, t_gap=0.0, rho2=350):
    """Partly threaded screw through one timber into another. t_gap is board between them that is not counted."""
    ef, t2 = 1.1 * core, length - t1 - t_gap
    pull = screw_pull(d, max(1, min(t2, length * 0.6) - d), rho2)
    v, m = wood_wood(t1, t2, bearing(350, ef), bearing(rho2, ef), yielding(ef, 800), ef, pull, 1.0)
    return design(v, kmod), m
