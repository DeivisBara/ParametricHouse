"""Rough building programme: tasks from the materials list, an order that keeps the frame stable, and a crew-limited plan."""
import math, random
from . import sequence

HALF = 4.0                     # hours in half a working day


def tasks(p, s, rows):
    """id, name, hours, people min and max, trade, tasks before, waiting days after, machines, why, place in the 3D model."""
    h = lambda *w: sum(r["hours"] for r in rows if any(r["name"].startswith(x) for x in w))
    n, piles, slab, mono = len(s["supports"]), p["foundation"] == "piles", p["foundation"] == "slab", s["mono"]
    steps = sequence.share(rows, dict(n=n * 1.0 if p["foundation"] == "pads" else 0, p=n * .7 + 4 if p["foundation"] == "piles" else 0, h=n * .2 if p["foundation"] != "slab" else 0, f=8 if p["heating"] in ("stove", "combo") else 0))
    T = []

    def add(id, name, lo, hi, pre, trade="crew", wait=0, gear="", why="", stage=None, zone="out"):
        hours = sum(q["hours"] for q in steps if q["task"] == id)
        if hours > 0:
            T.append(dict(id=id, name=name, hours=hours, lo=lo, hi=hi, pre=pre, trade=trade, wait=wait, gear=gear, why=why, stage=stage or id, zone=zone))

    add("prep", "Set out the house, site road, power and store", 1, 4, [], gear="Laser level, digger for half a day", why="Check the diagonals: they must match within 5 mm.")
    if slab:
        add("dig", "Strip topsoil, gravel, compact", 1, 3, ["prep"], gear="Digger 5 t, plate compactor, tipper lorry", stage="base")
        add("drain", "Drains and pipe sleeves in the ground", 1, 2, ["dig"], "plumber", stage="base")
        add("form", "Edge forms, insulation and steel mesh", 2, 4, ["drain"], stage="base")
        add("pour", "Pour and level the slab", 3, 5, ["form"], wait=7, gear="Concrete lorries and pump, power float", why="Walls may stand on it after about 7 days; full strength after 28. Build wall frames beside it meanwhile.", stage="base")
        floor = ["pour"]
    else:
        if piles:
            add("piles", "Screw in {} piles".format(n), 2, 2, ["prep"], "pile team", gear="Mini digger 3 to 5 t with drive head", why="The torque is written down for each pile: it proves the soil is as strong as assumed.", stage="base")
        else:
            add("dig", "Dig {} pad holes".format(n), 1, 3, ["prep"], gear="Mini digger", stage="base")
            add("pour", "Steel and concrete for the pads", 2, 4, ["dig"], wait=5, gear="Concrete lorry or mixer", why="Concrete needs about 5 days before the beams go on.", stage="base")
        last = "piles" if piles else "pour"
        add("drain", "Drains and water pipe under the house", 1, 2, [last], "plumber", stage="pipes", why="Easy now, very tight once the floor is on.")
        w = p["length"] * s["beam"][0] * s["beam"][1] / 1e6 * 450
        add("beams", "Cut pile heads, place and bolt the ground beams", 2, 4, [last], gear="Telehandler or lorry crane, half a day" if w > 90 else "", why="One beam weighs {:.0f} kg. Level all of them before tightening.".format(w))
        add("joists", "Joists, blocking and " + ("hangers" if s["flush"] else "angles"), 2, 4, ["beams"], why="Start at one corner and fix the blocking as you go, so joists cannot roll over.")
        add("floor", "Wind board, insulation and floor board", 2, 4, ["joists", "drain"], gear="Rain covers", why="Glued and screwed boards make the floor one stiff plate. Keep it dry.")
        floor = ["floor"]
    pre = ["form"] if slab else ["beams"]
    add("cut", "Cut and nail wall frames flat, sheet them", 1, 5, pre, stage="cut", why="Work on the ground beside the house while the floor is built" + (" or the concrete sets." if slab else "."))
    add("walls", "Raise the outside walls", 2, 5, ["cut"] + floor, gear="Wall jacks or 4 people for each lift, long props", why="Start with two walls that meet in a corner and nail them together: the corner stands alone. Go round from there. Each new piece leans on the last. Props stay until the ceiling sheet is on.")
    add("trusses", "Set the {} and brace them".format("rafters" if mono else "trusses"), 3, 5, ["walls"], gear="Mobile crane, half a day; safety harness", why="Prop the first one to the ground at the gable. Tie every next one to it with boards, or the row can fall like dominoes.")
    add("roofing", "Straps, underlay, battens and roof sheets", 2, 4, ["trusses"], gear="Scaffold on both long sides, edge rails", why="Straps go on before the crew walks on the roof.")
    if p["heating"] in ("stove", "combo"):
        add("flue", "Flue through the roof", 1, 2, ["roofing"], "stove fitter", stage="heat", gear="Roof ladder")
    add("barrier", "Wind barrier and outside insulation", 1, 4, ["walls"], gear="Scaffold")
    add("windows", "Windows and outside door", 2, 3, ["barrier", "roofing"], gear="Suction cups, window lifter for panes above 80 kg", why="From now on the house is closed and inside work no longer depends on weather.")
    add("cladding", "Battens, cladding, gutters and eaves", 1, 4, ["windows"], gear="Scaffold", why="Good parallel job for dry days.")
    add("inner", "Interior wall frames", 1, 3, ["roofing"], zone="in")
    add("cavity", "Battens for the service cavity", 1, 3, ["insul"], zone="in", why="They stand on top of the taped vapour barrier. Pipes and cables go between them, so nothing pierces it.")
    run = ["cavity"] if h("Service cavity") else ["inner", "windows"]
    add("pipes", "Water, drain and heating pipes in the walls", 1, 2, run, "plumber", zone="in", stage="services")
    add("cables", "Cables, boxes and ducts", 1, 2, run, "electrician", zone="in", stage="services")
    add("insul", "Wall insulation and vapour barrier", 1, 4, ["windows", "inner"] + ([] if h("Service cavity") else ["pipes", "cables"]), zone="in", why="Tape every joint, then test the air-tightness before anything covers it.")
    add("ceiling", "Ceiling barrier, battens and boards; roof insulation", 2, 4, ["insul", "cables"], gear="Board lift, blowing machine for loose wool", zone="in", why="The ceiling sheet stiffens the house. Wall props may go after it.")
    add("lining", "Wall boards on all walls", 1, 4, ["ceiling", "pipes", "cables"], zone="in", why="Heavy sheets are easier with two.")
    add("tiles", "Waterproofing and tiles", 1, 2, ["lining"], wait=1, zone="in", stage="finish", why="Primer, membrane, glue and grout each need a day to dry.")
    add("paint", "Fill, sand and paint", 1, 3, ["lining"], wait=1, zone="in", stage="finish", why="Fill one room while the last one dries.")
    if h("Warm floor"):
        add("loops", "Warm floor pipes and plates", 1, 2, ["lining"], "plumber", zone="in", stage="heat")
    add("floors", "Floor finish", 1, 3, ["paint"] + (["loops"] if h("Warm floor") else []), zone="in", stage="finish")
    add("kitchen", "Kitchen, doors and trim", 1, 3, ["floors"], zone="in", stage="finish")
    add("heat", "Heat source, tank and fixtures", 1, 2, ["tiles", "paint", "pipes"], "plumber", zone="in")
    add("elec", "Fuse board, switches and lamps", 1, 2, ["paint", "cables"], "electrician", zone="in", stage="finish")
    add("end", "Tests, papers and cleaning", 1, 3, ["heat", "elec", "kitchen", "cladding"], zone="in", stage="finish", why="Electrical test, air-tightness, ventilation flows, chimney sweep if there is a stove.")
    have = {t["id"] for t in T}
    for t in T:
        t["pre"] = [x for x in t["pre"] if x in have]
        t["hours"] = round(max(2, t["hours"]), 1)
    return T, steps


