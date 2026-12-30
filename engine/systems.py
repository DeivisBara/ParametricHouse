"""Pipes, ducts, radiators and cables placed on the room plan. Coordinates are metres inside the outside walls."""
import math

FLOW = dict(kitchen=20, bath=15, wc=10, util=10)   # extract, l/s, common design values
NAMES = dict(dish="Dishwasher", sink="Kitchen sink", shower="Shower", basin="Basin", toilet="Toilet", washer="Washing machine", utility="Utility sink")


def length(path):
    return sum(abs(a[0] - b[0]) + abs(a[1] - b[1]) for a, b in zip(path, path[1:]))


def ell(a, b, first="x"):
    """Right-angled route from a to b."""
    mid = (b[0], a[1]) if first == "x" else (a[0], b[1])
    return [tuple(round(v, 3) for v in q) for q in (a, mid, b)]


def spots(box, n, toward):
    """n points along the wall of a room that is nearest to a target point."""
    x0, y0, x1, y1 = box
    d = {"W": abs(x0 - toward[0]), "E": abs(x1 - toward[0]), "S": abs(y0 - toward[1]), "N": abs(y1 - toward[1])}
    long_x = (x1 - x0) >= (y1 - y0)
    side = min(("S", "N") if long_x else ("W", "E"), key=d.get)
    t = [(i + 0.5) / n for i in range(n)]
    if side in "SN":
        y = y0 + 0.35 if side == "S" else y1 - 0.35
        return [(round(x0 + f * (x1 - x0), 3), round(y, 3)) for f in t]
    x = x0 + 0.35 if side == "W" else x1 - 0.35
    return [(round(x, 3), round(y0 + f * (y1 - y0), 3)) for f in t]


def middle(b):
    return ((b[0] + b[2]) / 2, (b[1] + b[3]) / 2)


