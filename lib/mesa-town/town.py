"""Canyon Cliff City - main generator."""
import math, random, sys, time, pickle
import numpy as np
from mc import World, FACES, OPP, LEFT, stairs, slab, name, is_full
import terrain as T
from terrain import C, TOP, LEDGE
import buildings as Bd

t0 = time.time()
w = World(600, 600, -12, 75, seed=11)
rnd = w.rnd
Hm, HOODOOS, BANDS = T.generate(w)
N = 600
occ = np.zeros((N, N), bool)          # reserved ground (roads, walls, buildings, plazas)
road = np.zeros((N, N), np.int8)      # 1 = lower road, 2 = upper road
LOG = []

def log(*a):
    LOG.append(" ".join(str(x) for x in a)); print(*a)

def reserve(x0, z0, x1, z1):
    occ[max(0, x0):x1 + 1, max(0, z0):z1 + 1] = True

def isfree(x0, z0, x1, z1):
    if x0 < 2 or z0 < 2 or x1 > N - 3 or z1 > N - 3:
        return False
    return not occ[x0:x1 + 1, z0:z1 + 1].any()

def polar(a_deg, r):
    a = math.radians(a_deg)
    return C + r * math.cos(a), C + r * math.sin(a)

def surf_y(x, z):
    return w.top(x, z)

# ============================================================================ ROADS
UP_ROAD = lambda: rnd.choice(["smooth_red_sandstone"] * 5 + ["cut_red_sandstone", "chiseled_red_sandstone"])
LO_ROAD = lambda: rnd.choice(["packed_mud"] * 3 + ["dirt_path"] * 3 + ["coarse_dirt", "mud_bricks"])
def paint_road(x, z, kind):
    if not (0 <= x < N and 0 <= z < N):
        return
    y = TOP if kind == 2 else 0
    if Hm[x, z] != (TOP if kind == 2 else 0):
        return
    w.set(x, y, z, UP_ROAD() if kind == 2 else LO_ROAD())
    for yy in range(y + 1, y + 4):
        w.set(x, yy, z, "air")
    road[x, z] = kind
    occ[x, z] = True

X, Z = np.meshgrid(np.arange(N), np.arange(N), indexing="ij")
R = np.hypot(X - C, Z - C)
# upper: ring around the hall plaza, main avenue south to the stair
for x, z in zip(*np.nonzero((R >= 28.5) & (R <= 32.5))):
    paint_road(x, z, 2)
for x, z in zip(*np.nonzero((R < 24))):
    paint_road(x, z, 2)                    # hall plaza (hall built on top)
for z in range(300, 356):
    for x in range(297, 304):
        paint_road(x, z, 2)
# lower: ring road + main avenue + radials
for x, z in zip(*np.nonzero((R >= 107.5) & (R <= 112.5))):
    paint_road(x, z, 1)
for z in range(394, 600):
    for x in range(297, 304):
        if z < 446 or z > 454:
            paint_road(x, z, 1)
for x in range(297, 304):                      # radial north
    for z in range(150, 223):
        paint_road(x, z, 1)
for z in range(297, 304):                      # radial east / west
    for x in list(range(377, 450)) + list(range(150, 223)):
        paint_road(x, z, 1)
log("roads", round(time.time() - t0, 1))

# ============================================================================ GRAND STAIR + TRENCH
STAIR_MAT = "red_sandstone"
for k in range(1, 17):                          # flight A: canyon floor -> ledge
    z = 394 - k
    for x in range(296, 305):
        for y in range(1, k):
            w.set(x, y, z, rnd.choice(["red_sandstone", "cut_red_sandstone"]))
        if x in (296, 304):
            w.set(x, k, z, "cut_red_sandstone")
            w.set(x, k + 1, z, "red_sandstone_wall[east=none,west=none,north=none,south=none,up=true,waterlogged=false]")
        else:
            w.set(x, k, z, stairs("red_sandstone", "north"))
        for y in range(k + 2 if x in (296, 304) else k + 1, k + 5):
            w.set(x, y, z, "air")
reserve(294, 377, 306, 396)
for z in range(370, 378):                       # landing on the ledge
    for x in range(296, 305):
        w.set(x, LEDGE, z, "cut_red_sandstone")
        for y in range(LEDGE + 1, LEDGE + 5):
            w.set(x, y, z, "air")
for k in range(17, 33):                         # flight B: carved trench up to the plateau
    z = 370 - (k - 17)
    for x in range(297, 304):
        w.set(x, k - 1, z, "red_sandstone")
        w.set(x, k, z, stairs("red_sandstone", "north"))
        for y in range(k + 1, TOP + 12):
            w.set(x, y, z, "air")
    for x in (296, 304):                        # rail along the trench rim
        w.set(x, TOP + 1, z, "red_sandstone_wall[east=none,west=none,north=none,south=none,up=true,waterlogged=false]")
reserve(294, 352, 306, 378)
for z in (379, 386, 393):
    for x in (296, 304):
        y = 394 - z + 1
        w.set(x, y + 1, z, "lantern[hanging=false,waterlogged=false]")
log("stair", round(time.time() - t0, 1))

