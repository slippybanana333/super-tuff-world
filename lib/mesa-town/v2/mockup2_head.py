"""Massing mock-up of the v2 plan (not the final build): terrain tiers, walls, gates, castle, simple building
volumes with real heights and roof shapes. Used only for 3D reference renders."""
import json, math, random, sys
import numpy as np
sys.path.insert(0, "/home/user/mesa-town")
from mc import World, stairs, slab, fbm
import render as Rn
import arch as A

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
