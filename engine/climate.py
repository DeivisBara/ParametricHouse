"""Riga climate and sun position."""
import math

DAYS = [31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31]
MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
TEMP = [-2.3, -3.3, 0.7, 6.8, 11.8, 15.7, 18.8, 17.4, 12.7, 7.2, 2.3, -1.3]   # monthly normals, station 26422
# Latvian building climatology (Cabinet Regulation 584, tables 16-27, Riga), kWh/m2 a day.
DIRECT = dict(E=[.17, .35, .64, 1.09, 1.64, 1.64, 1.51, 1.25, .85, .52, .18, .13], N=[0, 0, 0, .03, .18, .29, .22, .06, 0, 0, 0, 0],
              S=[.55, .94, 1.28, 1.60, 1.58, 1.25, 1.35, 1.53, 1.49, 1.21, .55, .40], W=[.14, .32, .64, 1.16, 1.73, 1.74, 1.66, 1.33, .82, .45, .17, .10])
DIFFUSE = [.12, .28, .59, .90, 1.12, 1.27, 1.27, 1.06, .73, .38, .16, .08]    # on any wall
LAT = 56.95


def wall_azimuth(wall, facing):
    """Compass direction a wall looks to. facing is the direction of the entrance side."""
    return (facing + dict(S=0, N=180, E=-90, W=90)[wall]) % 360


def direct_on(azimuth, month):
    """Direct sun on a wall of any direction, blended between the two nearest tabulated directions."""
    dirs, a = "NESW", azimuth % 360
    i = int(a // 90)
    f = math.sin(math.radians(a - 90 * i)) ** 2
    return DIRECT[dirs[i]][month] * (1 - f) + DIRECT[dirs[(i + 1) % 4]][month] * f


def sun(day, hour):
    """Altitude and compass azimuth in degrees at solar time."""
    dec = math.radians(23.45 * math.sin(math.radians(360 * (284 + day) / 365)))
    h, lat = math.radians(15 * (hour - 12)), math.radians(LAT)
    s = math.sin(lat) * math.sin(dec) + math.cos(lat) * math.cos(dec) * math.cos(h)
    alt = math.asin(max(-1, min(1, s)))
    az = math.atan2(-math.cos(dec) * math.sin(h), math.sin(dec) * math.cos(lat) - math.cos(dec) * math.sin(lat) * math.cos(h))
    return math.degrees(alt), math.degrees(az) % 360


DATES = [("dec", "21 December", 355), ("mar", "21 March or September", 80), ("jun", "21 June", 172)]
PATHS = {k: [(t / 4, *(round(v, 2) for v in sun(d, t / 4))) for t in range(12, 92) if sun(d, t / 4)[0] > 0] for k, _, d in DATES}