# ============================================================================ WALLS
def ring_wall(Rin, Rout, g, h, mat, trim, gates, towers_at, tower_r, tower_h, ladders_at):
    cells = np.nonzero((R >= Rin) & (R <= Rout))
    for x, z in zip(*cells):
        x, z = int(x), int(z)
        ang = math.degrees(math.atan2(z - C, x - C)) % 360
        if any(abs((ang - ga + 180) % 360 - 180) * math.pi / 180 * R[x, z] < gw for ga, gw in gates):
            continue
        rr = R[x, z]
        for y in range(g + 1, g + h + 1):
            w.set(x, y, z, trim if y == g + h - 1 else mat())
        for y in range(g - 2, g + 1):
            w.set(x, y, z, "red_sandstone")
        if rr > Rout - 1:                       # outer parapet + merlons
            w.set(x, g + h + 1, z, mat())
            if int(ang * R[x, z] * math.pi / 180) % 2 == 0:
                w.set(x, g + h + 2, z, trim)
        elif rr < Rin + 1:
            w.set(x, g + h + 1, z, slab("cut_red_sandstone"))
        for y in range(g + h + 1 if Rin + 1 <= rr <= Rout - 1 else g + h + 3, g + h + 5):
            w.set(x, y, z, "air")
        occ[x, z] = True
    for ta in towers_at:
        tx, tz = polar(ta, (Rin + Rout) / 2)
        tx, tz = round(tx), round(tz)
        for x in range(tx - 6, tx + 7):
            for z in range(tz - 6, tz + 7):
                d = math.hypot(x - tx, z - tz)
                if d <= tower_r:
                    for y in range(g - 2, g + tower_h + 1):
                        w.set(x, y, z, trim if y in (g + h - 1, g + tower_h) else mat())
                    if d > tower_r - 1:
                        w.set(x, g + tower_h + 1, z, mat())
                        if (x + z) % 2 == 0:
                            w.set(x, g + tower_h + 2, z, trim)
                    else:
                        w.set(x, g + tower_h + 1, z, "air")
                    occ[x, z] = True
                    # walkway tunnel through the tower
                    if Rin + 1 <= R[x, z] <= Rout - 1:
                        w.set(x, g + h + 1, z, "air"); w.set(x, g + h + 2, z, "air")
        w.set(tx, g + tower_h + 1, tz, "lantern[hanging=false,waterlogged=false]")
    # ladders on the inner face
    for la in ladders_at:
        for rr in np.arange(Rin - 0.5, Rin - 3, -0.5):
            lx, lz = polar(la, rr)
            lx, lz = round(lx), round(lz)
            if not occ[lx, lz] or not (Rin <= R[lx, lz]):
                # find wall neighbour along dominant axis toward outside
                vx, vz = lx - C, lz - C
                d = ("east" if vx > 0 else "west") if abs(vx) > abs(vz) else ("south" if vz > 0 else "north")
                bx, bz = lx + FACES[d][0], lz + FACES[d][2]
                if Rin <= R[bx, bz] <= Rout and w.get(lx, g + 1, lz) == "air":
                    for y in range(g + 1, g + h + 1):
                        if not is_full(w.get(bx, y, bz)):
                            break
                    else:
                        for y in range(g + 1, g + h + 1):
                            w.set(lx, y, lz, f"ladder[facing={OPP[d]},waterlogged=false]")
                        w.set(bx, g + h + 1, bz, "air") if w.get(bx, g + h + 1, bz).startswith("cut_red_sandstone_slab") else None
                        occ[lx, lz] = True
                        break

INNER_MAT = lambda: rnd.choice(["smooth_red_sandstone"] * 4 + ["cut_red_sandstone"])
OUTER_MAT = lambda: rnd.choice(["red_sandstone"] * 5 + ["cut_red_sandstone", "chiseled_red_sandstone"])
ring_wall(63.5, 66.5, TOP, 7, INNER_MAT, "white_terracotta", gates=[(90, 0)],
          towers_at=[0, 45, 135, 180, 225, 270, 315, 78, 102], tower_r=4.2, tower_h=12,
          ladders_at=[20, 160, 200, 250, 340])
# gate arch over the trench (inner wall, south)
for z in range(360, 370):
    for x in range(296, 305):
        if 63.5 <= R[x, z] <= 66.5:
            k = 370 - z + 17
            for y in range(k + 5, TOP + 8):
                w.set(x, y, z, "cut_red_sandstone" if y == k + 5 else INNER_MAT())
            for y in range(TOP + 8, TOP + 9):
                w.set(x, y, z, slab("cut_red_sandstone"))
ring_wall(148.5, 151.5, 0, 12, OUTER_MAT, "cut_red_sandstone", gates=[(90, 4.5), (0, 2.5), (180, 2.5), (270, 2.5)],
          towers_at=[a for a in range(0, 360, 30) if a not in (90,)] + [84, 96], tower_r=4.2, tower_h=17,
          ladders_at=[15, 45, 75, 105, 135, 165, 195, 225, 255, 285, 315, 345])
# gate arches (outer wall): lintel + portcullis bars over each opening
for ga, gw, top in ((90, 4.5, 7), (0, 2.5, 5), (180, 2.5, 5), (270, 2.5, 5)):
    for x, z in zip(*np.nonzero((R >= 148.5) & (R <= 151.5))):
        x, z = int(x), int(z)
        ang = math.degrees(math.atan2(z - C, x - C)) % 360
        if abs((ang - ga + 180) % 360 - 180) * math.pi / 180 * R[x, z] < gw:
            for y in range(top + 1, 13):
                w.set(x, y, z, OUTER_MAT())
            w.set(x, 12, z, "cut_red_sandstone")
            w.set(x, top, z, "iron_bars[east=false,west=false,north=false,south=false,waterlogged=false]")
            for y in range(1, top):
                w.set(x, y, z, "air")
            occ[x, z] = True
log("walls", round(time.time() - t0, 1))

# ============================================================================ TOWN HALL
upal = Bd.upper_pal(rnd)
upal.update(wall=lambda: rnd.choice(["white_terracotta"] * 5 + ["smooth_sandstone"]), roof_mat="dark_oak",
            parapet="cut_red_sandstone", cap="cut_red_sandstone_slab")
HR = (287, 287, 313, 313)
hall = Bd.build_house(w, rnd, name_="Town Hall", kind="town hall", levels=[HR, HR], g=TOP, front="south",
                      pal=upal, rooms=["council", "office"], roof="flat", lh=6, porch_lamps=False)
reserve(284, 284, 316, 324)
# grand hall interior: columns + chandeliers + dais
for x in (291, 296, 304, 309):
    for z in (292, 298, 304, 309):
        if w.get(x, TOP + 1, z) == "air":
            for y in range(TOP + 1, TOP + 6):
                w.set(x, y, z, "stripped_jungle_log[axis=y]")
for x, z in ((294, 295), (306, 295), (294, 305), (306, 305), (300, 300)):
    if w.get(x, TOP + 5, z) == "air" and is_full(w.get(x, TOP + 6, z)):
        w.set(x, TOP + 5, z, "chain[axis=y,waterlogged=false]")
        w.set(x, TOP + 4, z, "lantern[hanging=true,waterlogged=false]")
