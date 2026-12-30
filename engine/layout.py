"""Room planner: build many simple plans, score them, return the best few.

Coordinates are metres inside the external walls. x runs along the house, y = 0 is the entrance side.
Three plan families are tried:
  row   - bedrooms in a row along the back, living space in front, lobby at one end
  open  - rooms stacked at one or both ends, each opening straight off the living space (no hall)
  hall  - living space at one end, rooms on both sides of a short hall
"""
from functools import lru_cache

HALL = 1.1
PART = 0.12  # interior wall thickness, replaced in plan()
# design targets, not legal minimums: (min m2, ideal m2, min width m)
# (min m2, target m2, min clear width m). Targets are replaced by the user's settings in plan().
SPEC = {"day": (15, 30, 3.2), "master": (9, 13, 2.7), "bed": (7, 10, 2.3), "bath": (3.2, 5.5, 1.6),
        "util": (1.9, 3.5, 1.3), "wc": (1.2, 1.8, 0.95), "store": (1.4, 3.0, 1.1), "entry": (1.9, 3.5, 1.3)}
WET = ("bath", "wc", "util")
NAMES = {"day": "Living and kitchen", "master": "Main bedroom", "bed": "Bedroom", "bath": "Bathroom",
         "util": "Utility", "wc": "Toilet", "store": "Storage", "entry": "Entrance lobby", "hall": "Hall"}


def fit(total, depth, kinds):
    return share_out(total, depth, tuple(kinds))


@lru_cache(maxsize=20000)
def share_out(total, depth, kinds):
    """Share a length between rooms of one depth. None when the minimums do not fit."""
    if any(depth - PART < SPEC[k][2] - 1e-9 for k in kinds):
        return None
    lo = [max(SPEC[k][2] + PART, SPEC[k][0] / (depth - PART) + PART) for k in kinds]
    if sum(lo) > total + 1e-9:
        return None
    want = [max(m, SPEC[k][1] / (depth - PART) + PART) for m, k in zip(lo, kinds)]
    if sum(want) > total:
        f = (total - sum(lo)) / max(1e-9, sum(want) - sum(lo))
        return [m + f * (w - m) for m, w in zip(lo, want)]
    extra = total - sum(want)                      # spare length goes to bedrooms first
    share = [w * (1.0 if k in ("bed", "master") else 0.6 if k in ("bath", "store") else 0.15) for k, w in zip(kinds, want)]
    return [w + extra * s / sum(share) for w, s in zip(want, share)]


def frange(a, b, n):
    return [a] if b <= a + 1e-9 else [a + (b - a) * i / (n - 1) for i in range(n)]


def splits(extra):
    """Every way to divide the service rooms in two groups; each group in two orders."""
    for side in range(2 ** len(extra)):
        a = [w for i, w in enumerate(extra) if side >> i & 1]
        b = [w for i, w in enumerate(extra) if not side >> i & 1]
        for x in ({tuple(a), tuple(a[::-1])}):
            for y in ({tuple(b), tuple(b[::-1])}):
                yield list(x), list(y)


def open_plans(L, W, beds, extra):
    for a, b in splits(extra):
        for left in range(0, min(beds, 2) + 1):
            right = beds - left
            if right > 2 or len(b) + left > 4 or len(a) + right > 5:
                continue
            lk = ["master", "bed"][:left] + b
            rk = ["bed"] * right if left else (["master"] + ["bed"] * (right - 1) if right else [])
            for order in {tuple(a + rk), tuple(rk + a)}:
                kinds = ("entry",) + order
                for dr in frange(1.6, max(min(4.4, L - 3.2), 0.36 * L), 8):
                    hs = fit(W, dr, kinds)
                    if not hs:
                        continue
                    for dl in (frange(1.6, max(4.6, 0.36 * L), 8) if lk else [0.0]):
                        if L - dr - dl < SPEC["day"][2]:
                            continue
                        hl = fit(W, dl, lk) if lk else []
                        if hl is None:
                            continue
                        xr, rooms, y = L - dr, [], 0.0
                        for k, h in zip(kinds, hs):
                            rooms.append((k, xr, y, L, y + h)); y += h
                        y = 0.0
                        for k, h in zip(lk, hl):
                            rooms.append((k, 0.0, y, dl, y + h)); y += h
                        yield ("open", tuple(lk), kinds), rooms + [("day", dl, 0.0, xr, W)], xr


