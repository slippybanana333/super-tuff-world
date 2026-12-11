"""v2 Canyon Cliff City: the real build (exterior from the approved mock-up) + building records for the interiors."""
import json, math, random, sys
import numpy as np
sys.path.insert(0, "/home/user/mesa-town")
from mc import World, stairs, slab, fbm
import arch as A
BLD = []                     # one dict per building: plan feature + gy + parts (each house() call: rect, gy, lv, style, front, shop)
CUR = {"parts": []}
_house, _shack = A.house, A.shack
def _rec_house(w_, rect, gy_, style, floors, roofk, front, **kw):
    lv = _house(w_, rect, gy_, style, floors, roofk, front, **kw)
    CUR["parts"].append(dict(rect=tuple(rect), gy=gy_, lv=[tuple(r) for r in lv], style=style, front=front, shop=kw.get("shop"), roof=roofk))
    return lv
def _rec_shack(w_, rect, gy_, kind, front, s=0):
    _shack(w_, rect, gy_, kind, front, s)
    CUR["parts"].append(dict(rect=tuple(rect), gy=gy_ + (2 if "stilt" in kind else 0), lv=[tuple(rect)], style="shack", front=front, shop=None))
A.house, A.shack = _rec_house, _rec_shack
D0 = "/home/user/mesa-town/v2/"

P = json.load(open("/home/user/mesa-town/v2/plan.json"))
N, C = P["N"], P["C"]; RU, YU, RM, YM, RS = P["R_UP"], P["Y_UP"], P["R_MID"], P["Y_MID"], P["R_SLUM"]
w = World(N, N, -4, 100); rnd = random.Random(5)
X, Z = np.meshgrid(np.arange(N), np.arange(N), indexing="ij"); R = np.hypot(X - C, Z - C)
rng = np.random.default_rng(3)
wild = fbm(N, N, 40, rng, 3)
H = np.zeros((N, N), int)
H[R < RM] = YM; H[R < RU] = YU
ridge = (R > RS + 12) & (wild > 0.52)
H[ridge] = np.where(wild[ridge] > 0.6, 30, 16)
# ---- relief (user: "everything is super flat ... should look more vanilla"): gentle rolling ground inside each tier.
# It fades to 0 at the tier cliffs/walls, the avenue + ramps, the castle and every non-house feature (plazas, markets,
# farms, wells, halls, gates, ramps, the iron farm, the fighting pit), which are built for a level tier.
def _sm(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)
RELIEF = np.ones((N, N))
RELIEF *= _sm(6, 16, np.minimum.reduce([abs(R - RU), abs(R - RM), abs(R - RS)]))
RELIEF *= np.where(Z > C, _sm(10, 18, abs(X - C)), 1)
RELIEF *= _sm(44, 56, np.maximum(abs(X - C), abs(Z - C)))
def _rect_d(x0, z0, x1, z1):
    return np.maximum(np.maximum(x0 - X, 0), np.maximum(X - x1, 0)) + np.maximum(np.maximum(z0 - Z, 0), np.maximum(Z - z1, 0))
for _f in P["features"]:
    if _f["kind"] not in ("villa", "mid", "slum", "tower") or "stilt" in _f["label"] or "tower" in _f["label"]:
        RELIEF *= _sm(4, 12, _rect_d(*_f["rect"]))
for (_cx, _cz) in ((300, 134), (209, 95)):          # iron farm, fighting pit (features.py, fixed spots)
    RELIEF *= _sm(26, 36, np.hypot(X - _cx, Z - _cz))
_rel = fbm(N, N, 70, np.random.default_rng(11), 3)
_rel = (_rel - _rel.mean()) / (_rel.std() * 2.2 + 1e-9)                      # ~ -1 .. 1
AMP = np.where(R < RU, 3.0, np.where(R < RM, 4.0, np.where(R < RS + 12, 4.0, 0.0)))
_lift = np.where((R >= RM) & (R < RS + 12), (np.clip(_rel, -1, 1) + 1) / 2, np.clip(_rel, -1, 1))   # slums: raise only
H = H + np.round(AMP * _lift * RELIEF).astype(int)
BANDS = ["orange_terracotta", "terracotta", "yellow_terracotta", "orange_terracotta", "white_terracotta",
         "red_terracotta", "brown_terracotta", "orange_terracotta", "light_gray_terracotta", "terracotta"]
