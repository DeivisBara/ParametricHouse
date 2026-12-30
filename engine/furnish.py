"""Place real furniture and appliances against the walls, keeping doors, walking space and windows free."""

HALF = 0.06


def rects_hit(a, b, eps=1e-6):
    return a[0] < b[2] - eps and b[0] < a[2] - eps and a[1] < b[3] - eps and b[1] < a[3] - eps


# name, width along the wall, depth, free space in front, tall (hides a window), short label
SETS = {
    "master": [("Double bed", 2.5, 2.05, 0.7, False), ("Wardrobe", 1.8, 0.6, 0.7, True), ("Desk", 1.1, 0.6, 0.6, False), ("Chest of drawers", 0.8, 0.45, 0.6, False)],
    "bed": [("Single bed", 1.35, 2.05, 0.6, False), ("Wardrobe", 1.2, 0.6, 0.7, True), ("Desk", 1.1, 0.6, 0.6, False), ("Bookshelf", 0.8, 0.3, 0.5, True)],
    "bath": [("Shower", 0.9, 0.9, 0.5, True), ("Toilet", 0.7, 0.65, 0.55, False), ("Basin", 0.7, 0.5, 0.6, False), ("Towel cabinet", 0.4, 0.35, 0.4, True)],
    "wc": [("Toilet", 0.7, 0.65, 0.5, False), ("Basin", 0.45, 0.3, 0.4, False)],
    "util": [("Washing machine", 0.65, 0.62, 0.55, False), ("Hot water tank", 0.6, 0.6, 0.3, True), ("Utility sink", 0.5, 0.5, 0.5, False), ("Dryer", 0.65, 0.62, 0.55, False)],
    "entry": [("Coat closet", 1.0, 0.45, 0.6, True), ("Shoe bench", 0.8, 0.35, 0.5, False)],
    "store": [("Shelves", 1.2, 0.4, 0.6, True), ("Freezer", 0.6, 0.62, 0.6, True)],
    "day": [("Sofa", 2.2, 0.95, 0.5, False), ("TV table", 1.6, 0.4, 0.6, False)]}
EXTRA = ("Desk", "Chest of drawers", "Bookshelf", "Towel cabinet", "Shoe bench", "Freezer", "Dryer", "Utility sink")       # good to have
SMALL = {"Double bed": [("Double bed", 2.05, 2.05, 0.6, False)], "Wardrobe": [("Wardrobe", 1.0, 0.6, 0.6, True)], "Shower": [("Shower", 0.8, 0.8, 0.45, True)], "Sofa": [("Sofa", 1.7, 0.9, 0.5, False)],
         "Coat closet": [("Coat closet", 0.6, 0.4, 0.5, True)], "Shelves": [("Shelves", 0.7, 0.35, 0.5, True)], "Toilet": [("Toilet", 0.6, 0.62, 0.45, False)], "TV table": [("TV table", 1.2, 0.35, 0.5, False)]}


def candidates(b, w, d, clear, step=0.1):
    x0, y0, x1, y1 = b
    for side in "SNWE":
        long = (x1 - x0) if side in "SN" else (y1 - y0)
        n = int((long - w) / step + 1e-6)
        if long < w - 1e-9:
            continue
        for i in list(range(n + 1)) + [None]:
            t = long - w if i is None else i * step
            if side == "S": yield side, (x0 + t, y0, x0 + t + w, y0 + d), (x0 + t, y0 + d, x0 + t + w, y0 + d + clear)
            elif side == "N": yield side, (x0 + t, y1 - d, x0 + t + w, y1), (x0 + t, y1 - d - clear, x0 + t + w, y1 - d)
            elif side == "W": yield side, (x0, y0 + t, x0 + d, y0 + t + w), (x0 + d, y0 + t, x0 + d + clear, y0 + t + w)
            else: yield side, (x1 - d, y0 + t, x1, y0 + t + w), (x1 - d - clear, y0 + t, x1 - d, y0 + t + w)