def row_plans(L, W, beds, extra):
    bedrooms = ["master"] + ["bed"] * (beds - 1) if beds else []
    for a, rest in splits(extra):
        cell = ["entry"] + a
        if not rest + bedrooms:
            continue
        for back in {tuple(bedrooms + rest), tuple(rest + bedrooms)}:
            for db in frange(1.8, W - 2.8, 9):
                ws = fit(L, db, back)
                if not ws:
                    continue
                yf = W - db
                for dc in frange(1.45, min(3.4, L - 3.2), 7):
                    hs = fit(yf, dc, cell)
                    if not hs:
                        continue
                    xc, rooms, x, y, ok = L - dc, [], 0.0, 0.0, True
                    for k, h in zip(cell, hs):
                        rooms.append((k, xc, y, L, y + h)); y += h
                    for k, w in zip(back, ws):
                        ok = ok and min(x + w, xc) - x >= 1.1       # must reach the living space
                        rooms.append((k, x, yf, x + w, W)); x += w
                    if ok:
                        yield ("row", tuple(cell), back), rooms + [("day", 0.0, 0.0, xc, yf)], xc


def hall_plans(L, W, beds, extra):
    if beds < 1:
        return
    for front, back_x in splits(extra):
        for end in (0, 1):
            rest = beds - end
            for nf in range(rest + 1):
                f = ["entry"] + front + ["bed"] * nf
                b = back_x + ["bed"] * (rest - nf)
                if not b:
                    continue
                if not end:                         # largest bedroom goes to the quiet far end
                    (b if rest - nf else f)[-1] = "master"
                for yc in frange(2.45, W - HALL - 2.45, 4):
                    for xd in frange(3.4, min(7.8, L - 3.0), 6):
                        for de in (frange(2.8, 3.8, 3) if end else [0.0]):
                            S = L - xd - de
                            if S < 1.5:
                                continue
                            wf = fit(S, yc, f)
                            wb = wf and fit(S, W - yc - HALL, b)
                            if not wb:
                                continue
                            rooms = []
                            for ks, ws, y0, y1 in ((f, wf, 0.0, yc), (b, wb, yc + HALL, W)):
                                x = xd
                                for k, w in zip(ks, ws):
                                    rooms.append((k, x, y0, x + w, y1)); x += w
                            if end:
                                rooms.append(("master", L - de, 0.0, L, W))
                            rooms.append(("hall", xd, yc, L - de, yc + HALL))
                            yield ("hall", tuple(f), tuple(b), end), rooms + [("day", 0.0, 0.0, xd, W)], xd


def kitchen_rect(day, xw, rooms, W):
    """Kitchen corner of the living space: at the back, against the wall shared with the wet rooms."""
    w = min(3.0, (day[3] - day[1]) * 0.6)
    d = min(2.6, (day[4] - day[2]) * 0.42)
    return (xw - w, day[4] - d, xw, day[4])


def centre(r):
    return ((r[-4] + r[-2]) / 2, (r[-3] + r[-1]) / 2)


def dist(a, b):
    return abs(a[0] - b[0]) + abs(a[1] - b[1])


def net(r):
    return max(0, r[3] - r[1] - PART) * max(0, r[4] - r[2] - PART)


def partitions(rooms, L, W):
    """Interior wall lines as merged segments (x1, y1, x2, y2). The hall stays open to the living space."""
    v, h = {}, {}
    day = next(r for r in rooms if r[0] == "day")
    hall = next((r for r in rooms if r[0] == "hall"), None)
    for k, x0, y0, x1, y1 in rooms:
        if k == "day":
            continue
        for x in (x0, x1):
            if 0.01 < x < L - 0.01 and not (k == "hall" and abs(x - day[3]) < 0.01):
                v.setdefault(round(x, 3), []).append((y0, y1))
        for y in (y0, y1):
            if 0.01 < y < W - 0.01:
                h.setdefault(round(y, 3), []).append((x0, x1))
    out = []
    for lines, vert in ((v, 1), (h, 0)):
        for c, segs in lines.items():
            segs.sort()
            cur = list(segs[0])
            for a, b in segs[1:] + [(1e9, 1e9)]:
                if a <= cur[1] + 0.01:
                    cur[1] = max(cur[1], b)
                else:
                    out.append((c, cur[0], c, cur[1]) if vert else (cur[0], c, cur[1], c))
                    cur = [a, b]
    return out


