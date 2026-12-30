"""How fast the house cools, air quality, natural draught and daylight across the floor."""
import math
from . import climate
from .structure import CAT


def cooling(p, e, area, part_area, loads, rooms):
    """Heat stored inside the insulation, Wh/K, and the cooling curve T = To + (Ti - To) e^(-t / tau)."""
    q, inn = CAT["partition"][p["partition"]], CAT["inner"][p["inner"]]
    parts = [("Wall and ceiling lining", (area["wall"] * inn["kg"] + area["ceiling"] * 9) * 0.30), ("Interior walls", part_area * q["kg"] * 0.30),
             ("Floor", area["floor"] * (240 * 0.28 if p["foundation"] == "slab" else 15 * 0.45)), ("Furniture and air", area["net"] * 12)]
    C = sum(x[1] for x in parts)
    tau = C / e["H"]
    drop = lambda t, out, k=tau: (20 - out) * (1 - math.exp(-t / k))
    until = lambda T, out: tau * math.log((20 - out) / (T - out)) if out < T else None
    per = []
    for r, w in zip(rooms, loads):
        k = C * r["area"] / max(1, sum(x["area"] for x in rooms)) / (w / 41)
        per.append(dict(name=r["name"], hour=round(drop(1, -5, k), 1), night=round(drop(8, -5, k), 1), day=round(drop(24, -5, k), 1)))
    outs = [("An autumn day", 5), ("A normal winter day", -5), ("The coldest days", -20)]
    return dict(store=[(a, round(b)) for a, b in parts], total=round(C), tau=round(tau, 1), rooms=per,
                cases=[dict(name=n, out=o, hour=round(drop(1, o), 1), night=round(drop(8, o), 1), day=round(drop(24, o), 1), to16=round(until(16, o), 1), to5=round(until(5.001, o), 0) if o < 5 else None, curve=[round(20 - drop(h, o), 2) for h in range(0, 73, 2)]) for n, o in outs])


def air(p, rooms, nets):
    """CO2, moisture, door gaps, ducts and natural draught."""
    if not nets:
        return None
    a, out = nets["air"], []
    people = p["bedrooms"] + 1
    who = dict(master=(2, 13.6, 8, "2 asleep"), bed=(1, 13.6, 8, "1 asleep"), day=(max(2, people), 19, 4, "{} awake".format(max(2, people))))
    for x in a["inlets"]:
        r = rooms[x["room"]]
        n, g, hours, txt = who[r["kind"]]
        flow = x["flow"] * 3.6 if r["kind"] != "day" else a["total"] * 3.6        # bedroom air also passes the living room
        V = r["area"] * p["height"]
        steady = 420 + n * g / flow * 1000
        after = lambda h: 420 + (steady - 420) * (1 - math.exp(-flow / V * h))
        end = after(hours)
        shut = 420 + n * g / (0.1 * V) * 1000 * (1 - math.exp(-0.1 * hours))
        out.append(dict(name=r["name"], who=txt, per=round(x["flow"] / n if r["kind"] != "day" else a["total"] / n, 1), end=round(end, -1), shut=round(shut, -1), hours=hours, curve=[round(after(h * hours / 16)) for h in range(17)], shut_curve=[round(420 + n * g / (0.1 * V) * 1000 * (1 - math.exp(-0.1 * h * hours / 16))) for h in range(17)],
                        grade="good" if end <= 1000 else "acceptable" if end <= 1350 else "poor", gap=round(x["flow"] / 1000 / (0.65 * math.sqrt(2 * 3 / 1.2)) * 1e6 / 900) if r["kind"] != "day" else None))
    # moisture balance for a mean January day
    from .moisture import psat
    te = climate.TEMP[0]
    water = people * 2.3 / 24
    pi = 0.85 * psat(te) + water / (a["total"] * 3.6) * 461.5 * 293
    rh = round(100 * pi / psat(20))
    # draught in one 160 mm vertical duct for each wet room, 4 m from valve to outlet
    n = len(a["extracts"])
    duct = math.pi * 0.08 ** 2
    draught = []
    for name, t in (("Winter, 0 °C", 0), ("Spring, 10 °C", 10), ("Summer, 19 °C", 19)):
        dp = 3462 * (1 / (273 + t) - 1 / 293) * 4
        v = math.sqrt(2 * max(0, dp) / 1.2 / 4.5)
        draught.append(dict(name=name, dp=round(dp, 1), flow=round(v * duct * n * 1000), need=a["total"]))
    ducts = []
    if a["unit"]:
        from .systems import length
        for x, path in list(zip(a["inlets"], a["supply"])) + list(zip(a["extracts"], a["extract"])):
            d, L = x["duct"] / 1000, length(path) + 1
            v = x["flow"] / 1000 / (math.pi * d * d / 4)
            ducts.append(dict(name=x["name"], duct=x["duct"], v=round(v, 1), loss=round((0.025 * L / d + 3.5) * 0.6 * v * v)))
    fan = round((max((d["loss"] for d in ducts), default=0) + 100) * a["total"] / 1000 / 0.4 * 2) if ducts else round(len(a["extracts"]) * 6)
    return dict(rooms=out, rh=rh, water=round(people * 2.3, 1), draught=draught, ducts=ducts, fan=fan, total=a["total"], area_rate=round(a["total"] / sum(r["area"] for r in rooms), 2))