for x in range(296, 305):
    for z in range(289, 292):
        if w.get(x, TOP + 1, z) == "air":
            w.set(x, TOP + 1, z, "smooth_red_sandstone")
w.set(300, TOP + 2, 289, stairs("dark_oak", "north"))
for x in range(298, 303):
    for z in range(293, 311):
        if w.get(x, TOP + 1, z) == "air" and (x, z) not in ((300, 300),):
            w.set(x, TOP + 1, z, "red_carpet")
# pews in the grand hall (chairs face the dais to the north -> backrest/facing south)
for z in (299, 301, 303, 306, 308):
    for x in list(range(292, 297)) + list(range(304, 309)):
        if w.get(x, TOP + 1, z) == "air" and w.get(x, TOP + 1, z + 1) in ("air",) and not (x in (291, 296, 304, 309) and z in (292, 298, 304, 309)):
            w.set(x, TOP + 1, z, stairs("dark_oak", "south"))
for x, z in ((289, 312), (311, 312), (289, 293), (311, 293)):
    if w.get(x, TOP + 1, z) == "air":
        w.set(x, TOP + 1, z, "potted_dead_bush")
# ---- upper floor: four rooms around a cross of partitions
Y2 = TOP + 6
keep = set()
for x in range(288, 313):
    for z in range(288, 313):
        for y in range(Y2 + 1, Y2 + 6):
            b = w.get(x, y, z)
            if b.startswith(("ladder", "jungle_trapdoor")) or "trapdoor" in b:
                keep |= {(x, z), (x, z + 1), (x + 1, z), (x - 1, z), (x, z - 1)}
for x in range(288, 313):
    for z in range(288, 313):
        if (x, z) in keep:
            continue
        for y in range(Y2 + 1, Y2 + 6):
            w.set(x, y, z, "air")
        w.set(x, Y2 + 1, z, "air")
doors2 = {(300, 294), (300, 306), (294, 300), (306, 300)}
for i in range(288, 313):
    for (x, z) in ((300, i), (i, 300)):
        if (x, z) in keep:
            continue
        for y in range(Y2 + 1, Y2 + 6):
            if (x, z) in doors2:
                continue
            w.set(x, y, z, "stripped_jungle_log[axis=y]" if (x, z) == (300, 300) or i in (288, 312) else
                  ("cut_red_sandstone" if y == Y2 + 5 else upal["wall"]()))
for (x, z) in doors2:
    f = "east" if x == 300 else "south"
    Bd.place_door(w, x, Y2 + 1, z, "jungle_door", f)
    for y in (Y2 + 3, Y2 + 4, Y2 + 5):
        w.set(x, y, z, "chiseled_red_sandstone" if y == Y2 + 3 else "cut_red_sandstone")
def fl(x, z, b, y=Y2 + 1):
    if (x, z) not in keep and w.get(x, y, z) == "air" and (x, z) not in doors2 and not any(
            abs(x - dx) + abs(z - dz) == 1 for dx, dz in doors2):
        w.set(x, y, z, b); return True
    return False
def chandelier(x, z):
    if is_full(w.get(x, Y2 + 6, z)):
        w.set(x, Y2 + 5, z, "chain[axis=y,waterlogged=false]"); w.set(x, Y2 + 4, z, "lantern[hanging=true,waterlogged=false]")
    else:
        fl(x, z, "lantern[hanging=false,waterlogged=false]")
# NW: mayor's office
for x in range(289, 300):
    fl(x, 289, "bookshelf"); fl(x, 289, "bookshelf", Y2 + 2)
for x in range(292, 298):
    fl(x, 294, "stripped_jungle_log[axis=x]")
fl(294, 292, stairs("jungle", "north")); fl(295, 295, stairs("jungle", "north")); fl(293, 295, stairs("jungle", "north"))
fl(292, 294 - 1, "lectern[facing=south,has_book=false,powered=false]")
fl(297, 292, "cartography_table"); fl(289, 298, "potted_cactus"); fl(298, 298, "potted_dead_bush")
for x in range(292, 298):
    for z in range(296, 299):
        fl(x, z, "red_carpet")
chandelier(294, 291)
# NE: archive (bookshelf stacks with aisles)
for z in (290, 292, 294, 296):
    for x in range(303, 311):
        if x != 307:
            fl(x, z, "bookshelf"); fl(x, z, "bookshelf", Y2 + 2)
fl(311, 298, "lectern[facing=west,has_book=false,powered=false]"); fl(302, 298, "chest[facing=east,type=single,waterlogged=false]")
chandelier(307, 293); chandelier(307, 298)
# SW: treasury
for x in range(289, 300, 2):
    fl(x, 311, "chest[facing=north,type=single,waterlogged=false]")
for (x, z) in ((292, 305), (293, 305), (292, 306), (296, 305), (296, 306)):
    fl(x, z, "gold_block")
fl(292, 305, "gold_block", Y2 + 2); fl(296, 305, "emerald_block", Y2 + 2)
fl(289, 302, "barrel[facing=up,open=false]"); fl(289, 303, "barrel[facing=up,open=false]"); fl(290, 302, "anvil[facing=north]")
fl(298, 302, "iron_block"); chandelier(294, 308)
# SE: meeting room - long table with chairs
for x in range(303, 311):
    fl(x, 306, "jungle_fence[east=false,west=false,north=false,south=false,waterlogged=false]")
    w.set(x, Y2 + 2, 306, "jungle_pressure_plate[powered=false]") if w.get(x, Y2 + 1, 306).startswith("jungle_fence") else None
    fl(x, 305, stairs("jungle", "north")); fl(x, 307, stairs("jungle", "south"))
fl(302, 306, stairs("jungle", "west")) if False else None
fl(311, 306, stairs("jungle", "east"))
fl(311, 302, "potted_cactus"); fl(302, 311, "barrel[facing=up,open=false]")
chandelier(305, 306); chandelier(309, 306)
# portico
for x in range(290, 311):
    for z in range(314, 320):
        w.set(x, TOP, z, "smooth_red_sandstone" if (x + z) % 2 else "cut_red_sandstone")
        for y in range(TOP + 1, TOP + 8):
            w.set(x, y, z, "air")
        w.set(x, TOP + 7, z, slab("cut_red_sandstone", "top") if z < 319 else stairs("cut_red_sandstone" if False else "red_sandstone", "north", "top"))
