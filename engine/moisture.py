"""Temperature and dew point through a build-up (Glaser method) for a cold spell."""
import math

INSIDE, OUTSIDE = (20.0, 0.50), (-5.0, 0.80)      # usual winter condensation climate, 90 days


def psat(t):
    a, b = (17.27, 237.3) if t >= 0 else (21.87, 265.5)
    return 610.5 * math.exp(a * t / (b + t))


def dew(p):
    x = math.log(max(1, p) / 610.5)
    t = 237.3 * x / (17.27 - x)
    return t if t >= 0 else 265.5 * x / (21.87 - x)


def profile(layers, rsi, rse=0.04, rh=0.5, cold=-5.0):
    use = []
    for l in layers:
        if l["kind"] == "gap":
            break                                  # a ventilated gap already has outdoor air in it
        use.append(l)
    steps = []                                     # thickness mm, thermal resistance, vapour resistance, name
    for l in use:
        n = 12 if l["mm"] >= 40 else 1
        for _ in range(n):
            steps.append((l["mm"] / n, (l["mm"] / 1000 / l["lam"] if l["lam"] else 0) / n, max(l["sd"], 0.001) / n, l["name"]))
    R, Z = rsi + sum(s[1] for s in steps) + rse, sum(s[2] for s in steps)
    ti, te = INSIDE[0], cold
    pi, pe = rh * psat(ti), OUTSIDE[1] * psat(te)
    x, r, z = 0.0, rsi, 0.0
    pts = []
    for s in [(0, 0, 0, "Inside surface")] + steps:
        x, r, z = x + s[0], r + s[1], z + s[2]
        t = ti - (ti - te) * r / R
        p = pi - (pi - pe) * z / Z
        pts.append(dict(x=round(x, 1), t=round(t, 2), dew=round(dew(p), 2), over=p - psat(t), z=z, ps=psat(t), name=s[3]))
    worst = max(pts[:-1], key=lambda q: q["over"])
    wet = 0.0
    if worst["over"] > 0 and worst["z"] > 0:       # water collected in 90 days at the worst plane, kg/m2
        wet = max(0, 2e-10 * ((pi - worst["ps"]) / worst["z"] - (worst["ps"] - pe) / max(1e-3, Z - worst["z"])) * 90 * 86400)
    return dict(points=[{k: q[k] for k in ("x", "t", "dew", "name")} for q in pts], wet=round(wet, 2), where=worst["name"] if wet > 0.005 else None,
                room_dew=round(dew(pi), 1), cross=next((round(q["x"], 0) for q in pts if q["t"] <= dew(pi)), None), cross_in=next((q["name"] for q in pts if q["t"] <= dew(pi)), None),
                surface=pts[0]["t"], margin=round(min(q["t"] - q["dew"] for q in pts), 1))