ids = {b: w.id(b) for b in BANDS + ["red_sand", "grass_block[snowy=false]", "coarse_dirt", "red_sandstone"]}
for y in range(-4, int(H.max()) + 1):
    m = H >= y
    band = np.array([ids[BANDS[(y + k) % len(BANDS)]] for k in range(3)])
    lay = band[((X + Z) // 37) % 3]
    w.v[:, y + 4, :] = np.where(m, lay, w.v[:, y + 4, :])
top = lambda b: w.id(b)
midtop = np.where(wild > 0.62, top("grass_block[snowy=false]"), np.where(wild > 0.5, top("coarse_dirt"), top("red_sand")))
w.v[X, H + 4, Z] = np.where(R < RU, top("grass_block[snowy=false]"), np.where(R < RM, midtop, top("red_sand")))
w.v[:, 0:4, :] = top("red_sandstone")

def g(x, z): return int(H[x, z])
def box(x0, y0, z0, x1, y1, z1, b): w.box(x0, y0, z0, x1, y1, z1, b)

# roads
road = {1: "dirt_path", 2: "smooth_red_sandstone"}
for x, z in zip(*np.nonzero(((R >= 57) & (R <= 61)) | ((abs(X - C) <= 3) & (Z > C + 37)) |
                            ((R >= 140) & (R <= 144)) | ((R >= 214) & (R <= 216)) |
                            ((R > RU + 2) & (R < RM - 6) & (((abs(Z - C) <= 3)) | ((abs(X - C) <= 3) & (Z < C)))))):
    x, z = int(x), int(z)
    w.set(x, g(x, z), z, A.mix([("smooth_red_sandstone", 4), ("cut_red_sandstone", 2), ("smooth_sandstone", 1)], x, 0, z) if R[x, z] < RU
          else A.mix([("packed_mud", 3), ("mud_bricks", 2), ("dirt_path", 2), ("coarse_dirt", 1)], x, 0, z) if R[x, z] < RM
          else A.mix([("dirt_path", 3), ("coarse_dirt", 2), ("mud", 0.5)], x, 0, z))
# cuts for the avenue through the cliffs: ramps
for zz in range(C + RU - 2, C + RU + 24):
    for x in range(C - 3, C + 4):
        y = max(YM, YU - (zz - (C + RU - 2)))
        box(x, y + 1, zz, x, YU + 2, zz, "air"); w.set(x, y, zz, "smooth_red_sandstone")
        for yy in range(YM, y): w.set(x, yy, zz, "red_sandstone")
for zz in range(C + RM - 2, C + RM + 22):
    for x in range(C - 3, C + 4):
        y = max(0, YM - (zz - (C + RM - 2)))
        box(x, y + 1, zz, x, YM + 2, zz, "air"); w.set(x, y, zz, "dirt_path")
        for yy in range(0, y): w.set(x, yy, zz, "red_sandstone")

# ======================================================================== v2 detailed mock-up body
ROADS = np.load(D0 + "roads.npy")
for x, z in zip(*np.nonzero(ROADS)):
    x, z = int(x), int(z)
    if max(abs(x - C), abs(z - C)) <= P["MOAT"][1] + 1:
        continue
    gy = g(x, z)
    w.set(x, gy, z, A.mix([("smooth_red_sandstone", 4), ("cut_red_sandstone", 2), ("smooth_sandstone", 1)], x, 0, z) if R[x, z] < RU
          else A.mix([("packed_mud", 3), ("mud_bricks", 2), ("dirt_path", 2), ("coarse_dirt", 1)], x, 0, z) if R[x, z] < RM
          else A.mix([("dirt_path", 3), ("coarse_dirt", 2)], x, 0, z))
ground = lambda x, z: g(x, z) if 0 <= x < N and 0 <= z < N else 0

# ---- city walls (textured, buttressed, machicolated, banners) + towers
inner = A.ring_cells(C, C, RU - 2, 4, skip=lambda x, z, a: abs(x - C) <= 5 and z > C)
A.fort_wall(w, inner, ground, 9, banners=("white", "yellow"), s=1)
outer = A.ring_cells(C, C, RM - 2, 4, skip=lambda x, z, a: abs(x - C) <= 6 and z > C)
A.fort_wall(w, outer, ground, 12, s=2)
for f in P["features"]:
    if f["kind"] == "tower":
        x0, z0, x1, z1 = f["rect"]; cx, cz = (x0 + x1) // 2, (z0 + z1) // 2
        if "Inner" in f["label"]:
            A.round_tower(w, cx, cz, 3, YU, 15, roof="cone", flag=("white", "yellow"), s=3, ground=ground)
        else:
            A.round_tower(w, cx, cz, 4, YM, 19, roof="crenel" if (cx + cz) % 3 else "cone", s=4, ground=ground)

def gatehouse(cz_face, gy, r, h_, width, flag):
    for sx in (-1, 1):
        A.round_tower(w, C + sx * (width // 2 + r - 1), cz_face, r, gy, h_, roof="cone", flag=flag, ground=ground)
    for x in range(C - width // 2, C + width // 2 + 1):
        for z in range(cz_face - 4, cz_face + 3):
            for y in range(gy - 1, gy + h_ - 3):
                w.set(x, y, z, A.fort_tex(x, y, z, gy, gy + h_ - 3))
            w.set(x, gy + h_ - 3, z, A.mix(A.PALE, x, 0, z))
            if z == cz_face + 2 and (x % 3) != 0:
                w.set(x, gy + h_ - 2, z, A.mix(A.FORT_BODY, x, 1, z)); w.set(x, gy + h_ - 1, z, slab("smooth_sandstone"))
        w.set(x, gy + h_ - 5, cz_face + 3, stairs("red_sandstone", "north", "top") if x % 2 else "air")
    for x in range(C - 3, C + 4):
        for z in range(cz_face - 4, cz_face + 4):
            for y in range(gy + 1, gy + 7):
                w.set(x, y, z, "air")
        w.set(x, gy + 7, cz_face + 2, "chiseled_red_sandstone")
        w.set(x, gy + 6, cz_face + 2, "iron_bars[east=true,north=false,south=false,west=true,waterlogged=false]")
    for x in (C - 4, C + 4):
        w.set(x, gy + 9, cz_face + 3, f"{flag[0]}_wall_banner[facing=south]")
    w.set(C, gy + 10, cz_face + 3, "chiseled_sandstone")
gatehouse(C + RM - 4, YM, 5, 22, 10, ("red", "yellow"))
gatehouse(C + RU - 4, YU, 4, 17, 8, ("white", "yellow"))
import gates
GATES, _gone = gates.build(w, C, RU, YU, RM, YM, ground, P["features"])
P["features"] = [f for i, f in enumerate(P["features"]) if i not in _gone]      # homes cleared for the gate towers
print("gate towers:", [(t["R"], t["out"], t.get("shift"), t.get("removed")) for t in GATES])

# ---- castle: moat, curtain wall, corner towers, gatehouse, keep, courtyard
gy = YU; K = P["CASTLE"]; m0, m1 = P["MOAT"]
for x in range(C - m1 - 1, C + m1 + 2):
    for z in range(C - m1 - 1, C + m1 + 2):
        d = max(abs(x - C), abs(z - C))
        if m0 <= d <= m1:
            for y in range(gy - 3, gy + 1):
                w.set(x, y, z, "water[level=0]")
            w.set(x, gy - 4, z, "red_sandstone")
        elif d in (m0 - 1, m1 + 1):
            for y in range(gy - 3, gy + 1):
                w.set(x, y, z, A.mix(A.FORT_BASE, x, y, z))
        elif d <= K:
            w.set(x, gy, z, A.mix([("smooth_red_sandstone", 3), ("packed_mud", 1), ("coarse_dirt", 1)], x, 0, z))
cw = A.square_cells(C, C, K, 4, skip=lambda x, z: abs(x - C) <= 3 and z > C)
A.fort_wall(w, cw, lambda x, z: gy, 13, banners=("red", "yellow"), buttress=9, slit=6, s=5)
for sx in (-1, 1):
    for sz in (-1, 1):
        A.round_tower(w, C + sx * K, C + sz * K, 6, gy, 24, roof="cone", flag=("red", "yellow"), s=6)
# castle gatehouse: twin D towers, deep arch, portcullis, drawbridge
for sx in (-1, 1):
    A.round_tower(w, C + sx * 6, C + K + 1, 4, gy, 20, roof="cone", flag=("yellow", "red"), s=7)
for x in range(C - 3, C + 4):
    for z in range(C + K - 4, C + K + 3):
        for y in range(gy + 1, gy + 17):
            w.set(x, y, z, A.fort_tex(x, y, z, gy, gy + 17, 7) if not (abs(x - C) <= 2 and y <= gy + 6) else "air")
    w.set(x, gy + 7, C + K + 2, "chiseled_red_sandstone" if abs(x - C) <= 2 else "cut_red_sandstone")
    w.set(x, gy + 6, C + K + 2, "iron_bars[east=true,north=false,south=false,west=true,waterlogged=false]" if abs(x - C) <= 2 else w.get(x, gy + 6, C + K + 2))
    if x % 2 == 0:
        w.set(x, gy + 17, C + K + 2, A.mix(A.FORT_BODY, x, 0, 0)); w.set(x, gy + 18, C + K + 2, slab("smooth_sandstone"))
w.set(C, gy + 10, C + K + 3, "red_wall_banner[facing=south]")
for z in range(C + m0 - 1, C + m1 + 2):
    for x in range(C - 2, C + 3):
        w.set(x, gy, z, "spruce_planks" if abs(x - C) < 2 else "stripped_dark_oak_log[axis=z]")
    for x in (C - 3, C + 3):
        w.set(x, gy + 1, z, A.FENCE.format("dark_oak_fence"))
for x in (C - 3, C + 3):
    for y in range(gy + 2, gy + 7):
        w.set(x, y, C + m1 + 1, "iron_chain[axis=y,waterlogged=false]")
A.keep(w, C, C, 13, gy, floors=4, fh=7)
# courtyard
CUR = {"kind": "castle_bld", "label": "Castle chapel", "gy": gy, "parts": []}; BLD.append(CUR)
A.church(w, (C - 26, C - 26, C - 17, C - 9), gy, "east", big=False)
CUR = {"kind": "castle_bld", "label": "Castle barracks", "gy": gy, "parts": []}; BLD.append(CUR)
A.house(w, (C - 26, C + 6, C - 17, C + 26), gy, "townhouse", 2, "gable", "east", grad=A.GRAD_TILE)        # barracks + armoury
CUR = {"kind": "castle_bld", "label": "Castle stables", "gy": gy, "parts": []}; BLD.append(CUR)
A.house(w, (C + 17, C - 26, C + 26, C - 9), gy, "timber", 1, "gable", "west")                            # stables
CUR = {"kind": "castle_bld", "label": "Castle smithy", "gy": gy, "parts": []}; BLD.append(CUR)
A.house(w, (C + 17, C + 6, C + 26, C + 18), gy, "timber", 1, "hip", "west", shop="smithy")               # smithy
CUR = {"kind": "castle_bld", "label": "Castle granary", "gy": gy, "parts": []}; BLD.append(CUR)
A.house(w, (C + 17, C - 5, C + 26, C + 3), gy, "townhouse", 2, "hip", "west", grad=A.GRAD_DARK)         # granary
for x in range(C - 8, C + 9):
    for z in range(C + 18, C + 27):
        w.set(x, gy, z, "grass_block[snowy=false]" if (x + z) % 5 else "smooth_sandstone")
for x in range(C - 2, C + 3):
    for z in range(C + 20, C + 25):
        w.set(x, gy, z, "water[level=0]" if abs(x - C) < 2 and abs(z - C - 22) < 2 else "chiseled_sandstone")
w.set(C, gy + 1, C + 22, "chiseled_sandstone"); w.set(C, gy + 2, C + 22, A.WALLB.format("sandstone_wall")); w.set(C, gy + 3, C + 22, "lantern[hanging=false,waterlogged=false]")
for (x, z) in ((C - 7, C + 19), (C + 7, C + 19), (C - 7, C + 25), (C + 7, C + 25)):
    w.set(x, gy + 1, z, "dark_oak_log[axis=y]")
    for y in range(gy + 2, gy + 6):
        w.set(x, y, z, "dark_oak_leaves[distance=1,persistent=true,waterlogged=false]")

# ---- trees helpers
def cypress(x, gy, z):
    w.set(x, gy + 1, z, "spruce_log[axis=y]")
    for y in range(gy + 2, gy + 7):
        w.set(x, y, z, "spruce_leaves[distance=1,persistent=true,waterlogged=false]")
    w.set(x, gy + 7, z, "spruce_leaves[distance=1,persistent=true,waterlogged=false]")
def acacia(x, gy, z):
    for y in range(gy + 1, gy + 5):
        w.set(x, y, z, "acacia_log[axis=y]")
    for dx in range(-2, 3):
        for dz in range(-2, 3):
            if abs(dx) + abs(dz) <= 3 and w.get(x + dx, gy + 5, z + dz) == "air":
                w.set(x + dx, gy + 5, z + dz, "acacia_leaves[distance=1,persistent=true,waterlogged=false]")

# ---- house pads: level the plot at the house floor (foundation on the low side, cut on the high side) and blend
# its edge into the rolling street with steps of at most 1 block. Columns claimed by earlier plots are left alone.
CLAIMED = np.zeros((N, N), bool)
def pad(rect, gy, margin, blend, found):
    x0, z0, x1, z1 = rect
    for x in range(max(0, x0 - margin - blend), min(N, x1 + margin + blend + 1)):
        for z in range(max(0, z0 - margin - blend), min(N, z1 + margin + blend + 1)):
            if CLAIMED[x, z]: continue
            d = max(x0 - margin - x, 0, x - x1 - margin) + max(z0 - margin - z, 0, z - z1 - margin)
            h = int(H[x, z])
            t = gy if d == 0 else int(round(gy + (h - gy) * min(1.0, d / (blend + 1))))
            if t == h: continue
            surf = w.get(x, h, z)
            if t < h:
                for y in range(t + 1, h + 1): w.set(x, y, z, "air")
            else:
                for y in range(h, t): w.set(x, y, z, found if d == 0 else surf if y == h else "coarse_dirt" if "grass" in surf else surf)
            w.set(x, t, z, surf); H[x, z] = t
    CLAIMED[max(0, x0 - margin):x1 + margin + 1, max(0, z0 - margin):z1 + margin + 1] = True

# ---- buildings
TRADE_HALL = [282, 217, 296, 231]       # upper-city manor (gable roof), front south
STALL = ["red", "orange", "yellow", "cyan", "lime", "blue", "white", "purple"]
for f in P["features"]:
    k = f["kind"]; x0, z0, x1, z1 = f["rect"]; lab = f["label"]; fr = f.get("front") or "south"
    gy = g((x0 + x1) // 2, (z0 + z1) // 2)
    if k in ("villa", "mid", "slum"):
        pad((x0, z0, x1, z1), gy, {"villa": 2, "mid": 0, "slum": 0}[k], {"villa": 3, "mid": 2, "slum": 2}[k],
            {"villa": "polished_andesite", "mid": "mud_bricks", "slum": "cobblestone"}[k])
    CUR = dict(f, gy=gy, parts=[]); BLD.append(CUR)
    if k == "villa":
        rect = (x0, z0, x1, z1)
        if "terraced" in lab:
            A.house(w, rect, gy, "rich", 3, "flat", fr, rich=True, steps=True)
        elif "courtyard" in lab:
            A.house(w, rect, gy, "rich", 2, "hip", fr, rich=True, grad=A.GRAD_TILE)
            for x in range(x0 + 4, x1 - 3):
                for z in range(z0 + 4, z1 - 3):
                    for y in range(gy + 1, gy + 14):
                        w.set(x, y, z, "air")
                    w.set(x, gy, z, "grass_block[snowy=false]")
            w.set((x0 + x1) // 2, gy, (z0 + z1) // 2, "water[level=0]")
            for (x, z) in ((x0 + 4, z0 + 4), (x1 - 4, z1 - 4)):
                cypress(x, gy, z)
        elif "tower" in lab:
            A.house(w, rect, gy, "rich", 2, "hip", fr, rich=True, grad=A.GRAD_TILE)
            tx0 = x0 + 1 if (x0 + z0) % 2 else x1 - 5; tz0 = z0 + 1 if (x0 * 7 + z0) % 3 else z1 - 5
            A.house(w, (tx0, tz0, tx0 + 4, tz0 + 4), gy, "rich", 5, "hip", fr, rich=True, grad=["bricks", "granite", "polished_granite", "gold_block"])
        elif "palazzo" in lab:
            A.house(w, rect, gy, "rich", 3, "flat", fr, rich=True)
            dx, _, dz = A.FACES[fr]
            cells = A.edge(rect, fr)
            for i, (x, z) in enumerate(cells[1:-1]):
                if i % 2 == 1:
                    for y in (gy + 1, gy + 2):
                        w.set(x, y, z, "air")
                    w.set(x, gy + 3, z, stairs("sandstone", A.OPP[fr] if False else fr, "top"))
                else:
                    for y in (gy + 1, gy + 2, gy + 3):
                        w.set(x, y, z, "cut_sandstone" if y < gy + 3 else "chiseled_sandstone")
                w.set(x + dx, gy + 4, z + dz, slab("smooth_sandstone", "top"))
                w.set(x + dx, gy + 5, z + dz, A.WALLB.format("sandstone_wall"))
        elif "gable" in lab:
            A.house(w, rect, gy, "rich", 2, "gable", fr, rich=True, grad=A.GRAD_TILE)
            if list(rect) == TRADE_HALL:            # user request: an SMP villager trading hall instead of a villa
                import tradehall
                CUR["kind"] = "trading_hall"; CUR["label"] = "Merchants' Trading Hall"
                CUR["hall"] = tradehall.build(w, rect, gy, fr)
        else:
            A.house(w, rect, gy, "rich", 2 + (x0 + z0) % 2, "hip" if (x0 + z0) % 3 else "flat", fr, rich=True,
                    grad=[A.GRAD_TILE, A.GRAD_TEAL, A.GRAD_DARK][(x0 * 3 + z0) % 3])
        # garden: hedge ring with a gate gap, cypresses at the corners
        for x in range(x0 - 2, x1 + 3):
            for z in range(z0 - 2, z1 + 3):
                if (x in (x0 - 2, x1 + 2) or z in (z0 - 2, z1 + 2)) and w.get(x, gy + 1, z) == "air" and (x + z) % 7:
                    w.set(x, gy + 1, z, "jungle_leaves[distance=1,persistent=true,waterlogged=false]")
        for (x, z) in ((x0 - 2, z0 - 2), (x1 + 2, z1 + 2), (x0 - 2, z1 + 2), (x1 + 2, z0 - 2)):
            cypress(x, gy, z)
    elif k == "mid":
        A.house(w, (x0, z0, x1, z1), gy, f.get("style", "townhouse"), f.get("floors", 2), f.get("roof", "gable"), fr,
                shop=lab if f.get("shop") else None)
    elif k == "slum":
        A.shack(w, (x0, z0, x1, z1), gy, lab, fr, s=x0 * 31 + z0)
    elif k == "church":
        A.church(w, (x0, z0, x1, z1), gy, fr, big="Cathedral" in lab)
    elif k == "hall":
        A.house(w, (x0, z0, x1, z1), gy, "townhouse" if gy > 0 else "slum" if False else "townhouse", 2 if gy > 0 else 1, "hip", fr,
                grad=A.GRAD_TEAL if "Bath" in lab else A.GRAD_TILE)
        dx, _, dz = A.FACES[fr]
        for i, (x, z) in enumerate(A.edge((x0, z0, x1, z1), fr)):
            if i % 3 == 0:
                for y in range(gy + 1, gy + 4):
                    w.set(x + 2 * dx, y, z + 2 * dz, "cut_sandstone" if y < gy + 3 else "chiseled_sandstone")
            w.set(x + dx, gy + 4, z + dz, slab("smooth_sandstone")); w.set(x + 2 * dx, gy + 4, z + 2 * dz, slab("smooth_sandstone"))
    elif k == "plaza" and "Fountain" not in lab:
        A.house(w, (x0, z0, x1 - 7, z1), gy, "timber", 3 if "Inn" in lab else 2, "gable", fr)
        for z in range(z0, z1 + 1):
            for x in (x1 - 6, x1):
                w.set(x, gy + 1, z, A.FENCE.format("acacia_fence"))
        for x in range(x1 - 6, x1 + 1):
            for z in (z0, z1):
                w.set(x, gy + 1, z, A.FENCE.format("acacia_fence"))
            w.set(x, gy, (z0 + z1) // 2, "hay_block[axis=x]")
    elif k == "plaza":
        for x in range(x0, x1 + 1):
            for z in range(z0, z1 + 1):
                w.set(x, gy, z, "chiseled_sandstone" if (x + z) % 2 else "smooth_sandstone")
        for x in range(x0 + 1, x1):
            for z in range(z0 + 1, z1):
                w.set(x, gy, z, "water[level=0]")
        w.set((x0 + x1) // 2, gy, (z0 + z1) // 2, "chiseled_sandstone")
        for y in range(gy + 1, gy + 4):
            w.set((x0 + x1) // 2, y, (z0 + z1) // 2, "chiseled_sandstone" if y < gy + 3 else "gold_block")
    elif k == "market":
        for x in range(x0, x1 + 1):
            for z in range(z0, z1 + 1):
                w.set(x, gy, z, A.mix([("smooth_red_sandstone", 2), ("cut_red_sandstone", 1), ("packed_mud", 1)], x, 0, z))
        for i, (sx, sz) in enumerate([(sx, sz) for sx in range(x0 + 1, x1 - 2, 4) for sz in (z0 + 1, z1 - 3)]):
            col = STALL[i % 8]
            for x, z in ((sx, sz), (sx + 2, sz), (sx, sz + 2), (sx + 2, sz + 2)):
                for y in (gy + 1, gy + 2):
                    w.set(x, y, z, A.FENCE.format("acacia_fence"))
            for x in range(sx, sx + 3):
                for z in range(sz, sz + 3):
                    w.set(x, gy + 3, z, f"{col}_wool" if (x + z) % 2 else "white_wool")
            w.set(sx + 1, gy + 1, sz + 1, ["melon", "pumpkin", "hay_block[axis=y]", "barrel[facing=up,open=false]"][i % 4])
        cx, cz = (x0 + x1) // 2, (z0 + z1) // 2
        w.set(cx, gy, cz, "water[level=0]")
        for dx in (-1, 0, 1):
            for dz in (-1, 0, 1):
                if dx or dz:
                    w.set(cx + dx, gy + 1, cz + dz, A.WALLB.format("cobblestone_wall"))
    elif k == "farm":
        for x in range(x0, x1 + 1):
            for z in range(z0, z1 + 1):
                edge = x in (x0, x1) or z in (z0, z1)
                w.set(x, gy, z, "stripped_acacia_log[axis=x]" if edge else ("water[level=0]" if (z - z0) % 5 == 0 else "farmland[moisture=7]"))
                if not edge and (z - z0) % 5:
                    if "Orchard" in lab and (x - x0) % 4 == 2 and (z - z0) % 5 == 2:
                        w.set(x, gy, z, "grass_block[snowy=false]"); acacia(x, gy, z)
                    elif "Orchard" not in lab:
                        w.set(x, gy + 1, z, ["wheat[age=7]", "carrots[age=7]", "potatoes[age=7]"][(z - z0) // 5 % 3])
                    else:
                        w.set(x, gy, z, "grass_block[snowy=false]")
        if "Orchard" in lab:
            for i in range(3):
                w.set(x0 + 2 + 5 * i, gy + 1, z0 + 1, "beehive[facing=south,honey_level=0]")
    elif k == "tent":
        col = ["white", "light_gray", "brown", "orange"][(x0 + z0) % 4]
        for z in range(z0, z1 + 1):
            w.set(x0, gy + 1, z, f"{col}_wool"); w.set(x1, gy + 1, z, f"{col}_wool"); w.set(x0 + 1, gy + 2, z, f"{col}_wool")
        w.set(x0 + 1, gy + 1, z1 + 2, "campfire[facing=north,lit=true,signal_fire=false,waterlogged=false]")
    elif k == "well":
        for x in range(x0, x1 + 1):
            for z in range(z0, z1 + 1):
                w.set(x, gy + 1, z, A.WALLB.format("cobblestone_wall"))
        w.set(x0 + 1, gy + 1, z0 + 1, "water[level=0]")

# ---- upper city trees + street lamps
for k_ in range(600):
    a = rnd.uniform(0, 360); r = rnd.uniform(42, RU - 9)
    x, z = round(C + r * math.cos(math.radians(a))), round(C + r * math.sin(math.radians(a)))
    if max(abs(x - C), abs(z - C)) > P["MOAT"][1] + 2 and w.get(x, YU, z).startswith("grass") and \
            all(w.get(x + dx, YU + 1, z + dz) == "air" for dx in (-2, 0, 2) for dz in (-2, 0, 2)):
        (cypress if rnd.random() < 0.4 else acacia)(x, YU, z)
for x, z in zip(*np.nonzero(ROADS)):
    x, z = int(x), int(z)
    if (x * 7 + z * 13) % 41:
        continue
    for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        lx, lz = x + dx, z + dz
        gy = g(x, z)
        if 0 < lx < N - 1 and 0 < lz < N - 1 and not ROADS[lx, lz] and g(lx, lz) == gy and w.get(lx, gy + 1, lz) == "air" \
                and w.get(lx, gy + 4, lz) == "air" and R[lx, lz] < RM - 6:
            for y in range(gy + 1, gy + 4):
                w.set(lx, y, lz, A.WALLB.format("red_sandstone_wall"))
            w.set(lx, gy + 4, lz, "lantern[hanging=false,waterlogged=false]")
            break

for k_ in range(1500):
    x, z = rnd.randrange(5, N - 5), rnd.randrange(5, N - 5)
    if R[x, z] > RM + 50 and w.get(x, g(x, z) + 1, z) == "air" and w.get(x, g(x, z), z).startswith("red_sand") \
            and all(w.get(x + dx, g(x, z) + 1, z + dz) == "air" for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1))):
        for y in range(g(x, z) + 1, g(x, z) + 1 + rnd.randint(1, 3)):
            w.set(x, y, z, "cactus[age=0]")


# ---- keep interior, trial-chamber farm + fireplace door, keep interiors
import trial as T, keepint as K
TRIAL = T.build(w)
KEEPI = K.build(w)
A.house, A.shack = _house, _shack