for x in (290, 294, 306, 310):
    for y in range(TOP + 1, TOP + 7):
        w.set(x, y, 319, "chiseled_red_sandstone" if y in (TOP + 1, TOP + 6) else "cut_red_sandstone")
for x in (292, 308):
    w.set(x, TOP + 1, 318, "red_sandstone_wall[east=none,west=none,north=none,south=none,up=true,waterlogged=false]")
    w.set(x, TOP + 2, 318, "lantern[hanging=false,waterlogged=false]")
# bell tower on the roof (not leak-checked: open belfry)
RT = TOP + 12
for x in range(296, 305):
    for z in range(296, 305):
        per = x in (296, 304) or z in (296, 304)
        for y in range(RT + 1, RT + 17):
            if per:
                corner = x in (296, 304) and z in (296, 304)
                belfry = RT + 11 <= y <= RT + 14 and not corner and x not in (296, 304) or (RT + 11 <= y <= RT + 14 and not corner and z not in (296, 304))
                if belfry and not corner and (2 <= (x - 296) <= 6 or 2 <= (z - 296) <= 6):
                    w.set(x, y, z, "air")
                else:
                    w.set(x, y, z, "chiseled_red_sandstone" if corner else ("cut_red_sandstone" if y in (RT + 10, RT + 15) else upal["wall"]()))
            else:
                w.set(x, y, z, "jungle_planks" if y in (RT + 5, RT + 10, RT + 16) else "air")
w.set(300, RT + 16, 300, "jungle_planks")
w.set(300, RT + 15, 300, "bell[attachment=ceiling,facing=south,powered=false]")
# tower door from the roof terrace + ladder
Bd.place_door(w, 300, RT + 1, 304, "jungle_door", "south")
for y in range(RT + 1, RT + 11):
    w.set(297, y, 300, "ladder[facing=east,waterlogged=false]")
