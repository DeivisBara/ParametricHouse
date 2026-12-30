"""Does a drawn joint make sense as real parts? Looks for floating, colliding and badly placed pieces. Used by test_engine.py"""
import math

SOLID = ("wood", "glulam", "osb", "concrete")


def boxes(j):
    return [(p, p["box"]) for p in j["parts"] if "box" in p and not p.get("turn")]


def apart(a, b, c, d):
    """Smallest distance between two straight pieces a-b and c-d."""
    u, v, w = [[q - p for p, q in zip(*s)] for s in ((a, b), (c, d), (c, a))]
    dot = lambda x, y: sum(p * q for p, q in zip(x, y))
    A, B, C, D, E = dot(u, u), dot(u, v), dot(v, v), dot(u, w), dot(v, w)
    den = A * C - B * B
    s = min(1, max(0, (B * E - C * D) / den)) if den > 1e-9 else 0
    t = min(1, max(0, (B * s + E) / C if C else 0))
    s = min(1, max(0, (B * t - D) / A if A else 0))
    return math.dist([p + s * q for p, q in zip(a, u)], [p + t * q for p, q in zip(c, v)])


def inside(b, q, gap=0):
    return all(b[i] - gap <= q[i] <= b[i + 3] + gap for i in range(3))


def faults(j):
    out = []
    B, F = boxes(j), j["fix"]
    # parts: nothing inside anything else, apart from what is made to go there
    for i, (p, a) in enumerate(B):
        if any(a[k + 3] - a[k] <= 0 for k in range(3)):
            out.append("empty part " + p["name"])
        for q, b in B[i + 1:]:
            deep = min(min(a[k + 3], b[k + 3]) - max(a[k], b[k]) for k in range(3))
            kinds = {p["kind"], q["kind"]}
            if deep > 1.6 and "ins" not in kinds and kinds != {"steel"} and not any(w in p["name"] + q["name"] for w in ("Hidden", "cast into", "Hooked")):
                out.append("{} and {} overlap by {:.1f} mm".format(p["name"], q["name"], deep))
    for i, f in enumerate(F):
        a, b, d = f["a"], f["b"], f["d"]
        L = math.dist(a, b)
        way = [(y - x) / L for x, y in zip(a, b)]
        # the point must end in something solid, or a bolt must come out on the far side
        parts = [(p, q) for p, q in B if p["kind"] in SOLID + ("steel",)]
        tip = [y - 3 * w for y, w in zip(b, way)]
        if f["kind"] != "bolt" and j["parts"] and not any("poly" in p for p in j["parts"]) and not any(inside(q, tip) for p, q in parts):
            out.append("{} {} ends in the air".format(f["kind"], [round(v) for v in b]))
        # no two fixings through each other
        for g in F[i + 1:]:
            gap = apart(a, b, g["a"], g["b"]) - (d + g["d"]) / 2
            if gap < .5:
                out.append("{} {} and {} {} touch, gap {:.1f}".format(f["kind"], [round(v) for v in a], g["kind"], [round(v) for v in g["a"]], gap))
        # edge distance across the fixing, at the middle of its way through each piece of wood
        for p, q in parts:
            if p["kind"] not in ("wood", "glulam"):
                continue
            on = [k / 60 for k in range(61) if inside(q, [x + (y - x) * k / 60 for x, y in zip(a, b)])]
            if len(on) < 4:
                continue
            mid = [x + (y - x) * (on[0] + on[-1]) / 2 for x, y in zip(a, b)]
            for k in range(3):
                if abs(way[k]) < .2:
                    e = min(mid[k] - q[k], q[k + 3] - mid[k])
                    if e < (2.2 if f["kind"] == "bolt" else 2.8) * d:
                        out.append("{} {} only {:.0f} mm from the edge of {}, {:.1f} d".format(f["kind"], [round(v) for v in a], e, p["name"], e / d))
    return out
