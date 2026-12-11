"""Gates between the city levels (user request: "add gates between levels too").
1. The two avenue gatehouses get REAL gates: a row of fence gates across the passage (left OPEN so traffic flows;
   anyone can shut them by hand) under the raised portcullis.
2. New stair gate-towers on the east, west and north sides of both cliffs (slums <-> mid city, mid <-> upper city):
   a square fortified tower against the cliff foot with a spiral stair around a lit pillar, a door at the bottom,
   and at the top a postern (short passage with a door) through the city wall onto the upper terrace.
All spots are searched so the tower and its doorstep stay clear of every planned building."""
import math
import arch as A
from mc import stairs, slab

DIRS = {"east": (1, 0), "west": (-1, 0), "south": (0, 1), "north": (0, -1)}
OPP = {"north": "south", "south": "north", "east": "west", "west": "east"}

def gatehouse_gates(w, C, cz_face, gy, wood):
    """fence gates across the 7-wide passage at the gatehouse's outer face line (left open)."""
    for x in range(C - 3, C + 4):
        w.set(x, gy + 1, cz_face, f"{wood}_fence_gate[facing=south,in_wall=false,open=true,powered=false]")

def _ring(lo_a, hi_a, lo_b, hi_b):
    """perimeter cells of the interior rectangle, in walking order (counter-clockwise in a, b)."""
    cells = []
    for a in range(hi_a, lo_a, -1): cells.append((a, lo_b))      # inward along b=lo
    for b in range(lo_b, hi_b): cells.append((lo_a, b))
    for a in range(lo_a, hi_a): cells.append((a, hi_b))
    for b in range(hi_b, lo_b, -1): cells.append((hi_a, b))
    return cells

def stair_tower(w, C, R, ylow, yhigh, out, shift, ground, flag=("white", "yellow"), s=0):
    """tower outside the cliff at radius R on the `out` side, shifted `shift` blocks sideways.
    Local frame: a = distance outward from the centre, b = sideways."""
    ox, oz = DIRS[out]; tx, tz = -oz, ox
    P = lambda a, b: (C + ox * a + tx * (b + shift), C + oz * a + tz * (b + shift))
    a0, a1 = R + 1, R + 7                              # tower walls (outer box)
    top = yhigh + 6
    foot = min(ground(*P(a, b)) for a in range(a0, a1 + 1) for b in range(-3, 4)) - 1
    # shell + interior
    for a in range(a0, a1 + 1):
        for b in range(-3, 4):
            x, z = P(a, b)
            edge = a in (a0, a1) or b in (-3, 3)
            corner = a in (a0, a1) and b in (-3, 3)
            for y in range(foot, top + 1):
                if edge:
                    w.set(x, y, z, A.mix(A.PALE, x, y, z, s) if corner and (y - ylow) % 3 == 0 else A.fort_tex(x, y, z, ylow, top, s))
                elif y <= ylow:
                    w.set(x, y, z, A.mix(A.FORT_BASE, x, y, z, s))
                elif a0 + 2 <= a <= a1 - 2 and -1 <= b <= 1:   # central pillar, lit every 5 blocks
                    w.set(x, y, z, "shroomlight" if (y - ylow) % 5 == 3 and (a, b) != (a0 + 3, 0) else A.mix(A.FORT_BODY, x, y, z, s))
                else:
                    w.set(x, y, z, "air")
    # roof deck, machicolated parapet with merlons, a banner on the outer face
    for a in range(a0 - 0, a1 + 2):
        for b in range(-4, 5):
            x, z = P(a, b)
            rim = a in (a0, a1 + 1) or b in (-4, 4)
            if a == a1 + 1 or b in (-4, 4):
                w.set(x, top - 1, z, stairs("red_sandstone", OPP[out] if a == a1 + 1 else _side(out, b), "top"))
            w.set(x, top, z, A.mix(A.PALE, x, top, z, s) if rim else "smooth_red_sandstone")
            if rim and (a + b) % 2 == 0:
                w.set(x, top + 1, z, A.mix(A.FORT_BODY, x, top + 1, z, s))
                w.set(x, top + 2, z, slab("smooth_sandstone"))
    bx, bz = P(a1 + 1, 0)
    w.set(bx, top - 3, bz, f"{flag[0]}_wall_banner[facing={out}]")
    # arrow slits on the three free faces
    for y0 in range(ylow + 6, top - 3, 6):
        for (a, b) in ((a1, -1), (a1, 1), (a0 + 3, -3), (a0 + 3, 3)):
            x, z = P(a, b)
            for y in (y0, y0 + 1):
                w.set(x, y, z, "air")
    # the spiral stair: flat cells first so the climb ends at the inner cell (a0+1, 0)
    ring = _ring(a0 + 1, a1 - 1, -2, 2)
    i0 = ring.index((a1 - 1, 0)); ring = ring[i0:] + ring[:i0]          # start at the bottom door
    i_top = ring.index((a0 + 1, 0))
    D = yhigh - ylow
    flat = (i_top - D) % len(ring)
    n = flat + D
    feet = []
    for k in range(n + 1):
        a, b = ring[k % len(ring)]
        fy = ylow + 1 + max(0, k - flat)
        feet.append(((a, b), fy))
    for k, ((a, b), fy) in enumerate(feet):
        x, z = P(a, b)
        if k == 0 or fy == feet[k - 1][1]:
            w.set(x, fy - 1, z, "smooth_red_sandstone")
        else:
            px, pz = P(*feet[k - 1][0])
            d = _dir(px, pz, x, z)
            w.set(x, fy - 1, z, stairs("red_sandstone", d))
    # bottom door (outer face) and the top postern (inner face, through the city wall)
    x, z = P(a1, 0)
    A.door(w, x, ylow + 1, z, "dark_oak", out)
    for a in range(a1 + 1, a1 + 3):                     # a clear doorstep
        x, z = P(a, 0)
        g = ground(x, z)
        for y in range(g + 1, g + 4):
            w.set(x, y, z, "air")
    x, z = P(a0, 0)
    A.door(w, x, yhigh + 1, z, "dark_oak", OPP[out])
    # postern: carve inward until the passage opens onto free upper ground (or a max length)
    a = a0 - 1
    while a > R - 16:
        x, z = P(a, 0)
        free = w.get(x, yhigh + 1, z) == "air" and w.get(x, yhigh + 2, z) == "air" and _solid(w.get(x, yhigh, z))
        if free and a < R - 3:
            break
        w.set(x, yhigh, z, "smooth_red_sandstone")
        w.set(x, yhigh + 1, z, "air"); w.set(x, yhigh + 2, z, "air")
        if w.get(x, yhigh + 3, z) == "air":
            w.set(x, yhigh + 3, z, A.mix(A.PALE, x, yhigh + 3, z, s))
        a -= 1
    (bx_, bz_), (tx_, tz_) = P(a1 + 1, 0), P(a, 0)
    return dict(bottom=(bx_, ylow + 1, bz_), top=(tx_, yhigh + 1, tz_), out=out)