def plan(T, crew, shake=None):
    """Hands out people every half day. Longest chain of remaining work goes first; shake varies the order a little."""
    by, tail = {t["id"]: t for t in T}, {}

    def rest(i):
        if i not in tail:
            t = by[i]
            tail[i] = t["hours"] / t["hi"] / 8 + t["wait"] + max([rest(q["id"]) for q in T if i in q["pre"]] + [0])
        return tail[i]
    rank = {t["id"]: rest(t["id"]) * (1 + (shake.uniform(-.35, .35) if shake else 0)) for t in T}
    left, free_at, start, end, use, log = {t["id"]: t["hours"] for t in T}, {}, {}, {}, {}, []
    now = 0
    while left and now < 1200:
        ready = sorted((i for i in left if all(x in end and end[x] + by[x]["wait"] * 2 <= now for x in by[i]["pre"])), key=lambda i: (-(i in start) * 2 - rank[i]))
        hands, trades, got = crew, set(), {}
        for i in ready:
            t = by[i]
            if t["trade"] != "crew":
                if t["trade"] not in trades:
                    trades.add(t["trade"]); got[i] = t["hi"] if t["trade"] == "pile team" else 1
                continue
            lo = min(crew, t["lo"])
            if hands >= lo:
                got[i] = lo; hands -= lo
        for i in ready:
            while i in got and by[i]["trade"] == "crew" and hands and got[i] < by[i]["hi"] and got[i] * HALF < left[i]:
                got[i] += 1; hands -= 1
        for i, k in got.items():
            start.setdefault(i, now)
            use.setdefault(i, []).append((now, k))
            left[i] -= k * HALF
            if left[i] <= 0:
                end[i] = now + 1
                del left[i]
        log.append((sum(k for i, k in got.items() if by[i]["trade"] == "crew"), len(got)))
        now += 1
    return now, start, end, use, log