def light_map(p, rooms, openings, t, offset):
    """Daylight factor on a grid 0.85 m above the floor: overcast CIE sky seen through each window plus light reflected in the room."""
    w = CAT["window"][p["window"]]
    tv, oh, L, W = w["tv"] * 0.75, p["overhang"], p["length"], p["width"]
    step, cells = 0.4, []
    for r in rooms:
        x0, y0, x1, y1 = [v + t for v in r["box"]]
        mine = []
        for side, os in openings.items():
            for c, wd, h, kind in os:
                if kind == "window" and (side == "S" and y0 - t < .01 and x0 <= c <= x1 or side == "N" and y1 > W - t - .01 and x0 <= c <= x1 or side == "W" and x0 - t < .01 and y0 <= c <= y1 or side == "E" and x1 > L - t - .01 and y0 <= c <= y1):
                    mine.append((side, c, wd, h))
        A = 2 * (x1 - x0) * (y1 - y0) + 2 * (x1 - x0 + y1 - y0) * p["height"]
        glass = sum(q[2] * q[3] for q in mine)
        irc = 0.85 * glass * tv / (A * (1 - 0.5)) * (39 * 0.3 + 5 * 0.6) if mine else 0
        nx, ny = max(1, round((x1 - x0) / step)), max(1, round((y1 - y0) / step))
        dx, dy = (x1 - x0) / nx, (y1 - y0) / ny
        vals = []
        for i in range(nx):
            for j in range(ny):
                px, py, sc = x0 + (i + .5) * dx, y0 + (j + .5) * dy, 0.0
                for side, c, wd, h in mine:
                    d = dict(S=py, N=W - py, W=px, E=L - px)[side]                # to the outer face, so the reveal shades a little
                    along = (px if side in "SN" else py)
                    for a in range(5):
                        u = c + wd * ((a + .5) / 5 - .5) - along
                        for b in range(5):
                            z = 2.1 - h + h * (b + .5) / 5 - 0.85
                            if z <= 0:
                                continue
                            r2 = d * d + u * u + z * z
                            rr = math.sqrt(r2)
                            sg = z / rr
                            if z / d * (d + oh + .1) + 0.85 > p["height"] + 0.05 + oh * math.tan(math.radians(p["pitch"])) * -1 + 0.15 and oh > 0:
                                continue                                             # the eaves hide this part of the sky
                            sc += (1 + 2 * sg) / 3 * (wd * h / 25) * (d / rr) * sg / r2
                df = sc / (7 * math.pi / 9) * tv * 100 + irc
                vals.append(df)
                cells.append((round(px - dx / 2, 2), round(py - dy / 2, 2), round(dx, 3), round(dy, 3), round(df, 2)))
        r["df"] = round(sum(vals) / len(vals), 1)
        r["dfmin"] = round(min(vals), 1)
    return dict(cells=cells, rooms=[dict(name=r["name"], area=r["area"], mean=r["df"], low=r["dfmin"]) for r in rooms])