def _dir(px, pz, x, z):
    return "east" if x > px else "west" if x < px else "south" if z > pz else "north"

def _side(out, b):
    ox, oz = DIRS[out]; tx, tz = -oz, ox
    sx, sz = (tx, tz) if b > 0 else (-tx, -tz)
    return _dir(0, 0, -sx, -sz)

def _solid(b):
    return b != "air" and not any(k in b for k in ("water", "lava", "door", "fence", "trapdoor", "slab", "carpet", "sign", "torch", "lantern"))

def build(w, C, RU, YU, RM, YM, ground, feats):
    """called from city.py after the walls + gatehouses, before the buildings. Returns the towers built."""
    gatehouse_gates(w, C, C + RM - 4, YM, "dark_oak")
    gatehouse_gates(w, C, C + RU - 4, YU, "spruce")
    def hits(R, out, shift):
        """planned features the tower (+ doorstep) or its postern path would overlap"""
        ox, oz = DIRS[out]; tx, tz = -oz, ox
        hit = set()
        for a in range(R - 16, R + 11):
            for b in range(-5, 6):
                if not (a > R - 2 or b in (-1, 0, 1)): continue
                x, z = C + ox * a + tx * (b + shift), C + oz * a + tz * (b + shift)
                for i, f in enumerate(feats):
                    x0, z0, x1, z1 = f["rect"]
                    if x0 - 1 <= x <= x1 + 1 and z0 - 1 <= z <= z1 + 1:
                        hit.add(i)
        return hit
    # a few ordinary homes in the way (slum shacks, plain mid-city houses) are left out of the plan;
    # nothing else (wall towers, shops, villas, special buildings) is ever touched
    movable = lambda f: f["kind"] == "slum" or (f["kind"] == "mid" and not f.get("shop") and f["label"] == "house")
    built, removed = [], set()
    for (R, ylow, yhigh, flag, s) in ((RU, YM, YU, ("white", "yellow"), 3), (RM, 0, YM, ("red", "yellow"), 4)):
        for out in ("east", "west", "north"):
            best = None
            for k in range(0, 121):
                shift = (k + 1) // 2 * (1 if k % 2 else -1)
                h = hits(R, out, shift)
                if all(movable(feats[i]) for i in h) and len(h) <= 3 and (best is None or len(h) < len(best[1])):
                    best = (shift, h)
                    if not h: break
            if best is None:
                built.append(dict(R=R, out=out, failed=True)); continue
            shift, h = best
            removed |= h
            t = stair_tower(w, C, R, ylow, yhigh, out, shift, ground, flag, s)
            t.update(R=R, shift=shift, removed=[feats[i]["label"] for i in h]); built.append(t)
    return built, removed