def best(T, crew, tries):
    rnd = random.Random(4)
    out = plan(T, crew)
    for _ in range(tries):
        x = plan(T, crew, rnd)
        if x[0] < out[0]:
            out = x
    return out


def build(p, s, rows):
    T, steps = tasks(p, s, rows)
    n, start, end, use, log = best(T, p["crew"], 24)
    by = {t["id"]: t for t in T}
    out = []
    for t in sorted(T, key=lambda t: (start[t["id"]], end[t["id"]])):
        i = t["id"]
        people = max(k for _, k in use[i])
        beside = [by[q]["name"] for q in start if q != i and start[q] < end[i] and end[q] > start[i]]
        out.append(dict(id=i, name=t["name"], hours=round(t["hours"]), start=start[i] / 2, end=end[i] / 2, wait=t["wait"], people=people, helpers=max(0, t["lo"] - p["crew"]) if t["trade"] == "crew" else 0, trade=t["trade"], gear=t["gear"], why=t["why"], stage=t["stage"], zone=t["zone"], beside=beside[:3],
                        blocks=[(a / 2, k) for a, k in use[i]]))
    busy = sum(a for a, _ in log)
    crews = []
    for c in range(1, 7):
        d = n if c == p["crew"] else best(T, c, 4)[0]
        crews.append(dict(crew=c, days=d / 2, hours=round(sum(t["hours"] for t in T if t["trade"] == "crew"))))
    sequence.windows(steps, out)
    steps.sort(key=lambda q: (q["start"], q["end"]))
    for q in steps:
        q.update(hours=round(q["hours"], 1), cost=round(q["cost"]), rows=[[x["name"], round(x["qty"], 2), x["unit"], round(x["cost"]), round(x["share"], 2)] for x in q["rows"]])
    tight = max(end[i] for i in ("windows",)) / 2
    return dict(tasks=out, days=n / 2, weeks=round(n / 10, 1), busy=round(busy / max(1, n * p["crew"]) * 100), crews=crews, steps=steps, closed=tight, crew=p["crew"])
