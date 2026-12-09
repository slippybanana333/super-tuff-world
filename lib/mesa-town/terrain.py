"""Mesa terrain: upper plateau, cliff ledge, canyon floor, slum flats, wild mesas, hoodoos, oasis."""
import math
import numpy as np
from mc import World, fbm

N = 600
C = 300
TOP = 32        # upper city surface block
LEDGE = 16      # ledge surface
R_PLATEAU = 70
R_LEDGE = 77
R_OUTER_WALL = 150
R_SLUM = 212
OASIS = (468, 214, 13)   # x, z, radius

BAND_COLORS = ["orange_terracotta", "yellow_terracotta", "brown_terracotta", "red_terracotta",
               "white_terracotta", "light_gray_terracotta", "orange_terracotta", "red_terracotta"]

def make_bands(rng, ymin, ymax):
    bands = ["terracotta"] * (ymax - ymin + 8)
    i = 0
    while i < len(bands):
        i += rng.integers(1, 4)
        if i >= len(bands):
            break
        col = BAND_COLORS[rng.integers(len(BAND_COLORS))]
        for k in range(rng.integers(1, 4)):
            if i + k < len(bands):
                bands[i + k] = col
        i += 3
    return bands

def generate(w: World, seed=7):
    rng = np.random.default_rng(seed)
    X, Z = np.meshgrid(np.arange(N), np.arange(N), indexing="ij")
    dx, dz = X - C, Z - C
    r = np.hypot(dx, dz)
    edge_n = fbm(N, N, 14, rng, 3) * 2 - 1                    # -1..1
    rp = r + edge_n * 1.8
    Hm = np.zeros((N, N), int)
    Hm[rp < R_LEDGE] = LEDGE
    Hm[rp < R_PLATEAU] = TOP

    # ---- wild mesas outside the slums, faded at the box edge
    m = fbm(N, N, 90, rng, 4)
    edge = np.minimum(np.minimum(X, Z), np.minimum(N - 1 - X, N - 1 - Z))
    ramp = np.clip((r - R_SLUM - 18) / 25, 0, 1) * np.clip((292 - r) / 16, 0, 1)
    mv = m * ramp
    mesa = np.zeros((N, N), int)
    mesa[mv > 0.42] = 14
    mesa[mv > 0.50] = 24
    mesa[mv > 0.58] = 34
    # keep the south road corridor open (canyon pass)
    road = (np.abs(dx) <= 8) & (dz > 0)
    mesa[road] = 0
    dunes = (fbm(N, N, 25, rng, 3) * 3).astype(int) * (r > R_SLUM + 8) * (edge > 4)
    wild = r >= R_SLUM
    Hm = np.where(wild, np.maximum(mesa, dunes), Hm)
    Hm[road & (r > R_OUTER_WALL)] = 0

    # ---- oasis basin
    ox, oz, orad = OASIS
    od = np.hypot(X - ox, Z - oz) + edge_n * 1.5
    basin = od < orad
    depth = np.clip(((orad - od) / orad * 6).astype(int), 1, 4)
    Hm = np.where(basin, -depth, np.where(od < orad + 6, 0, Hm))

    # ---- hoodoos
    hoodoos = []
    tries = 0
    while len(hoodoos) < 34 and tries < 4000:
        tries += 1
        a = rng.uniform(0, 2 * math.pi); rr = rng.uniform(R_SLUM + 6, 285)
        hx, hz = int(C + rr * math.cos(a)), int(C + rr * math.sin(a))
        if not (6 < hx < N - 7 and 6 < hz < N - 7):
            continue
        if abs(hx - C) < 14 and hz > C:
            continue
        if math.hypot(hx - ox, hz - oz) < orad + 10:
            continue
        if Hm[hx, hz] != 0 or any(math.hypot(hx - a2, hz - b2) < 12 for a2, b2, _, _ in hoodoos):
            continue
        hoodoos.append((hx, hz, rng.uniform(1.4, 2.6), int(rng.integers(12, 28))))

    # ---- write columns
    bands = make_bands(rng, w.ymin, w.ymax)
    band_ids = np.array([w.id(b) for b in bands])
    off = (fbm(N, N, 40, rng, 2) * 5).astype(int)
    rs_id, rsand_id = w.id("red_sandstone"), w.id("red_sand")
    surf = np.full((N, N), rsand_id)
    sn = fbm(N, N, 10, rng, 3)
    surf[sn > 0.62] = w.id("coarse_dirt")
    top_zone = Hm == TOP
    grass_n = fbm(N, N, 8, rng, 2)
    surf[top_zone] = np.where(grass_n[top_zone] > 0.38, w.id("grass_block[snowy=false]"), w.id("coarse_dirt"))
    high = Hm >= 24
    surf[high & (sn > 0.55)] = w.id("coarse_dirt")
    surf[high & (grass_n > 0.62)] = w.id("grass_block[snowy=false]")
    for yy in range(w.H):
        y = w.ymin + yy
        col = np.zeros((N, N), np.uint16)
        below = y < Hm
        bidx = np.clip(y - w.ymin + off, 0, len(bands) - 1)
        col[below] = band_ids[bidx][below]
        sand_layer = below & (Hm <= 2) & (y >= Hm - 3)
        col[sand_layer] = rs_id
        col[y == Hm] = surf[y == Hm]
        w.v[:, yy, :] = col
    # hoodoos (banded pillars with red sandstone caps)
    for hx, hz, hr, hh in hoodoos:
        for x in range(hx - 4, hx + 5):
            for z in range(hz - 4, hz + 5):
                d = math.hypot(x - hx, z - hz)
                for y in range(1, hh + 1):
                    rad = hr * (1.0 - 0.25 * math.sin(y / hh * math.pi)) + (0.8 if y == hh else 0)
                    if d <= rad:
                        w.set(x, y, z, "red_sandstone" if y >= hh - 1 else bands[min(y - w.ymin + 2, len(bands) - 1)])
    # oasis water: surface at y = -1
    wid = w.id("water[level=0]")
    for x in range(ox - orad - 3, ox + orad + 4):
        for z in range(oz - orad - 3, oz + orad + 4):
            if Hm[x, z] < 0:
                for y in range(Hm[x, z] + 1, 0):
                    w.v[x, y - w.ymin, z] = wid
                w.set(x, Hm[x, z], z, "sand")
                w.set(x, Hm[x, z] - 1, z, "sandstone")
    return Hm, hoodoos, bands