def furnish(rooms, kit, doors, wins, li, wi, util):
    out = []
    zones = []
    for x, y, v, w in doors:
        zones.append((x - w, y - w / 2, x + w, y + w / 2) if v else (x - w / 2, y - w, x + w / 2, y + w))
    front = next(((w[1], w[2]) for w in wins if w[4] == "door"), None)
    if front:
        zones.append((front[0] - front[1] / 2, 0, front[0] + front[1] / 2, 0.9))
    # kitchen run along the back of the living space, wet end next to the bathroom wall
    kx0, ky0, kx1, ky1 = kit[0], kit[1], kit[2] - HALF, kit[3] - (HALF if kit[3] < wi - .01 else 0)
    n = max(3, int((kx1 - kx0) / 0.6 + 0.02))
    order = {3: ["Sink", "Stove", "Fridge"], 4: ["Sink", "Dishwasher", "Stove", "Fridge"], 5: ["Sink", "Dishwasher", "Worktop", "Stove", "Fridge"]}.get(min(n, 5))
    units = []
    for i, name in enumerate(order):
        units.append(dict(room=None, name=name, box=(kx1 - (i + 1) * 0.6, ky1 - 0.6, kx1 - i * 0.6, ky1), side="N", kind="kitchen"))
    sink = units[0]["box"]
    target = ((sink[0] + sink[2]) / 2, (sink[1] + sink[3]) / 2)
    missing = {}
    for i, r in enumerate(rooms):
        b0 = r["box"]
        b = (b0[0] + (HALF if b0[0] > .01 else 0), b0[1] + (HALF if b0[1] > .01 else 0), b0[2] - (HALF if b0[2] < li - .01 else 0), b0[3] - (HALF if b0[3] < wi - .01 else 0))
        placed, clears = [], []
        items = list(SETS.get(r["kind"], []))
        if r["kind"] == "bath" and not util:
            items.insert(3, ("Washing machine", 0.65, 0.62, 0.55, False))
        if r["kind"] == "day":
            for u in units:
                u["room"] = i
                placed.append(u["box"])
            run = units[-1]["box"][0]
            clears.append((run, ky1 - 1.6, kx1, ky1 - 0.6))
            seats = 6 if r["area"] >= 26 else 4
            tw = 1.8 if seats == 6 else 1.2
            best = None
            for swap in (0, 1):                                              # dining table with chairs stands free, near the kitchen
                w, d = (tw + .1, 2.1) if not swap else (2.1, tw + .1)
                x = b[0]
                while x + w <= b[2] + 1e-9:
                    y = b[1]
                    while y + d <= b[3] + 1e-9:
                        q = (x, y, x + w, y + d)
                        if not any(rects_hit(q, z) for z in placed + clears + zones):
                            c = abs(x + w / 2 - (run + kx1) / 2) + abs(y + d / 2 - ky1) + (0.4 if swap else 0)
                            if best is None or c < best[0]:
                                best = (c, q, swap)
                        y += 0.2
                    x += 0.2
            if best:
                placed.append(best[1])
                out.append(dict(room=i, name="Table for {}".format(seats), box=best[1], side="S" if not best[2] else "W", kind="table", seats=seats))
            else:
                missing.setdefault(i, []).append("dining table")
        for item in items:
            done = None
            for name, w, d, clear, tall in [item] + SMALL.get(item[0], []):
                best = None
                for side, q, f in candidates(b, w, d, clear):
                    if q[0] < b[0] - 1e-6 or q[1] < b[1] - 1e-6 or q[2] > b[2] + 1e-6 or q[3] > b[3] + 1e-6 or f[0] < b[0] - 1e-6 or f[1] < b[1] - 1e-6 or f[2] > b[2] + 1e-6 or f[3] > b[3] + 1e-6:
                        continue
                    if any(rects_hit(q, z) for z in placed + clears + zones) or any(rects_hit(f, z) for z in placed):
                        continue
                    a0, a1 = (q[0], q[2]) if side in "SN" else (q[1], q[3])
                    outer = side == "S" and b0[1] < .01 or side == "N" and b0[3] > wi - .01 or side == "W" and b0[0] < .01 or side == "E" and b0[2] > li - .01
                    block = any(wn[0] == side and wn[4] == "window" and wn[1] - wn[2] / 2 < a1 and wn[1] + wn[2] / 2 > a0 and (tall or wn[3] > 2) for wn in wins) if outer else False
                    if block:
                        continue
                    lo, hi = (b[0], b[2]) if side in "SN" else (b[1], b[3])
                    cost = min(a0 - lo, hi - a1)
                    cx, cy = (q[0] + q[2]) / 2, (q[1] + q[3]) / 2
                    if name in ("Toilet", "Basin", "Shower", "Washing machine", "Utility sink"):
                        cost += 0.5 * (abs(cx - target[0]) + abs(cy - target[1]))
                    if name in ("Double bed",):
                        cost = abs((a0 + a1) / 2 - (lo + hi) / 2) * 0.3
                    if name == "Sofa":
                        cost += -0.25 * (abs(cx - target[0]) + abs(cy - target[1])) + (0.8 if outer and any(wn[0] == side for wn in wins) else 0)
                    if name == "TV table":
                        s = next((o for o in out if o["room"] == i and o["name"] == "Sofa"), None)
                        if s:
                            sx, sy = (s["box"][0] + s["box"][2]) / 2, (s["box"][1] + s["box"][3]) / 2
                            facing = dict(N="S", S="N", E="W", W="E")[s["side"]] == side
                            cost = (0 if facing else 5) + (abs(cx - sx) if side in "SN" else abs(cy - sy))
                    if name == "Desk":
                        cost += 0 if outer else 0.6
                    if best is None or cost < best[0]:
                        best = (cost, side, q, f)
                if best:
                    done = (name, w) + best[1:]
                    break
            if done:
                name, w, side, q, f = done
                placed.append(q); clears.append(f)
                out.append(dict(room=i, name=name, box=q, side=side, kind=name.lower().replace(" ", "_"), narrow=w < item[1]))
            else:
                missing.setdefault(i, []).append(item[0].lower())
        used = sum((q[2] - q[0]) * (q[3] - q[1]) for q in placed)
        r["free"] = round(100 * (1 - used / max(.1, (b[2] - b[0]) * (b[3] - b[1]))))
        gone = missing.get(i, [])
        r["missing"] = [m for m in gone if m not in [e.lower() for e in EXTRA]]
        r["note"] = ("Everything fits" if not gone else "No room for: " + ", ".join(gone)) + ". {} % of the floor stays free".format(r["free"])
    out = units + out
    return [dict(o, box=[round(v, 3) for v in o["box"]]) for o in out], target