w.set(299, RT + 4, 300, "lantern[hanging=true,waterlogged=false]")
w.set(299, RT + 9, 300, "lantern[hanging=true,waterlogged=false]")
# tower hip roof: walls top at RT+16 -> overhang ring at RT+16
i = 0
while True:
    a, b, c, d = 295 + i, 305 - i, 295 + i, 305 - i
    if a > b:
        break
    y = RT + 16 + i
    for x in range(a, b + 1):
        for z in range(c, d + 1):
            if not (x in (a, b) or z in (c, d)):
                continue
            TG = Bd.ROOF_GRADS[0]
            if a == b:
                w.set(x, y, z, "bricks"); w.set(x, y + 1, z, "lightning_rod[facing=up,powered=false,waterlogged=false]")
            elif x in (a, b) and z in (c, d):
                w.set(x, y, z, "bricks")
            else:
                f = "south" if z == c else "north" if z == d else "east" if x == a else "west"
                w.set(x, y, z, stairs(TG[min(3, i * 4 // 6)], f))
    i += 1
log("town hall", round(time.time() - t0, 1))

# ============================================================================ helpers for placement
def shrink(r, side, n):
    x0, z0, x1, z1 = r
    if side == "north": z0 += n
    elif side == "south": z1 -= n
    elif side == "west": x0 += n
    else: x1 -= n
    return (x0, z0, x1, z1)

def face_toward(x, z, tx, tz):
    vx, vz = tx - x, tz - z
    return ("east" if vx > 0 else "west") if abs(vx) > abs(vz) else ("south" if vz > 0 else "north")

def draw_path(info, kind, maxlen=30):
    x, y, z, f = info["doors"][0]
    dx, _, dz = FACES[f]
    px, pz = x + dx, z + dz
    g = y - 1
    cells = []
    for i in range(maxlen):
        if road[px, pz]:
            for (cx, cz) in cells:
                w.set(cx, g, cz, UP_ROAD() if kind == 2 else LO_ROAD())
                occ[cx, cz] = True
            return True
        if Hm[px, pz] != g or w.get(px, g + 1, pz) != "air":
            if i > 0:
                break
        cells.append((px, pz))
        px += dx; pz += dz
    for (cx, cz) in cells[:3]:
        w.set(cx, g, cz, UP_ROAD() if kind == 2 else LO_ROAD())
    return False

# ============================================================================ UPPER CITY VILLAS
villa_angles = [108 + 36 * k for k in range(10)]
VILLAS = 0
for k, a in enumerate(villa_angles):
    vx, vz = polar(a, 46)
    size_w, size_d = rnd.randint(11, 15), rnd.randint(11, 15)
    x0, z0 = round(vx - size_w / 2), round(vz - size_d / 2)
    r0 = (x0, z0, x0 + size_w - 1, z0 + size_d - 1)
    front = face_toward(vx, vz, C, C)
    pal = Bd.upper_pal(rnd)
    style = ["courtyard", "terraced", "tower", "manor", "terraced", "manor", "courtyard", "tower", "manor", "terraced"][k]
    if not isfree(r0[0] - 2, r0[1] - 2, r0[2] + 2, r0[3] + 2):
        log("villa slot blocked", k); continue
    hole = None
    if style == "courtyard":
        levels = [r0, r0] if rnd.random() < 0.5 else [r0]
        hole = (r0[0] + 4, r0[1] + 4, r0[2] - 4, r0[3] - 4)
        rooms = ["living", "bedroom"]; roof = "flat"
    elif style == "terraced":
        r1 = shrink(shrink(r0, front, 3), Bd.RIGHT[front], 3)
        r2 = shrink(shrink(r1, front, 3), Bd.RIGHT[front], 2)
        levels = [r0, r1, r2]; rooms = ["living", "bedroom", "study"]; roof = "flat"
    elif style == "tower":
        r1 = shrink(shrink(r0, front, 2), Bd.RIGHT[front], 2)
        rt = shrink(shrink(r1, front, max(1, (r1[3] - r1[1]) - 6) if front in ("north", "south") else max(1, (r1[2] - r1[0]) - 6)), Bd.RIGHT[front], max(1, (r1[2] - r1[0]) - 6) if front in ("north", "south") else max(1, (r1[3] - r1[1]) - 6))
        levels = [r0, r1, rt, rt]; rooms = ["kitchen", "living", "bedroom", "study"]; roof = "hip"
    else:
        levels = [r0, r0] if rnd.random() < 0.6 else [r0, shrink(r0, front, 3)]
        rooms = ["living", "bedroom2"]; roof = rnd.choice(["hip", "gable"])
    info = Bd.build_house(w, rnd, name_=f"Villa {k + 1}", kind=f"villa ({style})", levels=levels, g=TOP,
                          front=front, pal=pal, rooms=rooms, roof=roof, hole=hole)
    if hole:
        # courtyard: garden + fountain, door from the hall ring into it
        hx0, hz0, hx1, hz1 = hole
        for x in range(hx0, hx1 + 1):
            for z in range(hz0, hz1 + 1):
                w.set(x, TOP, z, "grass_block[snowy=false]")
                for y in range(TOP + 1, TOP + 9):
                    w.set(x, y, z, "air")
        cxh, czh = (hx0 + hx1) // 2, (hz0 + hz1) // 2
        w.set(cxh, TOP, czh, "water[level=0]")
        for d, (ddx, _, ddz) in FACES.items():
            w.set(cxh + ddx, TOP, czh + ddz, "smooth_red_sandstone")
        for (x, z) in ((hx0, hz0), (hx1, hz1), (hx0, hz1), (hx1, hz0)):
            w.set(x, TOP + 1, z, rnd.choice(["poppy", "allium", "cornflower", "dandelion"]))
        # courtyard door on the inner wall facing the front door
        dx, _, dz = FACES[front]
        if front in ("north", "south"):
            cx_, cz_ = cxh, (hz0 - 1 if front == "south" else hz1 + 1)
            facing = "north" if front == "south" else "south"
        else:
            cx_, cz_ = (hx0 - 1 if front == "east" else hx1 + 1), czh
            facing = "west" if front == "east" else "east"
        Bd.place_door(w, cx_, TOP + 1, cz_, pal["door"], facing)
        info["doors"].append((cx_, TOP + 1, cz_, facing))
        # clear furniture in front of courtyard door, both sides
        for s in (-1, 1):
            ix, iz = cx_ - FACES[facing][0] * s, cz_ - FACES[facing][2] * s
            if w.get(ix, TOP + 1, iz) not in ("air",) and not inside_h(ix, iz, hole) if False else False:
                pass
        ix, iz = cx_ - FACES[facing][0], cz_ - FACES[facing][2]
        for y in (TOP + 1, TOP + 2):
            if not w.get(ix, y, iz).startswith(("air",)) and "bed" not in w.get(ix, y, iz):
                w.set(ix, y, iz, "air")
    reserve(r0[0] - 2, r0[1] - 2, r0[2] + 2, r0[3] + 2)
    draw_path(info, 2)
    VILLAS += 1
log("villas", VILLAS, round(time.time() - t0, 1))

# ============================================================================ CLIFF DWELLINGS
CLIFF = 0
cliff_specs = [("lower", a) for a in (20, 60, 140, 190, 320)] + [("upper", a) for a in (35, 125, 165, 220, 330)]
for i, (lvl, a) in enumerate(cliff_specs):
    rf = 78.5 if lvl == "lower" else 71.5
    g = 0 if lvl == "lower" else LEDGE
    fx, fz = polar(a, rf)
    fx, fz = round(fx), round(fz)
    facing = face_toward(C, C, fx, fz)
    pal = Bd.lower_pal(rnd)
    width = rnd.choice([7, 9]); depth = rnd.choice([7, 8])
    if lvl == "lower" and not isfree(fx - 6, fz - 6, fx + 6, fz + 6):
        log("cliff slot blocked", i); continue
    info = Bd.cliff_dwelling(w, rnd, name_=f"Cliff dwelling {i + 1} ({lvl})", cx=fx, cz=fz, g=g, facing=facing,
                             width=width, depth=depth, pal=pal, rooms=(rnd.choice(["living", "bedroom", "kitchen", "bedroom2"]),))
    if lvl == "lower":
        reserve(fx - 6, fz - 6, fx + 6, fz + 6)
    CLIFF += 1
# ledge rail + ladders up the lower cliff
for x, z in zip(*np.nonzero(Hm == LEDGE)):
    x, z = int(x), int(z)
    if 294 <= x <= 306 and z >= 368:
        continue
    if any(Hm[x + dx, z + dz] == 0 for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1))) and w.get(x, LEDGE + 1, z) == "air" \
            and w.get(x, LEDGE, z) != "air":
        w.set(x, LEDGE + 1, z, "acacia_fence[east=false,west=false,north=false,south=false,waterlogged=false]")
for a in (0, 105 + 180, 180, 250, 300):
    for rr in np.arange(74, 82, 0.5):
        lx, lz = polar(a, rr); lx, lz = round(lx), round(lz)
        if Hm[lx, lz] == 0 and not occ[lx, lz]:
            d = face_toward(lx, lz, C, C)
            bx, bz = lx + FACES[d][0], lz + FACES[d][2]
            if Hm[bx, bz] == LEDGE and all(is_full(w.get(bx, y, bz)) for y in range(1, LEDGE + 1)):
                for y in range(1, LEDGE + 1):
                    w.set(lx, y, lz, f"ladder[facing={OPP[d]},waterlogged=false]")
                w.set(bx, LEDGE + 1, bz, "air")
                occ[lx, lz] = True
                break
log("cliff dwellings", CLIFF, round(time.time() - t0, 1))

# ============================================================================ MARKET + FARMS (lower)
MX0, MZ0, MX1, MZ1 = 252, 376, 269, 393
for x in range(MX0, MX1 + 1):
    for z in range(MZ0, MZ1 + 1):
        w.set(x, 0, z, rnd.choice(["smooth_red_sandstone", "cut_red_sandstone", "packed_mud"]))
        for y in range(1, 6):
            w.set(x, y, z, "air")
        road[x, z] = 1
reserve(MX0, MZ0, MX1, MZ1)
WOOL = ["red", "orange", "yellow", "white", "cyan", "lime", "brown", "blue"]
stalls = [(MX0 + 1, MZ0 + 1), (MX0 + 6, MZ0 + 1), (MX0 + 11, MZ0 + 1), (MX0 + 1, MZ1 - 3), (MX0 + 6, MZ1 - 3),
          (MX0 + 11, MZ1 - 3), (MX0 + 1, MZ0 + 7), (MX1 - 3, MZ0 + 7)]
GOODS = ["hay_block[axis=y]", "melon", "pumpkin", "barrel[facing=up,open=false]", "composter[level=0]",
         "red_wool", "dried_kelp_block", "bookshelf"]
for i, (sx, sz) in enumerate(stalls):
    col = WOOL[i % len(WOOL)]
    for x in (sx, sx + 2):
        for z in (sz, sz + 2):
            for y in (1, 2):
                w.set(x, y, z, "acacia_fence[east=false,west=false,north=false,south=false,waterlogged=false]")
    for x in range(sx, sx + 3):
        for z in range(sz, sz + 3):
            w.set(x, 3, z, f"{col}_wool")
    w.set(sx + 1, 1, sz + 1, GOODS[i % len(GOODS)])
    w.set(sx + 1, 2, sz, "lantern[hanging=true,waterlogged=false]")
# well
WX, WZ = (MX0 + MX1) // 2, (MZ0 + MZ1) // 2
w.set(WX, 0, WZ, "water[level=0]"); w.set(WX, -1, WZ, "red_sandstone")
for dx in (-1, 0, 1):
    for dz in (-1, 0, 1):
        if dx or dz:
            w.set(WX + dx, 0, WZ + dz, "cut_red_sandstone")
            w.set(WX + dx, 1, WZ + dz, "red_sandstone_wall[east=none,west=none,north=none,south=none,up=true,waterlogged=false]")
for dx in (-1, 1):
    w.set(WX + dx, 2, WZ, "acacia_fence[east=false,west=false,north=false,south=false,waterlogged=false]")
    w.set(WX + dx, 3, WZ, "acacia_fence[east=false,west=false,north=false,south=false,waterlogged=false]")
for dx in (-1, 0, 1):
    w.set(WX + dx, 4, WZ, slab("acacia"))
w.set(WX, 3, WZ, "chain[axis=y,waterlogged=false]")
w.set(WX, 2, WZ, "lantern[hanging=true,waterlogged=false]")

# farms (north, between cliff and ring road), split by the north radial road
CROPS = ["wheat[age=7]", "carrots[age=7]", "potatoes[age=7]", "beetroots[age=3]"]
for fx0, fx1 in ((272, 294), (306, 328)):
    reserve(fx0 - 1, 199, fx1 + 1, 218)
    crop = None
    for z in range(199, 219):
        for x in range(fx0 - 1, fx1 + 2):
            edge = x in (fx0 - 1, fx1 + 1) or z in (199, 218)
            for y in range(1, 4):
                w.set(x, y, z, "air")
            if edge:
                w.set(x, 0, z, "stripped_acacia_log[axis=x]" if z in (199, 218) else "stripped_acacia_log[axis=z]")
            elif z in (204, 213):
                w.set(x, 0, z, "water[level=0]"); w.set(x, -1, z, "mud_bricks")
            else:
                w.set(x, 0, z, "farmland[moisture=7]"); w.set(x, -1, z, "dirt")
                crop = CROPS[((z - 199) // 5 + (fx0 > 300) * 2) % 4]
                w.set(x, 1, z, crop)
    w.set(fx0 + 3, 1, 199, "air")
    w.set((fx0 + fx1) // 2, 1, 218, "hay_block[axis=y]")
log("market + farms", round(time.time() - t0, 1))

# ============================================================================ LOWER CITY BUILDINGS
SHOPS = ["smithy", "bakery", "tavern", "apothecary", "tailor", "mapmaker", "mason", "store"]
lower_jobs = [(s, "shop") for s in SHOPS] + [(None, "house")] * 16
rnd.shuffle(lower_jobs)
LOWER = 0
slot_list = []
for rr in (95, 124):
    for a in np.arange(0, 360, 4.0):
        slot_list.append((rr, float(a)))
# cluster along the radial streets (0/90/180/270 deg) so the lower city reads as neighbourhoods
slot_list.sort(key=lambda s: min(abs((s[1] - r0 + 180) % 360 - 180) for r0 in (0, 90, 180, 270)) + rnd.uniform(0, 6))
for (rr, a) in slot_list:
    if LOWER >= len(lower_jobs):
        break
    shop, typ = lower_jobs[LOWER]
    sw, sd = rnd.randint(9, 13), rnd.randint(8, 12)
    cx, cz = polar(a, rr)
    x0, z0 = round(cx - sw / 2), round(cz - sd / 2)
    r0 = (x0, z0, x0 + sw - 1, z0 + sd - 1)
    if not isfree(r0[0] - 3, r0[1] - 3, r0[2] + 3, r0[3] + 3):
        continue
    if not all(Hm[x, z] == 0 for x in range(r0[0] - 2, r0[2] + 3) for z in range(r0[1] - 2, r0[3] + 3)):
        continue
    # face the ring road
    front = face_toward(cx, cz, C, C) if rr > 110 else OPP[face_toward(cx, cz, C, C)]
    pal = Bd.lower_pal(rnd)
    nl = rnd.choice([1, 2, 2, 3])
    levels = [r0]
    for k in range(1, nl):
        levels.append(shrink(shrink(levels[-1], front, rnd.choice([2, 3])), Bd.RIGHT[front], rnd.choice([0, 2, 3])))
        lv = levels[-1]
        if lv[2] - lv[0] < 5 or lv[3] - lv[1] < 5:
            levels.pop(); break
    if typ == "shop":
        rooms = [shop, "bedroom", "storage"]
    else:
        rooms = [rnd.choice(["kitchen", "living"]), rnd.choice(["bedroom", "bedroom2"]), "storage"]
    roof = rnd.choice(["flat", "flat", "flat", "gable"]) if len(levels) > 1 else rnd.choice(["flat", "gable", "hip"])
    info = Bd.build_house(w, rnd, name_=(shop.title() if shop else f"House {LOWER + 1}"), kind=typ, levels=levels,
                          g=0, front=front, pal=pal, rooms=rooms, roof=roof)
    if shop:   # wool awning over the shop door
        dx_, _, dz_, f = info["doors"][0]
        ddx, _, ddz = FACES[f]
        col = rnd.choice(WOOL)
        for s in (-1, 0, 1):
            lx_, _, lz_ = FACES[LEFT[f]]
            ax, az = dx_ + ddx + lx_ * s, dz_ + ddz + lz_ * s
            if w.get(ax, 3, az) == "air":
                w.set(ax, 3, az, f"{col}_carpet") if False else w.set(ax, 4, az, f"{col}_wool")
    reserve(r0[0] - 3, r0[1] - 3, r0[2] + 3, r0[3] + 3)
    draw_path(info, 1)
    LOWER += 1
log("lower buildings", LOWER, round(time.time() - t0, 1))

# ============================================================================ SLUMS (outside the walls)
SLUMS = 0
for tries in range(3000):
    if SLUMS >= 15:
        break
    a = rnd.uniform(0, 360); rr = rnd.uniform(158, 200)
    cx, cz = polar(a, rr)
    sw, sd = rnd.randint(5, 8), rnd.randint(5, 7)
    x0, z0 = round(cx - sw / 2), round(cz - sd / 2)
    r0 = (x0, z0, x0 + sw - 1, z0 + sd - 1)
    if not isfree(r0[0] - 3, r0[1] - 3, r0[2] + 3, r0[3] + 3):
        continue
    if not all(Hm[x, z] == 0 for x in range(r0[0] - 2, r0[2] + 3) for z in range(r0[1] - 2, r0[3] + 3)):
        continue
    if math.hypot(cx - T.OASIS[0], cz - T.OASIS[1]) < T.OASIS[2] + 12:
        continue
    pal = Bd.slum_pal(rnd)
    front = rnd.choice(["north", "south", "east", "west"])
    levels = [r0]
    if rnd.random() < 0.3 and sw >= 6 and sd >= 6:
        levels.append(shrink(shrink(r0, front, 1), Bd.RIGHT[front], 1))
    info = Bd.build_house(w, rnd, name_=f"Shack {SLUMS + 1}", kind="shack", levels=levels, g=0, front=front,
                          pal=pal, rooms=[rnd.choice(["shack", "shack_kitchen"]), "shack"], roof="slab",
                          porch_lamps=rnd.random() < 0.5)
    reserve(r0[0] - 3, r0[1] - 3, r0[2] + 3, r0[3] + 3)
    SLUMS += 1
# tents + campfires (decor, open fronts)
TENTS = 0
for tries in range(2000):
    if TENTS >= 8:
        break
    a = rnd.uniform(0, 360); rr = rnd.uniform(160, 205)
    cx, cz = polar(a, rr); cx, cz = round(cx), round(cz)
    if not isfree(cx - 3, cz - 3, cx + 3, cz + 3) or not all(Hm[x, z] == 0 for x in range(cx - 3, cx + 4) for z in range(cz - 3, cz + 4)):
        continue
    col = rnd.choice(["white", "light_gray", "brown", "orange"])
    for x in range(cx - 1, cx + 2):
        for y in (1, 2, 3):
            w.set(x, y, cz - 2 + (y - 1) if False else cz, "air")
    for z in range(cz - 2, cz + 1):
        w.set(cx - 2, 1, z, stairs("spruce" if False else "oak", "east")) if False else None
    # A-frame of wool along z
    for z in range(cz - 1, cz + 2):
        w.set(cx - 1, 1, z, f"{col}_wool"); w.set(cx + 1, 1, z, f"{col}_wool"); w.set(cx, 2, z, f"{col}_wool")
    w.set(cx, 1, cz, f"{rnd.choice(['brown', 'gray'])}_carpet")
    w.set(cx, 1, cz + 3, "campfire[facing=north,lit=true,signal_fire=false,waterlogged=false]")
    reserve(cx - 3, cz - 3, cx + 3, cz + 3)
    TENTS += 1
log("slums", SLUMS, "tents", TENTS, round(time.time() - t0, 1))

# ============================================================================ GREENERY / DECOR
def acacia_tree(x, g, z):
    h = rnd.randint(4, 6)
    for y in range(g + 1, g + h + 1):
        w.set(x, y, z, "acacia_log[axis=y]")
    for dx in range(-2, 3):
        for dz in range(-2, 3):
            if abs(dx) + abs(dz) <= 3:
                for yy in (g + h, g + h + 1):
                    if w.get(x + dx, yy, z + dz) == "air" and not (yy == g + h + 1 and abs(dx) + abs(dz) > 2):
                        w.set(x + dx, yy, z + dz, "acacia_leaves[distance=1,persistent=true,waterlogged=false]")
def palm(x, g, z):
    h = rnd.randint(5, 7)
    for y in range(g + 1, g + h + 1):
        w.set(x, y, z, "jungle_log[axis=y]")
    w.set(x, g + h + 1, z, "jungle_leaves[distance=1,persistent=true,waterlogged=false]")
    for d, (dx, _, dz) in FACES.items():
        for s in (1, 2):
            w.set(x + dx * s, g + h, z + dz * s, "jungle_leaves[distance=1,persistent=true,waterlogged=false]")
        w.set(x + dx * 3, g + h - 1, z + dz * 3, "jungle_leaves[distance=1,persistent=true,waterlogged=false]")
# upper city gardens
for tries in range(400):
    a = rnd.uniform(0, 360); rr = rnd.uniform(34, 61)
    x, z = polar(a, rr); x, z = round(x), round(z)
    if isfree(x - 3, z - 3, x + 3, z + 3) and Hm[x, z] == TOP and w.get(x, TOP, z).startswith(("grass", "coarse")):
        if rnd.random() < 0.35:
            acacia_tree(x, TOP, z); reserve(x - 2, z - 2, x + 2, z + 2)
        else:
            w.set(x, TOP, z, "grass_block[snowy=false]")
            w.set(x, TOP + 1, z, rnd.choice(["poppy", "dandelion", "allium", "cornflower", "short_grass", "fern"]))
# oasis palms + lily pads + grass ring
ox, oz, orad = T.OASIS
for x in range(ox - orad - 6, ox + orad + 7):
    for z in range(oz - orad - 6, oz + orad + 7):
        if Hm[x, z] == 0 and math.hypot(x - ox, z - oz) < orad + 5 and not occ[x, z]:
            w.set(x, 0, z, "grass_block[snowy=false]")
            if rnd.random() < 0.15:
                w.set(x, 1, z, rnd.choice(["short_grass", "fern"]))
        if w.get(x, -1, z).startswith("water") and w.get(x, 0, z) == "air" and rnd.random() < 0.06:
            w.set(x, 0, z, "lily_pad")
for k in range(7):
    a = k / 7 * 360 + rnd.uniform(-15, 15)
    px, pz = polar_o = (ox + (orad + 2.5) * math.cos(math.radians(a)), oz + (orad + 2.5) * math.sin(math.radians(a)))
    px, pz = round(px), round(pz)
    if Hm[px, pz] == 0 and not occ[px, pz]:
        palm(px, 0, pz); reserve(px - 3, pz - 3, px + 3, pz + 3)
# cacti + dead bushes in the wild and slums
for tries in range(5000):
    x, z = rnd.randrange(8, N - 8), rnd.randrange(8, N - 8)
    if R[x, z] < 153 or occ[x, z] or road[x, z]:
        continue
    y = w.top(x, z)
    top = w.get(x, y, z)
    if not top.startswith(("red_sand", "coarse_dirt", "terracotta", "orange_terracotta")):
        continue
    if rnd.random() < 0.35 and top == "red_sand":
        if all(w.get(x + dx, y + 1, z + dz) == "air" for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1))):
            h = rnd.randint(1, 3)
            okc = all(w.get(x + dx, yy, z + dz) == "air" for yy in range(y + 1, y + h + 1)
                      for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1))) and all(w.get(x, yy, z) == "air" for yy in range(y + 1, y + h + 2))
            if okc:
                for yy in range(y + 1, y + h + 1):
                    w.set(x, yy, z, "cactus[age=0]")
                occ[x, z] = True
    elif w.get(x, y + 1, z) == "air" and name(top) in ("red_sand", "coarse_dirt", "terracotta", "orange_terracotta") \
            and not any(name(w.get(x + dx, y + 1, z + dz)) == "cactus" for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1))):
        w.set(x, y + 1, z, "dead_bush")
