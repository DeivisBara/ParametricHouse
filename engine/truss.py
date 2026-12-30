"""Pinned trusses solved exactly by the balance of forces at every joint. Tension is positive."""
import math

KINDS = {  # top joints and bottom joints as shares of the span; webs join a top joint to a bottom joint by index
    "king": dict(label="King post, 1 web", top=[0.5], bottom=[0.5], webs=[(0, 0)], note="Fewest pieces. Good to about 5 m; the rafters are long between joints."),
    "queen": dict(label="King post with two struts, 3 webs", top=[.25, .5, .75], bottom=[.5], webs=[(0, 0), (1, 0), (2, 0)], note="Easy to build on site. The ceiling tie is long between joints. To about 8 m."),
    "fink": dict(label="Fink (W), 4 webs", top=[.25, .5, .75], bottom=[1 / 3, 2 / 3], webs=[(0, 0), (1, 0), (1, 1), (2, 1)], note="The usual house truss. Little timber, short bays, 6 to 11 m."),
    "howe": dict(label="Howe, 5 webs", top=[.25, .5, .75], bottom=[.25, .5, .75], webs=[(0, 0), (0, 1), (1, 1), (2, 1), (2, 2)], note="Vertical posts and diagonals. Short ceiling bays, suits heavy ceilings."),
    "fan": dict(label="Fan, 6 webs", top=[1 / 6, 1 / 3, .5, 2 / 3, 5 / 6], bottom=[1 / 3, 2 / 3], webs=[(0, 0), (1, 0), (2, 0), (2, 1), (3, 1), (4, 1)], note="Short rafter bays, so thinner rafters. For wide spans or heavy snow."),
}


def solve(A, b):
    n = len(b)
    M = [row[:] + [v] for row, v in zip(A, b)]
    for i in range(n):
        k = max(range(i, n), key=lambda r: abs(M[r][i]))
        M[i], M[k] = M[k], M[i]
        for r in range(n):
            if r != i and M[r][i]:
                f = M[r][i] / M[i][i]
                M[r] = [x - f * y for x, y in zip(M[r], M[i])]
    return [M[i][n] / M[i][i] for i in range(n)]


def geometry(kind, W, rise):
    """Joints and bars. Joint 0 is the left support, 1 the right one."""
    k = KINDS[kind]
    P = [(0, 0), (W, 0)] + [(W * f, rise * (1 - abs(2 * f - 1))) for f in k["top"]] + [(W * f, 0) for f in k["bottom"]]
    t, b = [2 + i for i in range(len(k["top"]))], [2 + len(k["top"]) + i for i in range(len(k["bottom"]))]
    chain = lambda ids, name: [(a, c, name) for a, c in zip([0] + ids, ids + [1])]
    return P, chain(t, "top") + chain(b, "bottom") + [(t[a], b[c], "web") for a, c in k["webs"]], t, b


def forces(W, rise, top, bottom, kind="fink"):
    """top and bottom are line loads in kN per m of plan on one truss."""
    P, B, t, b = geometry(kind, W, rise)
    n = len(P)
    down = [0.0] * n
    for ids, w in ((t, top), (b, bottom)):
        line = [0] + ids + [1]
        for a, c in zip(line, line[1:]):
            half = w * (P[c][0] - P[a][0]) / 2
            down[a] += half; down[c] += half
    A, v = [[0.0] * (2 * n) for _ in range(2 * n)], [0.0] * (2 * n)
    for k, (i, j, _) in enumerate(B):
        L = math.dist(P[i], P[j])
        c, s = (P[j][0] - P[i][0]) / L, (P[j][1] - P[i][1]) / L
        A[2 * i][k] += c; A[2 * i + 1][k] += s
        A[2 * j][k] -= c; A[2 * j + 1][k] -= s
    m = len(B)
    A[0][m] = A[1][m + 1] = A[3][m + 2] = 1.0                        # supports: left holds both ways, right only upwards
    for i, d in enumerate(down):
        v[2 * i + 1] = d
    x = solve(A, v)
    return P, [dict(a=i, b=j, kind=k, force=f, length=math.dist(P[i], P[j])) for (i, j, k), f in zip(B, x)], x[m + 1]
