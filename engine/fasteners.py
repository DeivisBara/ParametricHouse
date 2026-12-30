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


def anchor_nail_pull(d, lef, rho=350):
    return 50e-6 * rho * rho * d * lef                                                        # profiled nail, fax from tests or product class


def screw_pull(d, lef, rho=350, angle=90):
    f = 0.52 * d ** -0.5 * lef ** -0.1 * rho ** 0.8                                           # 8.39
    a = math.radians(angle)
    return f * d * lef * min(d / 8, 1) / (1.2 * math.cos(a) ** 2 + math.sin(a) ** 2)          # 8.38


def design(rk, kmod=0.9):
    return rk * kmod / GAMMA


def sheathing_nail(t=12, d=2.5, length=60, kmod=0.9):
    """Design shear of one nail through OSB into a stud, with the 1.2 of 9.2.4.2(5)."""
    v, m = wood_wood(t, length - t, bearing_osb(d, t), bearing(350, d), yielding(d), d)
    return design(v, kmod) * 1.2, m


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
