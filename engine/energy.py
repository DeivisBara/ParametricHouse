"""Monthly energy balance, room heat loads and daylight."""
import math
from . import climate
from .structure import CAT

PRICE = dict(electricity=0.185, firewood=0.045)   # EUR per kWh with VAT and network; wood is an estimate per kWh of fuel
WOOD_SHARE = 0.35                                 # heat from the stove when it works beside a heat pump, assumption
STACK = 1500                                      # kWh in one stacked m3 of dry birch, assumption


def cop(p, closed=0.0):
    """Heat out per unit of energy in. closed is the share of heat needed in rooms the living-room unit cannot reach."""
    h = CAT["heating"][p["heating"]]
    if p["heating"] in ("airair", "combo"):   # about half of that share comes from electric panels
        f = closed / 2
        return round(1 / (f + (1 - f) / h["cop"]), 2)
    return h["cop"] if p["heating"] != "airwater" else 3.4 if p["emit"] == "floor" else 2.8


def balance(p, e, area, wins):
    """Monthly method of ISO 13790: losses, gains and how much of the gains is useful."""
    w = CAT["window"][p["window"]]
    H, net = e["H"], area["net"]
    a = 1 + 30 * net / H / 15                                       # light timber building, 30 Wh/m2K
    months = []
    for m in range(12):
        hours = climate.DAYS[m] * 24
        loss = max(0, H * (20 - climate.TEMP[m]) * hours / 1000)
        people = 3.0 * net * hours / 1000
        sun = sum(0.75 * 0.9 * w["g"] * wd * ht * (climate.direct_on(climate.wall_azimuth(side, p["facing"]), m) * 0.9 + climate.DIFFUSE[m])
                  for side, _, wd, ht, kind in wins if kind == "window") * climate.DAYS[m]
        g = (people + sun) / loss if loss else 9
        eta = 1 / g if g > 8 else (1 - g ** a) / (1 - g ** (a + 1)) if abs(g - 1) > 1e-6 else a / (a + 1)
        months.append(dict(name=climate.MONTHS[m], loss=round(loss), people=round(people), sun=round(sun), useful=round(eta * (people + sun)), heat=round(max(0, loss - eta * (people + sun)))))
    return months


def daylight(p, rooms, wins, li, wi):
    """Average daylight factor and direct sun for each lived-in room."""
    T = CAT["window"][p["window"]]["tv"] * 0.75
    theta = 90 - math.degrees(math.atan(p["overhang"] / 1.0)) * 0.6 - 10
    out = []
    for r in rooms:
        if r["kind"] not in ("day", "bed", "master"):
            continue
        x0, y0, x1, y1 = r["box"]
        mine = [w for w in wins if w[4] == "window" and ((w[0] == "S" and y0 < .01 or w[0] == "N" and y1 > wi - .01) and x0 <= w[1] <= x1 or (w[0] == "W" and x0 < .01 or w[0] == "E" and x1 > li - .01) and y0 <= w[1] <= y1)]
        glass = sum(w[2] * w[3] for w in mine)
        A = 2 * r["area"] + 2 * (x1 - x0 + y1 - y0) * p["height"]
        df = 0.9 * glass * theta * T / (A * (1 - 0.5 ** 2))
        hours = {}
        for key, _, _ in climate.DATES:
            n = 0
            for t, alt, az in climate.PATHS[key]:
                n += any(alt > 4 and math.cos(math.radians(az - climate.wall_azimuth(w[0], p["facing"]))) > 0.1 for w in mine)
            hours[key] = n / 4
        dark = 0                                                    # hours a year between 7 and 23 below 150 lux
        for m in range(12):
            d = sum(climate.DAYS[:m]) + 15
            for h in range(7, 23):
                alt = climate.sun(d, h + 0.5)[0]
                sky = 300 + 21000 * math.sin(math.radians(alt)) if alt > 0 else 0
                dark += climate.DAYS[m] * (sky * df / 100 < 150)
        out.append(dict(name=r["name"], area=r["area"], glass=round(glass, 1), df=round(df, 1), sun=hours, dark=dark))
    return out


def room_loads(p, e, rooms, wins, li, wi, net):
    """Heat each room needs on the coldest day, W."""
    U, out, h = e["U"], [], p["height"] + 0.3
    vent = next(x["value"] for x in e["parts"] if x["name"] == "Ventilation") / net
    other = next(x["value"] for x in e["parts"] if x["name"] == "Junctions") / net
    for r in rooms:
        x0, y0, x1, y1 = r["box"]
        ext = (x1 - x0) * ((y0 < .01) + (y1 > wi - .01)) + (y1 - y0) * ((x0 < .01) + (x1 > li - .01))
        mine = [w for w in wins if (w[0] == "S" and y0 < .01 or w[0] == "N" and y1 > wi - .01) and x0 <= w[1] <= x1 or (w[0] == "W" and x0 < .01 or w[0] == "E" and x1 > li - .01) and y0 <= w[1] <= y1]
        glass = sum(w[2] * w[3] for w in mine)
        wall = max(0, ext * h - glass)
        out.append(round((U["wall"] * wall + U["window"] * glass + (U["roof"] + U["floor"] + vent + other) * r["area"] * 1.08) * 41 / 10) * 10)
    return out


def summary(p, months, e, light, closed):
    h, c = CAT["heating"][p["heating"]], cop(p, closed)
    heat = sum(m["heat"] for m in months)
    people = p["bedrooms"] + 1
    logs = heat * WOOD_SHARE / 0.75 if p["heating"] == "combo" else 0      # firewood burnt beside the heat pump
    bought = heat * (1 - WOOD_SHARE if logs else 1) / c
    hot = people * 700
    lights = 2.5 * sum(r["dark"] * r["area"] for r in light) / 1000 * 0.5 + 60    # 2.5 W/m2 of LED, half the rooms in use
    appliances = 700 + 450 * people
    elec = hot + lights + appliances + (bought if h["fuel"] == "electricity" else 0)
    pv, used = p["pv"] * 950, min(p["pv"] * 950 * 0.35, elec)
    heat_cost = bought * PRICE[h["fuel"]] + logs * PRICE["firewood"]
    total = (elec - used) * PRICE["electricity"] + (heat_cost if h["fuel"] == "firewood" else logs * PRICE["firewood"])
    return dict(heat=heat, cop=c, bought=round(bought), fuel=h["fuel"], hot=round(hot), lights=round(lights), appliances=round(appliances), electricity=round(elec), pv=pv, pv_used=round(used),
                heat_cost=round(heat_cost), total_cost=round(total), stacks=round(heat / STACK / 0.75, 1),                 month_peak=max(months, key=lambda m: m["heat"])["name"], peak_month_cost=round(max(m["heat"] for m in months) * heat_cost / max(1, heat)), logs=round(logs),
                panels=round(e["peak_kw"] / 1.0, 1), price=PRICE)