def score(rooms, xw, L, W, wt, limit=1e9, central=False):
    by = {}
    for r in rooms:
        by.setdefault(r[0], []).append(r)
    day, entry, bath = by["day"][0], by["entry"][0], by["bath"][0]
    kit = kitchen_rect(day, xw, rooms, W)
    ck, cb, ce = centre(kit), centre(bath), (centre(entry)[0], 0.0)
    fitness = 0.0
    for r in rooms:
        if r[0] == "hall":
            fitness += 0.18 * net(r)
            continue
        a, ideal = net(r), SPEC[r[0]][1]
        d = (a - ideal) / ideal
        fitness += (1.2 if r[0] == "day" else 0.8) * d * d * (1.6 if d < 0 else 1.6 if r[0] == "day" else 0.7)
        w, h = r[3] - r[1], r[4] - r[2]
        fitness += max(0, max(w, h) / min(w, h) - 1.7) * (0.3 if r[0] == "entry" else 0.8)
    if 2 * fitness >= limit:                       # already worse than the best plan of this kind
        return None, None
    segs = partitions(rooms, L, W)
    wall_len = sum(abs(s[2] - s[0]) + abs(s[3] - s[1]) for s in segs)
    walls = wall_len / 14 + 0.12 * len(segs)
    wet_rooms = [centre(r) for r in rooms if r[0] in WET]
    wet = sum(dist(c, ck) for c in wet_rooms) / len(wet_rooms) / 2.2
    entrance = (dist(ce, ck) + dist(ce, cb)) / 5
    bedrooms = by.get("master", []) + by.get("bed", [])
    walk = dist(ce, centre(day)) / 6 + sum((dist(centre(b), cb) + dist(centre(b), centre(day)) * 0.5) / 5 for b in bedrooms) / max(1, len(bedrooms))
    if "hall" not in by:
        walk += 0.1 * len(bedrooms)                # bedrooms opening off the living space cost privacy
    if central:                                    # one heater in the living space: closed rooms far away stay cold
        walk += sum(0.06 * dist(centre(b), centre(day)) for b in bedrooms) / max(1, len(bedrooms))
        fitness += 0.25 if "hall" in by else 0
    drain = max(dist(c, ck) for c in wet_rooms)
    fitness += 0.8 * max(0, drain - 6)            # long drains need more fall than a floor can hide
    power = [(w / 5) ** 2 for w in wt]             # 5 is neutral, 10 counts four times, 0 switches it off
    total = 2 * fitness + power[0] * wet + power[1] * walls + power[2] * walk + power[3] * entrance
    return total, dict(wall_length=round(wall_len, 1), wall_count=len(segs), wet_distance=round(sum(dist(c, ck) for c in wet_rooms) / len(wet_rooms), 1),
                       entry_distance=round((dist(ce, ck) + dist(ce, cb)) / 2, 1),
                       walk=round(sum(dist(centre(b), cb) for b in bedrooms) / max(1, len(bedrooms)), 1), fitness=round(fitness, 2))


def doors(rooms, family, xw):
    """One interior door per room: (x, y, vertical?, width)."""
    out = []
    day = next(r for r in rooms if r[0] == "day")
    hall = next((r for r in rooms if r[0] == "hall"), None)
    for k, x0, y0, x1, y1 in rooms:
        if k in ("day", "hall"):
            continue
        w = 0.7 if k in ("wc", "store") else 0.8 if k in ("bath", "util") else 0.9
        if hall and abs(y1 - hall[2]) < 0.01:                  # front side of the hall
            out.append((min(x0 + 0.65, (x0 + x1) / 2), y1, 0, w))
        elif hall and abs(y0 - hall[4]) < 0.01:
            out.append((min(x0 + 0.65, (x0 + x1) / 2), y0, 0, w))
        elif family == "row" and abs(y0 - day[4]) < 0.01:
            out.append((x0 + 0.6, y0, 0, w))
        elif hall:                                             # end room
            out.append((x0, (hall[2] + hall[4]) / 2, 1, w))
        else:
            x = x0 if abs(x0 - day[3]) < 0.01 else x1
            out.append((x, min(y0 + 0.65, (y0 + y1) / 2) if y0 > 0 or k != "entry" else (y0 + y1) / 2, 1, w))
    return out