def build(p, rooms, items, sink, wins, loads, li, wi, e):
    if not rooms:
        return None
    by = {}
    for i, r in enumerate(rooms):
        by.setdefault(r["kind"], []).append(i)
    box = lambda k: rooms[by[k][0]]["box"]
    sink = tuple(round(v, 3) for v in sink)

    # water and drains
    kinds = {"Sink": "sink", "Dishwasher": "dish", "Shower": "shower", "Basin": "basin", "Toilet": "toilet", "Washing machine": "washer", "Utility sink": "utility"}
    fix = [dict(kind=kinds[f["name"]], room=f["room"], at=(round((f["box"][0] + f["box"][2]) / 2, 3), round((f["box"][1] + f["box"][3]) / 2, 3))) for f in items if f["name"] in kinds]
    for k, need in (("bath", ("toilet", "basin", "shower")), ("wc", ("toilet", "basin"))):          # anything that did not fit still needs a pipe
        for i in by.get(k, []):
            for n in need:
                if not any(f["kind"] == n and f["room"] == i for f in fix):
                    fix.append(dict(kind=n, room=i, at=spots(rooms[i]["box"], 1, sink)[0]))
    tech_room = "util" if "util" in by else "bath"
    tb = box(tech_room)
    tech = min(((x, y) for x in (tb[0] + .3, tb[2] - .3) for y in (tb[1] + .3, tb[3] - .3)), key=lambda q: -abs(q[0] - sink[0]))
    tech = (round(tech[0], 3), round(tech[1], 3))
    tank = next((f for f in items if f["name"] == "Hot water tank"), None)
    if tank:
        tech = (round((tank["box"][0] + tank["box"][2]) / 2, 3), round((tank["box"][1] + tank["box"][3]) / 2, 3))
    stack = next(f["at"] for f in fix if f["kind"] == "toilet" and rooms[f["room"]]["kind"] == "bath")
    ways = {"W": (0, stack[1]), "E": (li, stack[1]), "S": (stack[0], 0), "N": (stack[0], wi)}
    out = min(ways.values(), key=lambda q: abs(q[0] - stack[0]) + abs(q[1] - stack[1]))
    cold = [ell(tech, f["at"], "y") for f in fix]
    hot = [ell(tech, f["at"], "y") for f in fix if f["kind"] not in ("toilet", "washer", "dish")]
    drain = [ell(f["at"], stack, "x") for f in fix if f["at"] != stack]
    run = max((length(d) for d in drain), default=0)
    water = dict(fixtures=[dict(name=NAMES[f["kind"]], **f) for f in fix], tech=tech, tech_room=tech_room, stack=stack, out=out, cold=cold, hot=hot, drain=drain, longest=round(run, 1), fall=round(run * 2, 0),
                 cold_m=round(sum(map(length, cold)), 1), hot_m=round(sum(map(length, hot)), 1), drain_m=round(sum(map(length, drain)) + length([stack, out]), 1),
                 hot_wait=round(max(map(length, hot)) * 0.113 / 0.1, 0))

    # heat
    emit = p["emit"] if p["heating"] == "airwater" else "room"
    day = box("day")
    source = None
    units = []
    if p["heating"] in ("airair", "combo"):
        source = dict(kind="indoor unit", at=(round((day[0] + day[2]) / 2, 2), .15 if day[1] < .01 else day[3] - .15))
    elif p["heating"] == "stove":
        source = dict(kind="stove", at=(round((day[0] + day[2]) / 2, 2), round((day[1] + day[3]) / 2, 2)))
    elif p["heating"] == "airwater":
        source = dict(kind="heat pump", at=tech)
    second = dict(kind="stove", at=(round(day[0] + .55, 2), round((day[1] + day[3]) / 2, 2))) if p["heating"] == "combo" else None
    for i, r in enumerate(rooms):
        if r["kind"] in ("hall", "store"):
            continue
        b, W = r["box"], loads[i]
        mine = [w for w in wins if w[4] == "window" and ((w[0] == "S" and b[1] < .01 or w[0] == "N" and b[3] > wi - .01) and b[0] <= w[1] <= b[2] or (w[0] == "W" and b[0] < .01 or w[0] == "E" and b[2] > li - .01) and b[1] <= w[1] <= b[3])]
        if emit == "floor":
            units.append(dict(room=i, kind="loop", watts=W, per_m2=round(W / max(1, r["area"])), pipe=round(r["area"] / 0.15), at=middle(b)))
            continue
        if emit == "room" and r["kind"] == "day" and p["heating"] in ("airair", "stove", "combo"):
            continue
        n = max(1, len(mine))
        places = [dict(S=(w[1], .1), N=(w[1], wi - .1), W=(.1, w[1]), E=(li - .1, w[1]))[w[0]] + (w[0] in "WE",) for w in mine] or [(b[0] + .15 if b[0] > .01 else b[2] - .15, middle(b)[1], True)]
        for x, y, v in places:
            units.append(dict(room=i, kind="radiator" if emit == "rad" else "panel", watts=round(W / n / 10) * 10, at=(round(x, 3), round(y, 3)), vertical=bool(v)))
    pipes = [ell(tech, u["at"], "y") for u in units] if emit == "rad" else [ell(tech, middle(rooms[u["room"]]["box"]), "y") for u in units] if emit == "floor" else []
    heat = dict(emit=emit, source=source, second=second, units=units, pipes=pipes, pipe_m=round(2 * sum(map(length, pipes)) + (sum(u.get("pipe", 0) for u in units)), 0), loads=loads,
                shared=[rooms[i]["name"] for i in range(len(rooms)) if rooms[i]["kind"] in ("bed", "master") and emit == "room" and p["heating"] in ("airair", "stove", "combo")])

    # air
    ex = [dict(room=by["day"][0], at=(sink[0] - .6, sink[1]), flow=FLOW["kitchen"], name="Kitchen")] + [dict(room=i, at=middle(rooms[i]["box"]), flow=FLOW[k], name=rooms[i]["name"]) for k in ("bath", "wc", "util") for i in by.get(k, [])]
    total = max(sum(x["flow"] for x in ex), 0.35 * sum(r["area"] for r in rooms))
    grow = total / sum(x["flow"] for x in ex)
    for x in ex:
        x["flow"] = round(x["flow"] * grow)
    sup_rooms = [i for k in ("day", "master", "bed") for i in by.get(k, [])]
    share = {i: dict(day=1.6, master=1.0, bed=.7)[rooms[i]["kind"]] for i in sup_rooms}
    inlets = []
    for i in sup_rooms:
        b, f = rooms[i]["box"], total * share[i] / sum(share.values())
        w = next((w for w in wins if w[4] == "window" and ((w[0] == "S" and b[1] < .01 or w[0] == "N" and b[3] > wi - .01) and b[0] <= w[1] <= b[2] or (w[0] == "W" and b[0] < .01 or w[0] == "E" and b[2] > li - .01) and b[1] <= w[1] <= b[3])), None)
        c = middle(b)
        at = c if p["vent"] == "hrv" or not w else dict(S=(w[1], .05), N=(w[1], wi - .05), W=(.05, w[1]), E=(li - .05, w[1]))[w[0]]
        inlets.append(dict(room=i, at=tuple(round(v, 3) for v in at), flow=round(f), name=rooms[i]["name"], wall=w[0] if w else None))
    unit = None
    ducts_in, ducts_out = [], []
    if p["vent"] == "hrv":
        home = next((by[k][0] for k in ("util", "store", "entry") if k in by))
        unit = tuple(round(v, 3) for v in middle(rooms[home]["box"]))
        ducts_in, ducts_out = [ell(unit, x["at"], "x") for x in inlets], [ell(unit, x["at"], "y") for x in ex]
    dia = lambda f: next((d for d in (80, 100, 125, 160, 200) if f / 1000 / (math.pi * (d / 2000) ** 2) <= 3), 250)
    air = dict(inlets=[dict(x, duct=dia(x["flow"])) for x in inlets], extracts=[dict(x, duct=dia(x["flow"])) for x in ex], total=round(total), unit=unit, supply=ducts_in, extract=ducts_out,
               duct_m=round(sum(map(length, ducts_in)) + sum(map(length, ducts_out))), rate=round(total * 3.6 / (sum(r["area"] for r in rooms) * p["height"]), 2))

    # electricity
    en = box("entry")
    board = (round(en[0] + .15, 3), round(en[3] - .4, 3))
    n_sock = dict(day=9, master=5, bed=4, bath=1, util=3, entry=1, hall=1, wc=0, store=1)
    lights, socks, runs = [], [], []
    for i, r in enumerate(rooms):
        b = r["box"]
        n = max(1, round(r["area"] / 14))
        for j in range(n):
            f = (j + .5) / n
            q = (b[0] + f * (b[2] - b[0]), middle(b)[1]) if b[2] - b[0] >= b[3] - b[1] else (middle(b)[0], b[1] + f * (b[3] - b[1]))
            lights.append(dict(room=i, at=tuple(round(v, 3) for v in q)))
        k, per = n_sock[r["kind"]], 2 * (b[2] - b[0] + b[3] - b[1])
        for j in range(k):
            s = per * (j + .4) / k
            w, h = b[2] - b[0], b[3] - b[1]
            q = (b[0] + s, b[1] + .12) if s < w else (b[2] - .12, b[1] + s - w) if s < w + h else (b[2] - (s - w - h), b[3] - .12) if s < 2 * w + h else (b[0] + .12, b[3] - (s - 2 * w - h))
            socks.append(dict(room=i, at=tuple(round(v, 3) for v in q)))
        runs.append(dict(room=i, path=ell(board, middle(b), "y")))
    circ = [("Lighting", 10, "3×1.5", 0.3, len(lights)), ("Sockets, living and hall", 16, "3×2.5", 1.5, sum(s["room"] in by.get("day", []) + by.get("hall", []) + by.get("entry", []) for s in socks)),
            ("Sockets, bedrooms", 16, "3×2.5", 1.0, sum(rooms[s["room"]]["kind"] in ("bed", "master") for s in socks)), ("Kitchen worktop sockets", 16, "3×2.5", 2.2, 3), ("Dishwasher and fridge", 16, "3×2.5", 2.0, 2),
            ("Bathroom and washing machine", 16, "3×2.5", 2.2, 3), ("Hot water", 16, "3×2.5", 2.0, 1)]
    if p["cooking"] == "electric":
        circ.append(("Cooker, three-phase", 16, "5×2.5", 7.0, 1))
    if p["heating"] != "stove":
        circ.append((dict(airair="Heat pump", combo="Heat pump", airwater="Heat pump, three-phase", electric="Electric panels")[p["heating"]], 16, "5×2.5" if p["heating"] == "airwater" else "3×2.5", round(e["peak_kw"] / (1 if p["heating"] == "electric" else 2.5), 1), 1))
    if p["heating"] in ("airair", "stove", "combo") and any(u["kind"] == "panel" for u in units):
        circ.append(("Electric panels in closed rooms", 16, "3×2.5", round(sum(u["watts"] for u in units) / 1000, 1), sum(u["kind"] == "panel" for u in units)))
    if p["vent"] == "hrv":
        circ.append(("Ventilation unit", 10, "3×1.5", 0.2, 1))
    if p["pv"]:
        circ.append(("Solar inverter", 16, "5×2.5", p["pv"], 1))
    load = sum(c[3] for c in circ if c[0] != "Solar inverter")
    together = round(load * 0.5, 1)
    amps = together * 1000 / 3 / 230
    grid = dict(board=board, lights=lights, sockets=socks, runs=runs, circuits=[dict(name=a, fuse=b, cable=c, kw=d, points=n) for a, b, c, d, n in circ], installed=round(load, 1), together=together,
                main=next((f for f in (16, 20, 25, 32, 40, 50) if amps * 1.15 <= f), 63), cable_m=round(sum(abs(s["at"][0] - board[0]) + abs(s["at"][1] - board[1]) for s in socks) * 0.45 + sum(length(r["path"]) for r in runs) + 3 * (len(lights) + len(socks))))
    return dict(water=water, heat=heat, air=air, grid=grid)
