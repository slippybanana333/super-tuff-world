"""Massing mock-up of the v2 plan (not the final build): terrain tiers, walls, gates, castle, simple building
volumes with real heights and roof shapes. Used only for 3D reference renders."""
import json, math, random, sys
import numpy as np
sys.path.insert(0, "/home/user/mesa-town")
from mc import World, stairs, slab, fbm
import render as Rn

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
    w.set(int(x), g(x, z), int(z), "smooth_red_sandstone" if R[x, z] < RM else "dirt_path")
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

# ring walls + towers
def ring_wall(r0, r1, h, mat, cap):
    for x, z in zip(*np.nonzero((R >= r0) & (R <= r1))):
        x, z = int(x), int(z)
        if abs(x - C) <= 4 and z > C: continue
        gy = g(x, z); box(x, gy + 1, z, x, gy + h, z, mat)
        if R[x, z] > r1 - 1 and (x + z) % 2 == 0: w.set(x, gy + h + 1, z, cap)
ring_wall(RU - 5, RU - 2, 8, "smooth_red_sandstone", "white_terracotta")
ring_wall(RM - 5, RM - 2, 11, "red_sandstone", "cut_red_sandstone")
def tower(cx, cz, r, gy, h, mat, cone=None):
    for x in range(cx - r - 1, cx + r + 2):
        for z in range(cz - r - 1, cz + r + 2):
            d = math.hypot(x - cx, z - cz)
            if d <= r + 0.3:
                box(x, gy - 2, z, x, gy + h, z, mat)
                if cone is None and d > r - 0.8 and (x + z) % 2 == 0: w.set(x, gy + h + 1, z, mat)
    if cone:
        for k in range(r * 3):
            rr = r + 1 - k / 2.5
            if rr < 0.3:
                w.set(cx, gy + h + 1 + k, cz, "lightning_rod[facing=up,powered=false,waterlogged=false]"); break
            for x in range(cx - r - 1, cx + r + 2):
                for z in range(cz - r - 1, cz + r + 2):
                    if math.hypot(x - cx, z - cz) <= rr:
                        w.set(x, gy + h + 1 + k, z, cone[min(len(cone) - 1, k * len(cone) // (r * 3))])
GRAD = ["bricks", "granite", "polished_granite", "polished_granite"]
DARK = ["dark_oak_planks", "spruce_planks", "spruce_planks", "acacia_planks"]
for f in P["features"]:
    if f["kind"] == "tower":
        x0, z0, x1, z1 = f["rect"]; cx, cz = (x0 + x1) // 2, (z0 + z1) // 2
        inner = "Inner" in f["label"]
        tower(cx, cz, 3 if inner else 4, g(cx, cz), 12 if inner else 16, "cut_red_sandstone" if inner else "red_sandstone",
              GRAD if inner else None)

def hip(x0, z0, x1, z1, y, grad):
    i = 0
    while x0 - 1 + i <= x1 + 1 - i and z0 - 1 + i <= z1 + 1 - i:
        a, b, c, d = x0 - 1 + i, x1 + 1 - i, z0 - 1 + i, z1 + 1 - i
        mat = grad[min(len(grad) - 1, i * len(grad) // max(1, (min(x1 - x0, z1 - z0) + 3) // 2))]
        for x in range(a, b + 1):
            for z in range(c, d + 1):
                if x in (a, b) or z in (c, d) or a == b or c == d:
                    w.set(x, y + i, z, mat)
        i += 1
def gable(x0, z0, x1, z1, y, grad, wall):
    ax = (x1 - x0) >= (z1 - z0); i = 0
    n = ((z1 - z0) if ax else (x1 - x0)) // 2 + 2
    while True:
        mat = grad[min(len(grad) - 1, i * len(grad) // n)]
        if ax:
            a, b = z0 - 1 + i, z1 + 1 - i
            if a > b: break
            for x in range(x0 - 1, x1 + 2): w.set(x, y + i, a, mat); w.set(x, y + i, b, mat)
            for z in range(a + 1, b): w.set(x0, y + i, z, wall); w.set(x1, y + i, z, wall)
        else:
            a, b = x0 - 1 + i, x1 + 1 - i
            if a > b: break
            for z in range(z0 - 1, z1 + 2): w.set(a, y + i, z, mat); w.set(b, y + i, z, mat)
            for x in range(a + 1, b): w.set(x, y + i, z0, wall); w.set(x, y + i, z1, wall)
        i += 1
def shell(x0, z0, x1, z1, gy, h, wall, frame="stripped_jungle_log[axis=y]", glass="glass"):
    box(x0, gy, z0, x1, gy, z1, "smooth_red_sandstone")
    for x in range(x0, x1 + 1):
        for z in range(z0, z1 + 1):
            if x in (x0, x1) or z in (z0, z1):
                corner = x in (x0, x1) and z in (z0, z1)
                for y in range(gy + 1, gy + h + 1):
                    win = not corner and (x + z) % 3 == 1 and (y - gy) % 4 in (2, 3)
                    w.set(x, y, z, frame if corner else (glass if win else wall))
def flat_top(x0, z0, x1, z1, y, cap):
    for x in range(x0, x1 + 1):
        for z in range(z0, z1 + 1):
            w.set(x, y, z, cap if x in (x0, x1) or z in (z0, z1) else "smooth_red_sandstone")
            if (x in (x0, x1) or z in (z0, z1)) and (x + z) % 2 == 0: w.set(x, y + 1, z, cap)

for f in P["features"]:
    k = f["kind"]; x0, z0, x1, z1 = f["rect"]; gy = g((x0 + x1) // 2, (z0 + z1) // 2); lab = f["label"]
    if k == "villa":
        lv = 3 if "tower" in lab else 2
        if "terraced" in lab:
            for s in range(3):
                shell(x0 + 2 * s, z0 + 2 * s, x1, z1, gy + 4 * s, 4, "white_terracotta")
                flat_top(x0 + 2 * s, z0 + 2 * s, x1, z1, gy + 4 * s + 5, "cut_red_sandstone")
        else:
            shell(x0, z0, x1, z1, gy, 4 * lv, "white_terracotta")
            if "courtyard" in lab:
                flat_top(x0, z0, x1, z1, gy + 4 * lv + 1, "cut_red_sandstone")
                box(x0 + 4, gy + 1, z0 + 4, x1 - 4, gy + 4 * lv + 2, z1 - 4, "air"); box(x0 + 4, gy, z0 + 4, x1 - 4, gy, z1 - 4, "grass_block[snowy=false]")
                w.set((x0 + x1) // 2, gy, (z0 + z1) // 2, "water[level=0]")
            elif "gable" in lab:
                gable(x0, z0, x1, z1, gy + 4 * lv, DARK, "white_terracotta")
            elif "tower" in lab:
                cx, cz = x0 + 3, z0 + 3
                hip(x0, z0, x1, z1, gy + 4 * lv, GRAD)
                shell(cx - 2, cz - 2, cx + 2, cz + 2, gy + 4 * lv, 8, "white_terracotta"); hip(cx - 2, cz - 2, cx + 2, cz + 2, gy + 4 * lv + 8, GRAD)
            elif "palazzo" in lab:
                flat_top(x0, z0, x1, z1, gy + 4 * lv + 1, "cut_red_sandstone")
                for x in range(x0, x1 + 1, 2): box(x, gy + 1, z1 + 1, x, gy + 4, z1 + 1, "cut_red_sandstone")
                box(x0, gy + 5, z1 + 1, x1, gy + 5, z1 + 1, "smooth_red_sandstone_slab[type=bottom,waterlogged=false]")
            else:
                hip(x0, z0, x1, z1, gy + 4 * lv, GRAD)
        # garden hedge around
        for x in range(x0 - 2, x1 + 3):
            for z in (z0 - 2, z1 + 2):
                if w.get(x, gy + 1, z) == "air" and (x * 7 + z) % 5: w.set(x, gy + 1, z, "jungle_leaves[distance=1,persistent=true,waterlogged=false]")
    elif k == "mid":
        lv = 3 if "3 floors" in lab else 2 if ("2 floors" in lab or lab in ("tavern", "library")) else 1
        wall = rnd.choice(["mud_bricks", "packed_mud", "terracotta", "orange_terracotta"])
        for s in range(lv):
            a = (x0 + 2 * s, z0, x1, z1 - 2 * s) if "3 floors" in lab else (x0, z0, x1, z1)
            shell(*a, gy + 4 * s, 4, wall, "stripped_acacia_log[axis=y]")
        a = (x0 + 2 * (lv - 1), z0, x1, z1 - 2 * (lv - 1)) if "3 floors" in lab else (x0, z0, x1, z1)
        if lv == 1 or rnd.random() < 0.5:
            gable(*a, gy + 4 * lv, rnd.choice([GRAD, DARK, ["mud_bricks", "red_sandstone", "smooth_red_sandstone"]]), wall)
        else:
            flat_top(*a, gy + 4 * lv + 1, "stripped_acacia_log[axis=x]")
        if "house" not in lab:   # shop awning
            col = rnd.choice(["red", "yellow", "cyan", "lime", "orange", "blue"])
            box(x0, gy + 3, z1 + 1, x1, gy + 3, z1 + 1, f"{col}_wool")
    elif k == "slum":
        mat = rnd.choice(["oak_planks", "spruce_planks", "birch_planks", "stripped_oak_log[axis=y]", "mud_bricks", "dark_oak_planks"])
        if "stilt" in lab:
            for x, z in ((x0, z0), (x1, z0), (x0, z1), (x1, z1)): box(x, gy + 1, z, x, gy + 2, z, "oak_fence[east=false,west=false,north=false,south=false,waterlogged=false]")
            gy += 2
        for x in range(x0, x1 + 1):
            for z in range(z0, z1 + 1):
                if x in (x0, x1) or z in (z0, z1):
                    box(x, gy + 1, z, x, gy + 3, z, rnd.choice([mat, mat, mat, "oak_planks", "composter[level=0]"]))
        box(x0 - 1, gy + 4, z0 - 1, x1 + 1, gy + 4, z1 + 1, rnd.choice(["oak_slab", "spruce_slab", "birch_slab", "dark_oak_slab"]) + "[type=bottom,waterlogged=false]")
        if "yard" in lab:
            for x in range(x0 - 2, x1 + 3): w.set(x, gy + 1, z1 + 3, "oak_fence[east=true,west=true,north=false,south=false,waterlogged=false]")
    elif k == "tent":
        col = rnd.choice(["white", "light_gray", "brown", "orange"])
        box(x0, gy + 1, z0, x0, gy + 1, z1, f"{col}_wool"); box(x1, gy + 1, z0, x1, gy + 1, z1, f"{col}_wool"); box(x0 + 1, gy + 2, z0, x0 + 1, gy + 2, z1, f"{col}_wool")
        w.set(x0 + 1, gy + 1, z1 + 2, "campfire[facing=north,lit=true,signal_fire=false,waterlogged=false]")
    elif k == "well":
        box(x0, gy + 1, z0, x1, gy + 1, z1, "cobblestone"); w.set(x0 + 1, gy + 1, z0 + 1, "water[level=0]")
    elif k == "market":
        box(x0, gy, z0, x1, gy, z1, "smooth_red_sandstone")
        for i, (sx, sz) in enumerate([(sx, sz) for sx in range(x0 + 1, x1 - 2, 5) for sz in (z0 + 1, z1 - 3)]):
            col = ["red", "orange", "yellow", "cyan", "lime", "blue", "white", "brown"][i % 8]
            for x, z in ((sx, sz), (sx + 2, sz), (sx, sz + 2), (sx + 2, sz + 2)): box(x, gy + 1, z, x, gy + 2, z, "acacia_fence[east=false,west=false,north=false,south=false,waterlogged=false]")
            box(sx, gy + 3, sz, sx + 2, gy + 3, sz + 2, f"{col}_wool")
        w.set((x0 + x1) // 2, gy, (z0 + z1) // 2, "water[level=0]")
    elif k == "farm":
        for x in range(x0, x1 + 1):
            for z in range(z0, z1 + 1):
                edge = x in (x0, x1) or z in (z0, z1)
                w.set(x, gy, z, "stripped_acacia_log[axis=x]" if edge else ("water[level=0]" if (z - z0) % 5 == 0 else "farmland[moisture=7]"))
                if not edge and (z - z0) % 5: w.set(x, gy + 1, z, ["wheat[age=7]", "carrots[age=7]", "potatoes[age=7]"][(z - z0) // 5 % 3])
    elif k == "plaza":
        if "Fountain" in lab:
            box(x0, gy, z0, x1, gy, z1, "smooth_red_sandstone"); box(x0 + 2, gy, z0 + 2, x1 - 2, gy, z1 - 2, "water[level=0]")
            w.set((x0 + x1) // 2, gy + 1, (z0 + z1) // 2, "chiseled_red_sandstone")
        elif "Temple" in lab:
            shell(x0, z0, x1, z1, gy, 10, "smooth_sandstone", "chiseled_red_sandstone"); hip(x0, z0, x1, z1, gy + 10, GRAD)
            cx, cz = (x0 + x1) // 2, z0 + 2; shell(cx - 2, cz - 2, cx + 2, cz + 2, gy + 10, 8, "smooth_sandstone"); hip(cx - 2, cz - 2, cx + 2, cz + 2, gy + 18, ["gold_block"])
        else:
            shell(x0, z0, x1 - 6, z1, gy, 8, "mud_bricks", "stripped_acacia_log[axis=y]"); gable(x0, z0, x1 - 6, z1, gy + 8, DARK, "mud_bricks")
            for x in range(x1 - 5, x1 + 1):
                for z in (z0, z1): w.set(x, gy + 1, z, "acacia_fence[east=true,west=true,north=false,south=false,waterlogged=false]")
    elif k == "gate":
        cx = (x0 + x1) // 2; zt = z1
        hgt = {"Main Gatehouse": 16, "Upper Gate": 12}.get(lab, 0)
        if hgt:
            for sx in (x0, x1 - 4):
                tower(sx + 2, z1 - 3, 3, gy, hgt, "red_sandstone" if "Main" in lab else "cut_red_sandstone", GRAD)
            box(x0 + 4, gy + 6, z1 - 5, x1 - 4, gy + hgt - 3, z1 - 1, "cut_red_sandstone")
            box(cx - 3, gy + 1, z1 - 5, cx + 3, gy + 5, z1 - 1, "air"); box(cx - 3, gy + 5, z1 - 1, cx + 3, gy + 5, z1 - 1, "iron_bars[east=true,west=true,north=false,south=false,waterlogged=false]")

# ---------------- castle
gy = YU; K = P["CASTLE"]; m0, m1 = P["MOAT"]
for x in range(C - m1, C + m1 + 1):
    for z in range(C - m1, C + m1 + 1):
        d = max(abs(x - C), abs(z - C))
        if m0 <= d <= m1:
            box(x, gy - 3, z, x, gy, z, "water[level=0]"); w.set(x, gy - 4, z, "red_sandstone")
        elif d <= K:
            w.set(x, gy, z, "smooth_red_sandstone" if d < K - 2 else "red_sandstone")
for x in range(C - K, C + K + 1):
    for z in range(C - K, C + K + 1):
        d = max(abs(x - C), abs(z - C))
        if d >= K - 2:
            box(x, gy + 1, z, x, gy + 12, z, "red_sandstone" if d == K else "cut_red_sandstone")
            if d == K and (x + z) % 2 == 0: w.set(x, gy + 13, z, "white_terracotta")
            if d < K: w.set(x, gy + 12, z, "smooth_red_sandstone")
for sx in (-1, 1):
    for sz in (-1, 1):
        tower(C + sx * K, C + sz * K, 6, gy, 22, "red_sandstone", GRAD)
# keep
kx0, kx1 = C - 13, C + 13
shell(kx0, kx0, kx1, kx1, gy, 26, "white_terracotta", "chiseled_red_sandstone")
flat_top(kx0, kx0, kx1, kx1, gy + 27, "red_sandstone")
for sx in (kx0, kx1):
    for sz in (kx0, kx1):
        tower(sx, sz, 3, gy, 31, "cut_red_sandstone", GRAD)
shell(C - 4, C - 4, C + 4, C + 4, gy + 27, 10, "white_terracotta", "chiseled_red_sandstone")
hip(C - 4, C - 4, C + 4, C + 4, gy + 37, GRAD)
w.set(C, gy + 43, C, "lightning_rod[facing=up,powered=false,waterlogged=false]")
# courtyard buildings
for (a, b, c, d, wall, lab) in ((-26, -26, -17, -8, "smooth_sandstone", "chapel"), (-26, 6, -17, 26, "mud_bricks", "barracks"),
                                (17, -26, 26, -8, "spruce_planks", "stables"), (17, 6, 26, 18, "mud_bricks", "smithy"), (17, -5, 26, 3, "acacia_planks", "granary")):
    shell(C + a, C + b, C + c, C + d, gy, 7 if lab == "chapel" else 5, wall)
    gable(C + a, C + b, C + c, C + d, gy + (7 if lab == "chapel" else 5), GRAD if lab != "stables" else DARK, wall)
    if lab == "chapel":
        tower(C + (a + c) // 2, C + b + 2, 2, gy, 14, "smooth_sandstone", GRAD)
box(C - 8, gy, C + 18, C + 8, gy, C + 26, "grass_block[snowy=false]"); box(C - 1, gy, C + 21, C + 1, gy, C + 23, "water[level=0]")
# gatehouse + drawbridge
for sx in (-6, 6):
    tower(C + sx, C + K, 3, gy, 18, "red_sandstone", GRAD)
box(C - 3, gy + 1, C + K - 2, C + 3, gy + 6, C + K, "air")
box(C - 3, gy + 6, C + K, C + 3, gy + 6, C + K, "iron_bars[east=true,west=true,north=false,south=false,waterlogged=false]")
box(C - 2, gy, C + m0 - 1, C + 2, gy, C + m1 + 1, "spruce_planks")
for x in (C - 3, C + 3):
    for z in range(C + m0 - 1, C + m1 + 2): w.set(x, gy + 1, z, "chain[axis=x,waterlogged=false]") if False else w.set(x, gy + 1, z, "spruce_fence[east=false,west=false,north=true,south=true,waterlogged=false]")
# upper gardens: trees
for k in range(220):
    a = rnd.uniform(0, 360); r = rnd.uniform(40, RU - 10)
    x, z = round(C + r * math.cos(math.radians(a))), round(C + r * math.sin(math.radians(a)))
    if max(abs(x - C), abs(z - C)) > P["MOAT"][1] + 2 and all(w.get(x + dx, YU + 1, z + dz) == "air" for dx in (-2, 0, 2) for dz in (-2, 0, 2)) \
            and w.get(x, YU, z).startswith("grass"):
        box(x, YU + 1, z, x, YU + 4, z, "acacia_log[axis=y]")
        for dx in range(-2, 3):
            for dz in range(-2, 3):
                if abs(dx) + abs(dz) <= 3 and w.get(x + dx, YU + 5, z + dz) == "air":
                    w.set(x + dx, YU + 5, z + dz, "acacia_leaves[distance=1,persistent=true,waterlogged=false]")
# cacti in the wild
for k in range(1500):
    x, z = rnd.randrange(5, N - 5), rnd.randrange(5, N - 5)
    if R[x, z] > RM + 4 and w.get(x, g(x, z) + 1, z) == "air" and w.get(x, g(x, z), z).startswith("red_sand"):
        box(x, g(x, z) + 1, z, x, g(x, z) + rnd.randint(1, 3), z, "cactus[age=0]")

D = "/home/user/mesa-town/v2/"
views = sys.argv[1:] or ["all"]
def v(name):
    return "all" in views or name in views
if v("overview"): Rn.iso(w, 40, 40, 560, 560, D + "ref_overview.png", 2, None, -4, "v2 mock-up - whole city (from the south-east)")
if v("castle"):   Rn.iso(w, C - 45, C - 45, C + 50, C + 58, D + "ref_castle.png", 6, None, YU - 6, "Castle - fortress keep, moat, curtain wall, cone towers")
if v("upper"):    Rn.iso(w, C - 110, C - 20, C + 110, C + 125, D + "ref_upper.png", 3, None, YM - 4, "Upper city - villas around the castle, inner wall, upper gate")
if v("gate"):     Rn.iso(w, C - 55, C + 150, C + 55, C + 260, D + "ref_gate.png", 5, None, -4, "Main gatehouse, ramp up the cliff, slums at the foot")
if v("mid"):      Rn.iso(w, C + 90, C - 90, C + 200, C + 90, D + "ref_mid.png", 4, None, -4, "Mid city (east) - houses, shops, outer wall on the cliff")
if v("slums"):
    qs = sorted({f.get("quarter") for f in P["features"] if f.get("quarter") is not None}, key=lambda q: abs(q - 45))
    q = qs[0]; qx, qz = round(C + (RM + 16) * math.cos(math.radians(q))), round(C + (RM + 16) * math.sin(math.radians(q)))
    Rn.iso(w, qx - 45, qz - 45, qx + 45, qz + 45, D + "ref_slums.png", 6, None, -4, "Slums - one shanty quarter at the foot of the cliff (south-east)")
print("done")