WIDTHS = (0.59, 0.89, 1.19, 1.49, 1.79)       # common ready-made frame widths, m


def choose(need, free, h):
    """Fewest ready-made windows that reach the wanted area on one wall: (count, width)."""
    best = None
    for n in range(1, 5):
        fits = [w for w in WIDTHS if n * w + (n - 1) * 0.5 <= free]
        if not fits:
            break
        ok = [w for w in fits if n * w * h >= need - 0.05]
        if ok:
            return n, ok[0]
        if best is None or n * fits[-1] > best[0] * best[1]:
            best = (n, fits[-1])
    return best


def windows(rooms, L, W, ratio, size="h12", kit=None):
    """Openings per outside wall: (wall, centre, width, height, kind). Wall is S, N, E or W."""
    out = []
    for k, x0, y0, x1, y1 in rooms:
        if k == "entry":
            out.append(("S", (x0 + x1) / 2, 1.0, 2.1, "door"))
        if k not in ("day", "bed", "master"):
            continue
        h = 1.49 if size == "h15" else 2.09 if size == "floor_all" or size == "floor_day" and k == "day" else 1.19
        faces = []
        if y0 < 0.01: faces.append(("S", x0, x1))
        if y1 > W - 0.01: faces.append(("N", x0, x1))
        if x0 < 0.01: faces.append(("W", y0, y1))
        if x1 > L - 0.01: faces.append(("E", y0, y1))
        if k != "day":
            faces = sorted(faces, key=lambda f: f[2] - f[1])[-1:]
        need = ratio * net((k, x0, y0, x1, y1))
        room_len = sum(max(0, b - a - 0.8) for _, a, b in faces) or 1
        for wall, a, b in faces:
            free = b - a - 0.8
            pick = choose(need * free / room_len, free, h) if free > 0.5 else None
            if not pick:
                continue
            n, w = pick
            for i in range(n):
                c = a + 0.4 + free * (i + 0.5) / n
                by_sink = kit and wall == "N" and k == "day" and c + w / 2 > kit[0] and c - w / 2 < kit[2]
                out.append((wall, c, w, 1.19 if by_sink else h, "window"))      # a worktop needs a normal sill
    return out


def services(beds, util, wc, store, area):
    """Service rooms the plan must hold, bathroom first."""
    return tuple(["bath"] + (["wc"] if wc == "yes" or wc == "auto" and beds >= 3 else []) + (["util"] if util == "yes" else [])
                 + (["store"] if store == "yes" or store == "auto" and area > 75 else []))


def plan(L, W, beds, extra, wt, targets, part, central=False):
    """Best plans for an internal rectangle. targets is (day, master, bed, bath) in m2."""
    global PART
    PART = part                                                # also used by net(), so set it even on a cached plan
    for k, t in zip(("day", "master", "bed", "bath"), targets):
        SPEC[k] = (SPEC[k][0], t, SPEC[k][2])
    return search(L, W, beds, extra, wt, targets, part, central)


@lru_cache(maxsize=256)
def search(L, W, beds, extra, wt, targets, part, central):
    share_out.cache_clear()                                    # it depends on the targets set above
    best, tried = {}, 0
    for source in (open_plans, row_plans, hall_plans):
        for sig, rooms, xw in source(L, W, beds, list(extra)):
            tried += 1
            if net(rooms[-1]) < SPEC["day"][0]:
                continue
            s, info = score(rooms, xw, L, W, wt, best[sig][0] if sig in best else 1e9, central)
            if s is not None and (sig not in best or s < best[sig][0]):
                best[sig] = (s, sig, rooms, xw, info)
    ranked = sorted(best.values(), key=lambda b: b[0])
    chosen = []                                                # best of each family first, then the runners-up
    for r in ranked:
        if r[1][0] not in [c[1][0] for c in chosen]:
            chosen.append(r)
    chosen += [r for r in ranked if r not in chosen][:4 - len(chosen)]
    return tried, sorted(chosen, key=lambda b: b[0])