# street lamps along roads
for x, z in zip(*np.nonzero(road > 0)):
    x, z = int(x), int(z)
    if (x * 7 + z * 13) % 97 != 0:
        continue
    g = TOP if road[x, z] == 2 else 0
    for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        lx, lz = x + dx, z + dz
        if 0 < lx < N - 1 and 0 < lz < N - 1 and not road[lx, lz] and not occ[lx, lz] and Hm[lx, lz] == g \
                and w.get(lx, g + 1, lz) == "air" and w.get(lx, g + 4, lz) == "air" and is_full(w.get(lx, g, lz)):
            for y in range(g + 1, g + 4):
                w.set(lx, y, lz, "red_sandstone_wall[east=none,west=none,north=none,south=none,up=true,waterlogged=false]")
            w.set(lx, g + 4, lz, "lantern[hanging=false,waterlogged=false]")
            occ[lx, lz] = True
            break
log("decor", round(time.time() - t0, 1))

# ============================================================================ CONNECTIONS (panes, bars, fences, walls)
def fix_connections():
    pal = w.pal
    conn_ids = [i for i, b in enumerate(pal) if any(k in name(b) for k in ("_pane", "iron_bars", "_fence", "_wall"))
                and not name(b).endswith("fence_gate") and "wall_" not in name(b)]
    mask = np.isin(w.v, conn_ids)
    xs, ys, zs = np.nonzero(mask)
    full_tbl = np.array([is_full(b) for b in pal] + [False] * 0)
    for x, yy, z in zip(xs, ys, zs):
        b = pal[w.v[x, yy, z]]; n = name(b); y = yy + w.ymin
        fam = "pane" if ("pane" in n or n == "iron_bars") else "fence" if "fence" in n else "wall"
        res = {}
        for d, (dx, _, dz) in FACES.items():
            nb = w.get(int(x) + dx, y, int(z) + dz); nn = name(nb)
            if fam == "pane":
                c = is_full(nb) or "pane" in nn or nn == "iron_bars" or nn.endswith("_wall")
            elif fam == "fence":
                c = is_full(nb) or (nn.endswith("_fence") and ("nether" in nn) == ("nether" in n)) or nn.endswith("fence_gate")
            else:
                c = is_full(nb) or nn.endswith("_wall") or "pane" in nn or nn == "iron_bars" or nn.endswith("fence_gate")
            res[d] = c
        if fam == "wall":
            above = w.get(int(x), y + 1, int(z))
            straight = (res["north"] and res["south"] and not res["east"] and not res["west"]) or \
                       (res["east"] and res["west"] and not res["north"] and not res["south"])
            up = not straight or above != "air"
            nb = {d: ("low" if c else "none") for d, c in res.items()}
            nb["up"] = "true" if up else "false"
            new = n + "[" + ",".join(f"{k}={nb[k]}" for k in ("east", "north", "south", "up", "west")) + ",waterlogged=false]"
        else:
            new = n + "[" + ",".join(f"{d}={'true' if res[d] else 'false'}" for d in ("east", "north", "south", "west")) + ",waterlogged=false]"
        w.v[x, yy, z] = w.id(new)
fix_connections()
log("connections", round(time.time() - t0, 1))

pickle.dump(dict(Hm=Hm, occ=occ, road=road), open("/home/user/mesa-town/.layout.pkl", "wb"))
np.save("/home/user/mesa-town/.vol.npy", w.v)
pickle.dump(dict(pal=w.pal, buildings=w.buildings, ymin=w.ymin, log=LOG), open("/home/user/mesa-town/.meta.pkl", "wb"))
log("TOTAL buildings", len(w.buildings), "time", round(time.time() - t0, 1))
