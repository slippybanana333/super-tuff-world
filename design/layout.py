"""Super Tuff World - layout designer.
Reads layout.json (regions, rivers, town) and makes the design maps for a 20k x 20k world:
  out/map_2d.png      labelled biome map (10 blocks per pixel)
  out/world_3d.png    3D overview of the whole world
  out/town_3d.png     3D close-up: Canyon Cliff City in its surroundings (1:1 blocks)
  out/height.npy, out/biome.npy  (2000x2000 arrays, [z, x], 10 blocks/px) for the real build later
Coordinates: Minecraft x (east) and z (south); the map spans -10000..10000 on both axes.
Run: python3 layout.py [2d] [3d] [town]
"""
import json, math, os, sys, time
import numpy as np
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out")
SPEC = json.load(open(os.path.join(HERE, "layout.json")))
HALF = SPEC["size"] // 2          # 10000
PX = 10                           # blocks per pixel
N = SPEC["size"] // PX            # 2000
SEA = 63

# ---------------------------------------------------------------- biome table
# name: (map colour, base height, amplitude, style)   style: roll | ridge | mesa | flat | dune
B = {
    "plains":           ((141, 182, 96), 69, 5, "roll"),
    "forest":           ((74, 132, 56), 72, 9, "roll"),
    "birch_forest":     ((104, 158, 82), 72, 9, "roll"),
    "dark_forest":      ((46, 86, 34), 71, 7, "roll"),
    "taiga":            ((52, 104, 80), 76, 12, "roll"),
    "snowy_taiga":      ((160, 190, 186), 80, 14, "roll"),
    "snowy_plains":     ((236, 241, 246), 69, 5, "roll"),
    "ice_spikes":       ((190, 220, 245), 70, 5, "roll"),
    "jagged_peaks":     ((222, 226, 236), 150, 95, "ridge"),
    "frozen_peaks":     ((200, 216, 238), 140, 85, "ridge"),
    "windswept_hills":  ((112, 132, 112), 92, 32, "ridge"),
    "meadow":           ((134, 196, 104), 100, 12, "roll"),
    "cherry_grove":     ((238, 170, 204), 104, 16, "roll"),
    "savanna":          ((190, 178, 96), 73, 8, "roll"),
    "badlands":         ((214, 92, 40), 70, 3, "roll"),
    "eroded_badlands":  ((196, 70, 30), 71, 4, "roll"),
    "wooded_badlands":  ((170, 140, 90), 72, 4, "roll"),
    "desert":           ((232, 208, 140), 68, 7, "dune"),
    "swamp":            ((84, 104, 62), 63.8, 1.6, "flat"),
    "mangrove_swamp":   ((62, 94, 62), 63.4, 1.6, "flat"),
    "jungle":           ((44, 140, 24), 76, 16, "roll"),
    "mushroom_fields":  ((168, 128, 168), 68, 6, "roll"),
    "ocean":            ((44, 86, 176), 44, 6, "flat"),
    "deep_ocean":       ((28, 56, 136), 30, 6, "flat"),
    "warm_ocean":       ((44, 156, 196), 50, 4, "flat"),
    "river":            ((64, 118, 214), 56, 0, "flat"),
    "beach":            ((240, 226, 172), 64, 0, "flat"),
    "snowy_beach":      ((232, 232, 222), 64, 0, "flat"),
}
OCEANS = ("ocean", "deep_ocean", "warm_ocean")
# full-resolution relief added in fine() (blocks, ridged share 0..1): replaces the old 9-block bump noise
DETAIL = {"plains": (7, 0), "forest": (12, 0), "birch_forest": (11, 0), "dark_forest": (10, 0), "taiga": (16, .2),
          "snowy_taiga": (16, .2), "snowy_plains": (6, 0), "ice_spikes": (6, 0), "jagged_peaks": (55, 1), "frozen_peaks": (45, .8),
          "windswept_hills": (30, .7), "meadow": (12, 0), "cherry_grove": (18, .2), "savanna": (9, 0), "desert": (6, 0),
          "swamp": (1.5, 0), "mangrove_swamp": (1.2, 0), "jungle": (18, .2), "mushroom_fields": (10, 0)}
NAMES = list(B)
BI = {n: i for i, n in enumerate(NAMES)}

# ---------------------------------------------------------------- noise
def vnoise(cell, seed):
    rng = np.random.default_rng(seed)
    g = N // cell + 4
    a = rng.random((g, g)).astype(np.float32)
    im = Image.fromarray(a, "F").resize((g * cell, g * cell), Image.BICUBIC)
    o = rng.integers(0, cell)
    return np.asarray(im)[o:o + N, o:o + N] * 2 - 1

def fbm(cell, octaves, seed, gain=0.5):
    s, amp, tot = np.zeros((N, N), np.float32), 1.0, 0.0
    for k in range(octaves):
        c = max(2, cell >> k)
        s += amp * vnoise(c, seed * 31 + k); tot += amp; amp *= gain
    return s / tot

def smooth(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)

def box_blur(a, r):
    for ax in (0, 1):
        c = np.cumsum(np.pad(a, [(r + 1, r) if i == ax else (0, 0) for i in range(2)], mode="edge"), axis=ax)
        a = (np.take(c, range(2 * r + 1, c.shape[ax]), axis=ax) - np.take(c, range(0, c.shape[ax] - 2 * r - 1), axis=ax)) / (2 * r + 1)
    return a

# coordinate-based value noise (same result at any resolution: map, 1:4 and 1:1 renders all agree)
def cnoise(X, Z, cell, seed):
    x = np.asarray(X, np.float64) / cell; z = np.asarray(Z, np.float64) / cell
    xi = np.floor(x).astype(np.int64); zi = np.floor(z).astype(np.int64)
    fx = x - xi; fz = z - zi
    fx = fx * fx * (3 - 2 * fx); fz = fz * fz * (3 - 2 * fz)
    def hsh(i, j):
        h = (i * 374761393 + j * 668265263 + seed * 1442695041) & 0xFFFFFFFF
        h = ((h ^ (h >> 13)) * 1274126177) & 0xFFFFFFFF
        return ((h ^ (h >> 16)) & 0xFFFF) / 65535.0
    a, b, c, d = hsh(xi, zi), hsh(xi + 1, zi), hsh(xi, zi + 1), hsh(xi + 1, zi + 1)
    v = a + (b - a) * fx + (c - a) * fz + (a - b - c + d) * fx * fz
    return (v * 2 - 1).astype(np.float32)

def cfbm(X, Z, cell, octaves, seed):
    s, amp, tot = 0, 1.0, 0.0
    for k in range(octaves):
        s = s + amp * cnoise(X, Z, max(2, cell / 2 ** k), seed * 17 + k); tot += amp; amp *= 0.5
    return s / tot

MESA = ("badlands", "eroded_badlands", "wooded_badlands")
TIER = 22          # height of one plateau step

def mesa_delta(X, Z):
    """badlands relief added on top of the base height: (plateaus, spires, floor variation)"""
    wx = X + 300 * cfbm(X, Z, 520, 3, 31); wz = Z + 300 * cfbm(X, Z, 520, 3, 32)
    p = cfbm(wx, wz, 1000, 4, 33) + 0.10 * cfbm(X, Z, 120, 2, 39)
    plat = 0
    for k, th in enumerate((-0.06, 0.10, 0.22)):              # three tiers with steep, cliff-like edges
        e = th + 0.03 * cfbm(X, Z, 80, 2, 40 + k)             # ragged cliff line
        plat = plat + TIER * (1.15 if k == 0 else 1.0) * smooth(e, e + 0.012, p)
    b = cfbm(X, Z, 260, 3, 44)                                # isolated buttes on the canyon floors
    plat = np.maximum(plat, TIER * 1.6 * smooth(0.36, 0.372, b))
    plat = plat + 1.5 * cfbm(X, Z, 40, 2, 34) * (plat > 5)
    spires = smooth(0.42, 0.62, cfbm(X, Z, 34, 2, 35)) * (34 + 22 * cfbm(X, Z, 260, 2, 36))
    var = 2.6 * cfbm(X, Z, 150, 3, 37) + 1.1 * cfbm(X, Z, 36, 2, 38)
    return plat, spires, var

def town_rings(X, Z):
    """(outer, inner) weights: outer=1 where plateaus may rise, inner=1 where the floor may vary"""
    outer = np.ones_like(X, dtype=np.float32); inner = np.ones_like(X, dtype=np.float32)
    for t in SPEC["towns"]:
        rd = np.hypot(X - t["x"], Z - t["z"])
        fr = t.get("flat_radius", 552)
        outer = np.minimum(outer, smooth(fr, fr + 170, rd))
        inner = np.minimum(inner, smooth(t["size"] / 2 + 20, t["size"] / 2 + 120, rd))
    return outer, inner

# ---------------------------------------------------------------- circular spire maze
MZ = {}
NB = 32768                     # angular bins for wall openings (< 1 block wide even at r = 3900)

def build_maze():
    if MZ:
        return MZ
    ms = SPEC["maze"]; t = ms
    rng = np.random.default_rng(ms["seed"])
    r = ms["clear_r"]
    Rw, T, P = [], [], []
    while r < ms["rmax"]:
        tw = rng.uniform(ms["wall_min"], ms["wall_max"]) * (1.6 if rng.random() < 0.12 else 1.0)
        u = rng.random()
        pw = rng.integers(ms["pass_min"], 5) if u < 0.25 else (rng.integers(5, 13) if u < 0.7 else rng.integers(13, ms["pass_max"] + 1))
        Rw.append(r + tw / 2); T.append(tw); P.append(float(pw))
        r += tw + pw
    nW = len(Rw); nC = nW - 1                       # corridor i lies between wall i and wall i+1
    ncell, TR = [], []
    for i in range(nC):
        mid = Rw[i] + T[i] / 2 + P[i] / 2
        ncell.append(max(8, int(2 * math.pi * mid / rng.uniform(70, 150))))
        TR.append(rng.uniform(8, 30))
    off = np.cumsum([0] + ncell)
    nid = lambda i, j: off[i] + (j % ncell[i])
    edges = []                                      # (a, b, kind, data)
    for i in range(nC):
        for j in range(ncell[i]):
            edges.append((nid(i, j), nid(i, j + 1), "t", (i, (j + 1) % ncell[i])))
    for i in range(nC - 1):
        a_i, a_o = 2 * math.pi / ncell[i], 2 * math.pi / ncell[i + 1]
        for j in range(ncell[i]):
            lo, hi = j * a_i, (j + 1) * a_i
            for jj in range(int(lo // a_o), int(math.ceil(hi / a_o))):
                o0, o1 = max(lo, jj * a_o), min(hi, (jj + 1) * a_o)
                if o1 - o0 > 1e-6:
                    edges.append((nid(i, j), nid(i + 1, jj), "r", (i + 1, o0, o1)))
    parent = list(range(off[-1]))
    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]; x = parent[x]
        return x
    order = rng.permutation(len(edges)); opened = np.zeros(len(edges), bool)
    for e in order:
        a, b = find(edges[e][0]), find(edges[e][1])
        if a != b:
            parent[a] = b; opened[e] = True
        elif rng.random() < ms["loops"]:
            opened[e] = True
    # clearings: open every edge around a few cells
    clear = set(rng.choice(off[-1], ms["clearings"], replace=False).tolist())
    for e, (a, b, k, dta) in enumerate(edges):
        if a in clear or b in clear:
            opened[e] = True
    ring_open = np.zeros((nW, NB), bool)
    radial_closed = np.ones(off[-1], bool)          # index off[i] + j = wall between cell j-1 and j
    def mark(wall, c, half):
        b0 = int(math.floor((c - half) / (2 * math.pi) * NB)); b1 = int(math.ceil((c + half) / (2 * math.pi) * NB))
        ring_open[wall, np.arange(b0, b1 + 1) % NB] = True
    def gap():
        u = rng.random()
        return float(rng.integers(2, 5) if u < 0.3 else (rng.integers(5, 13) if u < 0.75 else rng.integers(13, 21)))
    for e, (a, b, k, dta) in enumerate(edges):
        if not opened[e]:
            continue
        if k == "t":
            i, j = dta; radial_closed[off[i] + j] = False
        else:
            wall, o0, o1 = dta
            half = min(gap() / 2 / Rw[wall], (o1 - o0) / 2 * 0.9)
            mark(wall, o0 + (o1 - o0) * rng.uniform(0.3, 0.7), half)
    for g in range(ms["inner_gates"]):              # gates from the town clearing into the maze
        mark(0, (g + rng.uniform(0.3, 0.7)) / ms["inner_gates"] * 2 * math.pi, rng.uniform(8, 16) / Rw[0])
    for j in range(ncell[-1]):                      # entries through the outermost wall
        if rng.random() < ms["outer_entry_chance"]:
            a_o = 2 * math.pi / ncell[-1]
            mark(nW - 1, (j + 0.5) * a_o, gap() / 2 / Rw[-1])
    MZ.update(Rw=np.array(Rw), T=np.array(T), P=np.array(P), ncell=np.array(ncell), TR=np.array(TR), off=off,
              ring_open=ring_open, radial_closed=radial_closed, cx=t["x"], cz=t["z"])
    print(f"maze: {nW} ring walls, {off[-1]} cells, passages {min(P):.0f}-{max(P):.0f}, r {Rw[0]:.0f}-{Rw[-1]:.0f}")
    return MZ

def maze_field(X, Z):
    """height above the floor of the spire walls (0 in passages)"""
    M = build_maze()
    wx = X - M["cx"] + 170 * cfbm(X, Z, 800, 3, 61) + 32 * cfbm(X, Z, 230, 2, 66)
    wz = Z - M["cz"] + 170 * cfbm(X, Z, 800, 3, 62) + 32 * cfbm(X, Z, 230, 2, 67)
    r = np.hypot(wx, wz); th = np.arctan2(wz, wx) % (2 * math.pi)
    bins = (th / (2 * math.pi) * NB).astype(np.int64) % NB
    Rw, T, nW = M["Rw"], M["T"], len(M["Rw"])
    k = np.searchsorted(Rw, r)
    # walls only ever shrink from their nominal thickness (so passages never close): ragged, eroded edges
    tfac = 0.50 + 0.30 * (0.5 + 0.5 * cfbm(X, Z, 70, 2, 63)) + 0.20 * (0.5 + 0.5 * cfbm(X, Z, 11, 2, 68))
    pen = np.zeros(r.shape, np.float32)
    for kk, sign in ((k - 1, 1), (k, -1)):
        ok = (kk >= 0) & (kk < nW)
        kc = np.clip(kk, 0, nW - 1)
        d = (r - Rw[kc]) * sign
        half = T[kc] / 2 * tfac
        s = ok & (d < half) & ~M["ring_open"][kc, bins]
        pen = np.where(s, np.maximum(pen, (half - d) / half), pen)
    i = k - 1
    okc = (i >= 0) & (i < nW - 1)
    ic = np.clip(i, 0, nW - 2)
    n = M["ncell"][ic]; a = 2 * math.pi / n
    u = th / a; b = np.round(u).astype(np.int64) % n
    arc = np.abs(u - np.round(u)) * a * r
    half = M["TR"][ic] / 2 * tfac
    s = okc & (arc < half) & M["radial_closed"][M["off"][ic] + b]
    pen = np.where(s, np.maximum(pen, (half - arc) / half), pen)
    H = SPEC["maze"]["height"]
    spike = 0.5 + 0.5 * cfbm(X, Z, 26, 3, 65)                 # rows of separate spire peaks along each wall
    hw = H * (0.62 + 0.14 * cfbm(X, Z, 500, 2, 64) + 0.32 * smooth(0.3, 0.75, spike))
    hw = np.minimum(hw, H + 8)
    prof = 0.45 + 0.55 * smooth(0, 0.7, pen) ** 0.7                 # steep cliff, then a rounded crest
    return np.where(pen > 0, hw * prof, 0).astype(np.float32)

def sinkhole(X, Z):
    out = 0
    for t in [SPEC["maze"]]:
        sk = t.get("sinkhole")
        if not sk:
            continue
        d = np.hypot(X - t["x"] - sk["dx"], Z - t["z"] - sk["dz"]) / (sk["r"] * (1 + 0.12 * cfbm(X, Z, 60, 2, 70)))
        depth = t["ground_y"] - sk["bottom_y"]
        out = out + depth * (1 - smooth(0.80, 0.83, d)) + 16 * smooth(0.80, 0.83, d) * (1 - smooth(0.92, 0.95, d)) \
              + 5 * smooth(0.92, 0.95, d) * (1 - smooth(0.99, 1.02, d))
    return out

def maze_roll(X, Z):
    """rolling passage floor (user: the maze floor was dead flat): low dunes and dips of about +-5 blocks,
    gone near the centre clearing (the sinkhole rim + the Descent Tower bridge need their fixed height)"""
    t = SPEC["maze"]
    r = np.hypot(X - t["x"], Z - t["z"])
    k = smooth(t.get("clear_r", 340) + 20, t.get("clear_r", 340) + 120, r)
    return k * (4.0 * cfbm(X, Z, 110, 3, 81) + 1.5 * cfbm(X, Z, 28, 2, 82))

def relief(X, Z, fade, ero, mz):
    plat, spires, var = mesa_delta(X, Z)
    outer, inner = town_rings(X, Z)
    mh = maze_field(X, Z) + maze_roll(X, Z) if np.max(mz) > 0.01 else 0
    return fade * (outer * (1 - mz) * (plat + spires * ero) + mz * mh + inner * var) - sinkhole(X, Z)

def detail(X, Z, amp, ridge):
    """natural multi-scale relief: domain-warped fBm (rolling) blended with ridged fBm (mountains); amp in blocks"""
    if np.max(amp) < 0.05:
        return 0
    wx = X + 90 * cfbm(X, Z, 400, 3, 71); wz = Z + 90 * cfbm(X, Z, 400, 3, 72)
    roll = cfbm(wx, wz, 260, 6, 73)                                   # -1..1, features 260 .. 8 blocks
    rid = 1 - np.abs(cfbm(wx, wz, 420, 6, 74))
    rid = rid * rid * 2 - 0.7                                         # sharp crests, wide valleys
    return amp * ((1 - ridge) * roll * 1.6 + ridge * rid)

def fine(xs, zs):
    """height + biome on any world-coordinate grid (xs, zs 1D) -> arrays [x, z]; bilinear base + full-res relief"""
    fx = np.clip((xs + HALF) / PX - 0.5, 0, N - 1.001); fz = np.clip((zs + HALF) / PX - 0.5, 0, N - 1.001)
    ix = np.floor(fx).astype(int); iz = np.floor(fz).astype(int)
    ax = (fx - ix)[:, None]; az = (fz - iz)[None, :]
    def bl(a):
        a = a.T
        return a[ix][:, iz] * (1 - ax) * (1 - az) + a[ix + 1][:, iz] * ax * (1 - az) + a[ix][:, iz + 1] * (1 - ax) * az + a[ix + 1][:, iz + 1] * ax * az
    X, Z = np.meshgrid(xs, zs, indexing="ij")
    hb, fd, er, mz = bl(G["hb"]), bl(G["fade"]), bl(G["ero"]), bl(G["maze"])
    h0 = hb + relief(X, Z, fd, er, mz)
    h = h0 + detail(X, Z, bl(G["damp"]), bl(G["dridge"]))
    h = np.where(h0 >= SEA + 1, np.maximum(h, SEA + 1), h)          # detail never digs dry pits below sea level
    # organic biome borders: look the biome up at a slightly warped position
    wfx = np.clip(fx[:, None] + 1.4 * cfbm(X, Z, 70, 3, 61), 0, N - 1); wfz = np.clip(fz[None, :] + 1.4 * cfbm(X, Z, 70, 3, 62), 0, N - 1)
    bio = G["bio"].T[np.round(wfx).astype(int), np.round(wfz).astype(int)]
    return h.astype(np.float32), bio

G = {}             # base fields kept for fine (1:4, 1:1) sampling

# ---------------------------------------------------------------- terrain
def build():
    t0 = time.time()
    c = (np.arange(N) + 0.5) * PX - HALF
    X, Z = np.meshgrid(c, c)                         # [z, x]
    wx = X + 1100 * fbm(240, 4, 1); wz = Z + 1100 * fbm(240, 4, 2)
    regs = SPEC["regions"]
    dmin = np.full((N, N), 1e9, np.float32); arg = np.zeros((N, N), np.int16)
    for i, r in enumerate(regs):
        d = np.hypot(wx - r["x"], wz - r["z"]) / r["r"]
        m = d < dmin; dmin[m] = d[m]; arg[m] = i
    nroll = fbm(64, 5, 3)                             # -1..1
    nridge = (1 - np.abs(fbm(90, 5, 4))) ** 2.2       # 0..1 ridges
    ndune = np.abs(np.sin((X * 0.8 + Z * 0.6) / 70 + 3 * fbm(40, 3, 5)))
    nmesa = fbm(48, 4, 6)
    tau = 0.10
    wsum = np.zeros((N, N), np.float32); hl = np.zeros((N, N), np.float32); oc = np.zeros((N, N), np.float32)
    mesa_w = np.zeros((N, N), np.float32); ero_w = np.zeros((N, N), np.float32); mz_w = np.zeros((N, N), np.float32)
    dam = np.zeros((N, N), np.float32); drg = np.zeros((N, N), np.float32)
    for i, r in enumerate(regs):
        d = np.hypot(wx - r["x"], wz - r["z"]) / r["r"]
        wgt = np.exp(-(d - dmin) / tau)
        col, base, amp, style = B[r["biome"]]
        if style == "ridge":
            n = nridge * 1.0 + 0.15 * nroll
        elif style == "mesa":
            n = nmesa
        elif style == "dune":
            n = ndune * 0.6 + 0.4 * nroll
        else:
            n = nroll
        hl += wgt * (base + amp * n); wsum += wgt
        da, dr = DETAIL.get(r["biome"], (0, 0))
        dam += wgt * da; drg += wgt * dr
        if r["biome"] in OCEANS:
            oc += wgt
        if r["biome"] in MESA:
            mesa_w += wgt
        if r["biome"] == "eroded_badlands":
            ero_w += wgt
        if r.get("maze"):
            mz_w += wgt
    dam /= wsum; drg /= wsum
    hl /= wsum; oc /= wsum; mesa_w /= wsum; ero_w /= wsum; mz_w /= wsum
    mz_w = smooth(0.25, 0.75, mz_w)
    # world-border sea
    edge = HALF - np.maximum(np.abs(X), np.abs(Z)) + 700 * fbm(120, 4, 7)
    oc = np.maximum(oc, smooth(1900, 700, edge))
    coast = 900 * fbm(60, 4, 8) / 3000
    ocv = smooth(0.38, 0.62, oc + coast)
    depth = 63 - 10 - 26 * smooth(0.5, 1.0, oc)
    h = hl * (1 - ocv) + depth * ocv
    # lakes
    for lk in SPEC.get("lakes", []):
        d = np.hypot(wx - lk["x"], wz - lk["z"]) / lk["r"]
        h = np.where(d < 1.6, np.minimum(h, 56 + (h - 56) * smooth(0.8, 1.6, d)), h)
    # rivers
    rx = X + 260 * fbm(50, 4, 9); rz = Z + 260 * fbm(50, 4, 10)
    rdist = np.full((N, N), 1e9, np.float32); rwid = np.full((N, N), 20, np.float32)
    for rv in SPEC["rivers"]:
        P = np.array(rv["path"], float); L = len(P) - 1
        for k in range(L):
            a, b = P[k], P[k + 1]; ab = b - a; ll = (ab ** 2).sum()
            t = np.clip(((rx - a[0]) * ab[0] + (rz - a[1]) * ab[1]) / ll, 0, 1)
            d = np.hypot(rx - a[0] - t * ab[0], rz - a[1] - t * ab[1])
            wdt = rv.get("w0", 16) + (rv.get("w1", 60) - rv.get("w0", 16)) * (k + t) / L
            m = d < rdist; rdist[m] = d[m]; rwid[m] = wdt[m]
    bank = 300
    h = np.where(rdist < rwid + bank, np.minimum(h, 64 + (h - 64) * smooth(0, 1, (rdist - rwid) / bank)), h)
    river = rdist < rwid
    h = np.where(river, np.minimum(h, 56), h)
    # deep, stepped ocean floor: shelf near the coast, then ~14-block steps down to deepslate level (y ~ -8)
    sea = (ocv > 0.5) & (h < SEA)
    landf = (~sea).astype(np.float32)
    near = 0.3 * box_blur(landf, 12) + 0.35 * box_blur(landf, 50) + 0.35 * box_blur(landf, 140)
    t_open = np.clip(1 - 2.2 * near, 0, 1)
    q = t_open * 5.0
    floor_y = 58 - 13.5 * (np.floor(q) + smooth(0.72, 1.0, q - np.floor(q))) + 2.5 * fbm(30, 3, 40)
    h = np.where(sea, np.minimum(h, floor_y), h)
    G["ocean_t"] = t_open
    # town pads: flat ground out to flat_radius (slums edge + 300), then the plateaus may rise
    tmask = np.zeros((N, N), bool); tw = np.ones((N, N), np.float32)
    for t in SPEC["towns"]:
        s2 = t["size"] / 2
        rd = np.hypot(X - t["x"], Z - t["z"])
        fr = t.get("flat_radius", 552)
        h = h + (t["ground_y"] - h) * (1 - smooth(fr, fr + 220, rd))
        tw = np.minimum(tw, smooth(fr + 60, fr + 400, rd))
        tmask |= (np.abs(X - t["x"]) <= s2) & (np.abs(Z - t["z"]) <= s2)
    # badlands relief (plateaus, hoodoo spires) faded out at coasts and rivers
    fade = mesa_w * smooth(64, 69, h) * smooth(0, 1, (rdist - rwid) / 260)
    # where the fine detail may act: land well above sea, away from rivers/lakes, towns, spawn, maze and badlands
    spawn_d = np.hypot(X - SPEC["spawn"]["x"], Z - SPEC["spawn"]["z"])
    dwt = smooth(SEA + 1, SEA + 9, h) * smooth(0.15, 1.0, (rdist - rwid) / bank) * tw * smooth(40, 200, spawn_d) \
          * (1 - smooth(0.05, 0.4, mz_w)) * (1 - smooth(0.2, 0.6, mesa_w)) * (1 - ocv)
    G.update(hb=h.copy(), fade=fade, ero=ero_w, maze=mz_w, damp=(dam * dwt).astype(np.float32), dridge=drg)
    h = h + relief(X, Z, fade, ero_w, mz_w)
    sinkm = np.zeros((N, N), bool)
    for t in [SPEC["maze"]]:
        if t.get("sinkhole"):
            sk = t["sinkhole"]
            sinkm |= np.hypot(X - t["x"] - sk["dx"], Z - t["z"] - sk["dz"]) < sk["r"] * 1.3
    # biomes
    bio = np.array([BI[r["biome"]] for r in regs], np.int16)[arg]
    land = (h >= SEA - 0.5) | sinkm
    isoc = np.isin(bio, [BI[o] for o in OCEANS])
    bio = np.where(~land & ~isoc, BI["ocean"], bio)
    bio = np.where(~land & (h < 36) & (bio == BI["ocean"]), BI["deep_ocean"], bio)
    bio = np.where(land & isoc, BI["beach"], bio)
    shore = land & (h < SEA + 3) & (ocv > 0.15)
    nob = np.isin(bio, [BI[n] for n in ("swamp", "mangrove_swamp", "badlands", "eroded_badlands", "wooded_badlands")])
    snowy = np.isin(bio, [BI[n] for n in ("snowy_plains", "snowy_taiga", "ice_spikes", "frozen_peaks", "jagged_peaks")])
    bio = np.where(shore & ~nob, np.where(snowy, BI["snowy_beach"], BI["beach"]), bio)
    bio = np.where(river & ~tmask, BI["river"], bio)
    for lk in SPEC.get("lakes", []):
        pass
    bio = np.where(~land & (bio != BI["river"]) & ~isoc & (ocv < 0.3), BI["river"], bio)   # inland lakes
    h = np.clip(h, -60, 300)
    G["bio"] = bio
    print(f"terrain {time.time() - t0:.0f}s")
    return X, Z, h.astype(np.float32), bio, arg

# ---------------------------------------------------------------- 2D map
def font(sz, bold=False):
    return ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans%s.ttf" % ("-Bold" if bold else ""), sz)

def map2d(X, Z, h, bio, arg):
    cols = np.array([B[n][0] for n in NAMES], np.float32)
    rgb = cols[bio]
    gz, gx = np.gradient(h)
    nx, nz, ny = -gx / PX * 3, -gz / PX * 3, np.ones_like(h)
    ln = np.sqrt(nx ** 2 + ny ** 2 + nz ** 2)
    L = np.array([-0.6, 0.65, -0.45]); L /= np.linalg.norm(L)
    shade = (nx * L[0] + ny * L[1] + nz * L[2]) / ln
    shade = 0.55 + 0.6 * shade
    water = (h < SEA - 0.5) & ~np.isin(bio, [BI[n] for n in MESA])
    rgb = rgb * np.where(water, 0.75 + 0.35 * shade, shade)[..., None]
    dep = np.clip((SEA - h) / 72, 0, 1)
    rgb = np.where(water[..., None], rgb * (1.1 - 0.65 * dep[..., None]), rgb)
    # snow caps
    cap = smooth(165, 200, h)[..., None] * (~water & ~np.isin(bio, [BI[n] for n in MESA]))[..., None]
    rgb = rgb * (1 - cap) + np.array([245, 248, 252]) * shade[..., None] * cap
    img = Image.fromarray(np.clip(rgb, 0, 255).astype(np.uint8))
    M = 2000; PAD = 70; LEG = 760
    W, H = M + PAD * 2 + LEG, M + PAD * 2 + 40
    can = Image.new("RGB", (W, H), (24, 22, 26)); can.paste(img, (PAD, PAD + 40))
    dr = ImageDraw.Draw(can, "RGBA")
    def P(x, z):
        return PAD + (x + HALF) / PX, PAD + 40 + (z + HALF) / PX
    # grid
    for g in range(-HALF, HALF + 1, 1000):
        a = 120 if g % 5000 == 0 else 45
        x0, y0 = P(g, -HALF); x1, y1 = P(g, HALF); dr.line((x0, y0, x1, y1), fill=(255, 255, 255, a), width=2 if g % 5000 == 0 else 1)
        x0, y0 = P(-HALF, g); x1, y1 = P(HALF, g); dr.line((x0, y0, x1, y1), fill=(255, 255, 255, a), width=2 if g % 5000 == 0 else 1)
    fs = font(18); fl = font(22, True)
    for g in range(-HALF, HALF + 1, 2500):
        x, _ = P(g, -HALF); dr.text((x, PAD + 40 - 26), f"{g}", fill=(220, 220, 220), font=fs, anchor="mm")
        dr.text((x, PAD + 40 + M + 16), f"{g}", fill=(220, 220, 220), font=fs, anchor="mm")
        _, y = P(-HALF, g); dr.text((PAD - 8, y), f"{g}", fill=(220, 220, 220), font=fs, anchor="rm")
    dr.text((PAD + M / 2, PAD + 40 + M + 40), "x (east) ->", fill=(200, 200, 200), font=fs, anchor="mm")
    # rivers names
    # region labels at the centroid of each region's cells
    regs = SPEC["regions"]
    for i, r in enumerate(regs):
        m = arg == i
        if m.sum() < 50:
            continue
        zz, xx = np.nonzero(m[::4, ::4])
        cx, cz = xx.mean() * 4 * PX - HALF, zz.mean() * 4 * PX - HALF
        if not m[int((cz + HALF) / PX), int((cx + HALF) / PX)]:
            cx, cz = r["x"], r["z"]
        for t in SPEC["towns"]:
            if abs(cx - t["x"]) < 900 and abs(cz - t["z"]) < 900:
                cx, cz = t["x"] + 300, t["z"] + 1300
        x, y = P(cx, cz)
        lab = str(i + 1)
        dr.ellipse((x - 17, y - 17, x + 17, y + 17), fill=(15, 12, 10, 200), outline=(255, 236, 205, 255), width=2)
        dr.text((x, y), lab, fill=(255, 236, 205), font=font(17, True), anchor="mm")
    for rv in SPEC["rivers"]:
        a = rv["path"][len(rv["path"]) // 2]
        x, y = P(a[0], a[1]); dr.text((x + 14, y), rv["name"], fill=(200, 225, 255), font=font(16, True), anchor="lm", stroke_width=3, stroke_fill=(20, 30, 60))
    for lk in SPEC.get("lakes", []):
        x, y = P(lk["x"], lk["z"]); dr.text((x, y), lk["name"], fill=(200, 225, 255), font=font(16, True), anchor="mm", stroke_width=3, stroke_fill=(20, 30, 60))
    # towns + spawn
    for t in SPEC["towns"]:
        s2 = t["size"] / 2
        x0, y0 = P(t["x"] - s2, t["z"] - s2); x1, y1 = P(t["x"] + s2, t["z"] + s2)
        dr.rectangle((x0, y0, x1, y1), outline=(255, 230, 80, 255), width=3)
        dr.text((x1 + 10, y0 - 4), t["name"], fill=(255, 236, 140), font=fl, stroke_width=4, stroke_fill=(20, 15, 10))
        sx, sz = t["x"] + t["gate"][0], t["z"] + t["gate"][1]
    sx, sz = SPEC["spawn"]["x"], SPEC["spawn"]["z"]
    x, y = P(sx, sz)
    star = [(x + 16 * math.cos(math.pi / 2 + k * math.pi / 5) * (1 if k % 2 == 0 else 0.45),
             y - 16 * math.sin(math.pi / 2 + k * math.pi / 5) * (1 if k % 2 == 0 else 0.45)) for k in range(10)]
    dr.polygon(star, fill=(255, 220, 60), outline=(20, 15, 10))
    dr.text((x + 20, y + 4), "Spawn", fill=(255, 236, 140), font=font(18, True), stroke_width=3, stroke_fill=(20, 15, 10), anchor="lt")
    # compass
    cx, cy = PAD + M - 60, PAD + 40 + 70
    dr.polygon([(cx, cy - 40), (cx - 14, cy), (cx + 14, cy)], fill=(230, 60, 50))
    dr.polygon([(cx, cy + 40), (cx - 14, cy), (cx + 14, cy)], fill=(230, 230, 230))
    dr.text((cx, cy - 56), "N", fill=(255, 255, 255), font=font(22, True), anchor="mm")
    # title
    dr.text((PAD, 22), SPEC["title"], fill=(255, 236, 205), font=font(34, True))
    dr.text((PAD + 520, 34), f"{SPEC['size']} x {SPEC['size']} blocks  -  1 px = {PX} blocks  -  grid = 1000 blocks", fill=(200, 190, 180), font=fs)
    # legend
    lx = PAD * 2 + M + 10; ly = PAD + 40
    dr.text((lx, ly), "Regions (edit by number)", fill=(255, 236, 205), font=font(24, True)); ly += 40
    cols = np.array([B[n][0] for n in NAMES])
    for i, r in enumerate(regs):
        c = tuple(int(v) for v in cols[BI[r["biome"]]])
        dr.rounded_rectangle((lx, ly, lx + 26, ly + 22), 4, fill=c, outline=(0, 0, 0))
        dr.text((lx + 36, ly + 11), f"{i + 1:>2}  {r['name']}", fill=(235, 230, 225), font=font(17, True), anchor="lm")
        dr.text((lx + 330, ly + 11), r["biome"], fill=(170, 165, 160), font=font(16), anchor="lm")
        dr.text((lx + 560, ly + 11), f"({r['x']}, {r['z']})", fill=(140, 135, 130), font=font(15), anchor="lm")
        ly += 29
    ly += 14
    dr.text((lx, ly), "Also: rivers (blue), beaches, deep ocean, snow caps above y~170.", fill=(180, 175, 170), font=font(16)); ly += 26
    dr.text((lx, ly), "Gold box = Canyon Cliff City (600 x 600). Star = world spawn (0, 0).", fill=(180, 175, 170), font=font(16)); ly += 34
    # town inset
    ov = os.path.join("/home/user/mesa-town/out/v2/overview_v2.png")
    if os.path.exists(ov):
        im = Image.open(ov).convert("RGB")
        sz = min(LEG - 60, H - ly - 80)
        im = im.resize((sz, sz), Image.LANCZOS)
        dr.text((lx, ly), "Inset: Canyon Cliff City (top view)", fill=(255, 236, 205), font=font(20, True)); ly += 30
        can.paste(im, (int(lx), int(ly)))
    # scale bar
    x0, y0 = P(-HALF + 300, HALF - 300)
    dr.rectangle((x0, y0 - 10, x0 + 200, y0), fill=(255, 255, 255, 220))
    dr.text((x0 + 100, y0 - 24), "2000 blocks", fill=(255, 255, 255), font=fs, anchor="mm", stroke_width=3, stroke_fill=(0, 0, 0))
    can.save(os.path.join(OUT, "map_2d.png"))
    print("map_2d.png")

# ---------------------------------------------------------------- 3D
sys.path[:0] = ["/home/user/mesa-town", "/home/user/mesa-town/v2"]

def _colours():
    import render as Rn
    Rn.EXTRA[:0] = [("snow_block", (242, 246, 252)), ("podzol", (96, 70, 36)), ("mycelium", (120, 104, 116)),
                    ("x_grass_", None), ("powder_snow", (230, 236, 245)), ("blue_ice", (120, 170, 235)),
                    ("cherry_leaves", (236, 168, 200)), ("spruce_leaves", (46, 86, 60)), ("birch_leaves", (112, 156, 64)),
                    ("dark_oak_leaves", (40, 78, 28)), ("mangrove_leaves", (60, 110, 40)), ("oak_leaves", (66, 124, 42)),
                    ("deepslate", (78, 78, 84)), ("clay", (160, 166, 178))]
    Rn.EXTRA[:] = [e for e in Rn.EXTRA if e[1] is not None]
    GR = {"plains": (124, 172, 76), "forest": (92, 142, 58), "birch_forest": (112, 160, 72), "dark_forest": (66, 108, 44),
          "jungle": (70, 158, 42), "savanna": (176, 170, 92), "meadow": (112, 182, 84), "cherry_grove": (124, 182, 90),
          "swamp": (96, 112, 64), "mangrove_swamp": (84, 106, 60), "taiga": (100, 140, 84), "windswept_hills": (110, 146, 96),
          "wooded_badlands": (150, 140, 80), "mushroom_fields": (120, 104, 116)}
    for k, v in GR.items():
        Rn.EXTRA.insert(0, ("x_grass_" + k, v))
    return Rn

SURF = {"snowy_plains": "snow_block", "snowy_taiga": "snow_block", "ice_spikes": "snow_block", "frozen_peaks": "snow_block",
        "jagged_peaks": "snow_block", "snowy_beach": "snow_block", "desert": "sand", "beach": "sand", "badlands": "red_sand",
        "eroded_badlands": "red_sand", "taiga": "podzol", "mushroom_fields": "mycelium"}
TREES = {"forest": ("oak_leaves", 0.35), "birch_forest": ("birch_leaves", 0.35), "dark_forest": ("dark_oak_leaves", 0.7),
         "taiga": ("spruce_leaves", 0.45), "snowy_taiga": ("spruce_leaves", 0.3), "jungle": ("jungle_leaves", 0.7),
         "cherry_grove": ("cherry_leaves", 0.35), "savanna": ("acacia_leaves", 0.06), "swamp": ("oak_leaves", 0.15),
         "mangrove_swamp": ("mangrove_leaves", 0.45), "wooded_badlands": ("oak_leaves", 0.12), "plains": ("oak_leaves", 0.02),
         "meadow": ("oak_leaves", 0.02), "windswept_hills": ("spruce_leaves", 0.06)}
BANDS = ["terracotta", "orange_terracotta", "terracotta", "yellow_terracotta", "terracotta", "brown_terracotta", "red_terracotta",
         "terracotta", "white_terracotta", "light_gray_terracotta", "orange_terracotta", "terracotta", "red_terracotta"]

def surface_name(b, y):
    if b in SURF:
        return SURF[b]
    if b == "wooded_badlands":
        return "coarse_dirt"
    if b in ("river", "ocean", "deep_ocean", "warm_ocean"):
        return "sand" if b == "warm_ocean" else "gravel"
    return "x_grass_" + b

def voxel_world(h, bio, step, vscale, y0, ymax_v, rng, water_on=True):
    """h, bio grids [x, z] -> mc.World of columns. voxel y = (world y - y0) / vscale"""
    from mc import World
    GX, GZ = h.shape
    w = World(GX, GZ, 0, ymax_v)
    top = np.clip(np.round((h - y0) / vscale).astype(np.int32), 1, ymax_v - 4)
    sea_v = int(round((SEA - y0) / vscale))
    I = w.id
    stone, deep, water = np.uint16(I("stone")), np.uint16(I("deepslate")), np.uint16(I("water"))
    band_ids = np.array([I(b) for b in BANDS], np.uint16)
    wy = np.arange(w.H) * vscale + y0                      # world y of each voxel layer
    yy = np.arange(w.H)[None, :, None]
    t3 = top[:, None, :]
    below = yy < t3
    v = np.where(below, np.where((wy < 0)[None, :, None], deep, stone), np.uint16(0))
    mesa = np.isin(bio, [BI[n] for n in MESA])
    bandcol = band_ids[((wy // 4).astype(int)) % len(BANDS)][None, :, None]
    v = np.where(below & mesa[:, None, :] & (wy > 40)[None, :, None], bandcol, v)
    del below
    surf = np.zeros(h.shape, np.uint16)
    for k, n in enumerate(NAMES):
        m = bio == k
        if m.any():
            surf[m] = I(surface_name(n, 0))
    oc = np.isin(bio, [BI[n] for n in OCEANS]) | (h < SEA - 1)
    deepf = oc & (h < 20)
    surf[oc & ~np.isin(bio, [BI["warm_ocean"]])] = I("gravel")
    surf[oc & (h < 45) & (h >= 20)] = I("clay")
    surf[deepf] = I("deepslate")
    snowcap = (h > 172 + 8 * rng.random(h.shape)) & ~mesa
    surf[snowcap] = I("snow_block")
    xi, zi = np.nonzero(np.ones(h.shape, bool))
    tt = top[xi, zi]
    v[xi, tt, zi] = surf[xi, zi]
    keep = mesa[xi, zi]
    v[xi[~keep], tt[~keep] - 1, zi[~keep]] = surf[xi[~keep], zi[~keep]]
    if water_on:
        v = np.where((yy > t3) & (yy <= sea_v) & ~mesa[:, None, :], water, v)
    for n, (leaf, dens) in TREES.items():
        m = (bio == BI[n]) & (rng.random(h.shape) < dens / (1 if step >= 8 else 6)) & (top >= sea_v) & ~snowcap
        xs, zs = np.nonzero(m)
        v[xs, np.minimum(top[xs, zs] + 1, w.H - 1), zs] = I(leaf)
    w.v = v
    return w, top

_CITY = []
def _city():
    if not _CITY:
        try:
            import pipeline
            c, i, r = pipeline.build_all()
            flatten_wild(c, i)
            _CITY.append(c.w)
        except Exception as e:
            print("city build failed:", e); _CITY.append(None)
    return _CITY[0]

NONTERR = {}
def flatten_wild(c, info):
    """world version of the city: remove the rock towers (wild ridges) past the slums so the city blends into
    the flat ring; keep one low knoll over the smugglers' cave"""
    w = c.w; N = c.N; C = c.C
    X, Z = np.meshgrid(np.arange(N), np.arange(N), indexing="ij")
    R = np.hypot(X - C, Z - C)
    cx, _, cz = info["cave"]["centre"]
    d = np.hypot(X - cx, Z - cz)
    keep_h = np.clip(np.floor(10 - 0.55 * d), 0, None).astype(int)      # dome: 10 high at the cave, gone by d~18
    col = (R > c.RS + 8) & (c.H >= 8)
    ly = lambda y: y - w.ymin
    air = w.id("air"); top = w.id("red_sand")
    terrain = {w.id(n) for n in c.BANDS + ["red_sand", "grass_block[snowy=false]", "coarse_dirt", "red_sandstone"]}
    tmask = np.zeros(len(w.pal) + 64, bool); tmask[list(terrain)] = True
    removed = 0
    for y in range(1, w.ymax):
        lay = w.v[:, ly(y), :]
        kill = col & (y > keep_h) & (lay != air)
        removed += int(kill.sum())
        other = kill & ~tmask[lay]
        if other.any():
            for v in np.unique(lay[other]):
                NONTERR[w.pal[v]] = NONTERR.get(w.pal[v], 0) + int((lay[other] == v).sum())
        lay[kill] = air
    # bare ridge columns get a red-sand top; dome columns keep their banded rock
    g = col & (keep_h == 0)
    w.v[:, ly(0), :][g & tmask[w.v[:, ly(0), :]]] = top
    # dangling bits on the knoll edge (hanging roots with nothing above)
    hr = w.id("hanging_roots[waterlogged=false]")
    for y in range(1, 12):
        m = (w.v[:, ly(y), :] == hr) & (w.v[:, ly(y + 1), :] == air)
        w.v[:, ly(y), :][m] = air
    print("  non-terrain removed:", sorted(NONTERR.items(), key=lambda kv: -kv[1])[:15])
    print(f"flatten_wild: removed {removed} blocks of wild ridge, knoll kept at cave ({cx},{cz})")

def stamp_city(w, t, X0, Z0, step, vscale, y0):
    """paste the real city into a voxel world whose voxel (0,0) is world (X0, Z0); 3D down-sampling if step > 1"""
    import showcase as S
    cw = _city()
    if cw is None:
        return
    occ_t = S._tables(cw)[0]
    gy = t["ground_y"]
    V = cw.v
    if step > 1 or vscale > 1:
        hy = int(math.ceil(cw.H / vscale) * vscale)
        V = np.pad(V, ((0, 0), (0, hy - cw.H), (0, 0)))
        n = cw.W // step
        c = V.reshape(n, step, hy // vscale, vscale, n, step).transpose(0, 2, 4, 3, 1, 5).reshape(n, hy // vscale, n, -1)
        ok = occ_t[c]
        first = np.argmax(ok[..., ::-1], axis=-1)              # prefer the upper sub-voxel
        val = np.take_along_axis(c[..., ::-1], first[..., None], -1)[..., 0]
        V = np.where(ok.any(-1), val, 0).astype(np.uint16)
    remap = np.array([w.id(nm) for nm in cw.pal], np.uint16)
    sub = remap[V]
    x0 = int(round((t["x"] - t["size"] / 2 - X0) / step)); z0 = int(round((t["z"] - t["size"] / 2 - Z0) / step))
    dy = int(round((gy + cw.ymin - y0) / vscale))
    hh = min(sub.shape[1], w.H - dy)
    w.v[x0:x0 + sub.shape[0], dy:dy + hh, z0:z0 + sub.shape[2]] = sub[:, :hh]
    w.v[x0:x0 + sub.shape[0], :dy, z0:z0 + sub.shape[2]] = w.id("stone")

def world3d(h, bio):
    _colours()
    import showcase as S
    step = 25; vscale = 6; y0 = -16
    idx = (np.arange(0, SPEC["size"], step) / PX).astype(int)
    hs = h[np.ix_(idx, idx)].T.copy(); bs = bio[np.ix_(idx, idx)].T.copy()
    marks = []
    for drained in (False, True):
        rng = np.random.default_rng(5)
        w, top = voxel_world(hs, bs, step, vscale, y0, 60, rng, water_on=not drained)
        for t in SPEC["towns"]:
            stamp_city(w, t, -HALF, -HALF, step, vscale, y0)
        if not marks:
            for t in SPEC["towns"]:
                marks.append(((t["x"] + HALF) / step, (t["ground_y"] + 60 - y0) / vscale, (t["z"] + HALF) / step, t["name"]))
            sp = SPEC["spawn"]; xi, zi = int((sp["x"] + HALF) / step), int((sp["z"] + HALF) / step)
            marks.append((xi, top[xi, zi] + 1, zi, "SPAWN (0, 0)"))
            for i, r in enumerate(SPEC["regions"]):
                if r.get("pin"):
                    xi = int(np.clip((r["x"] + HALF) / step, 0, top.shape[0] - 1)); zi = int(np.clip((r["z"] + HALF) / step, 0, top.shape[1] - 1))
                    marks.append((xi, top[xi, zi] + 1, zi, f"{i + 1} {r['name']}"))
        W2 = top.shape[0] - 1
        if not drained:
            S.render(w, os.path.join(OUT, "world_3d.png"), 0, 0, W2, W2, az=30, el=38, width=2000, height=1300, ss=1.5,
                     title=SPEC["title"] + " - 3D overview", sub="20,000 x 20,000 blocks, seen from the south-east (heights x4 for readability)",
                     haze=0.18, marks=marks)
            S.render(w, os.path.join(OUT, "world_3d_nw.png"), 0, 0, W2, W2, az=210, el=38, width=2000, height=1300, ss=1.5,
                     title=SPEC["title"] + " - from the north-west", sub="snowy north and peaks in front, the badlands and Canyon Cliff City far side",
                     haze=0.18, marks=marks)
        else:
            S.render(w, os.path.join(OUT, "world_3d_drained.png"), 0, 0, W2, W2, az=30, el=34, width=2000, height=1300, ss=1.5,
                     title=SPEC["title"] + " - oceans drained", sub="stepped sea floor: shelf at y~55, then ~14-block steps down to deepslate (y~-8)  (heights x4)",
                     haze=0.14, marks=marks)

def mesa_bbox(margin=250):
    bio = G["bio"]
    m = np.isin(bio, [BI[n] for n in MESA])
    zz, xx = np.nonzero(m)
    x0, x1 = xx.min() * PX - HALF - margin, (xx.max() + 1) * PX - HALF + margin
    z0, z1 = zz.min() * PX - HALF - margin, (zz.max() + 1) * PX - HALF + margin
    return max(x0, -HALF), max(z0, -HALF), min(x1, HALF), min(z1, HALF)

def mesa3d():
    _colours()
    import showcase as S
    step, vscale, y0 = 4, 2, -16
    x0, z0, x1, z1 = mesa_bbox()
    xs = np.arange(x0, x1, step) + step / 2; zs = np.arange(z0, z1, step) + step / 2
    hh, bb = fine(xs, zs)
    rng = np.random.default_rng(3)
    w, top = voxel_world(hh, bb, step, vscale, y0, int((230 - y0) / vscale), rng)
    t = SPEC["towns"][0]
    stamp_city(w, t, x0, z0, step, vscale, y0)
    def V(x, y, z):
        return ((x - x0) / step, (y - y0) / vscale, (z - z0) / step)
    marks = [V(t["x"] - 250, t["ground_y"] + 95, t["z"] - 250) + (t["name"],),
             V(t["x"] + t["gate"][0], t["ground_y"] + 2, t["z"] + t["gate"][1]) + ("Main gate",)]
    fr = t.get("flat_radius", 552)
    marks.append(V(t["x"] + fr * 0.72, t["ground_y"] + 2, t["z"] - fr * 0.72) + (f"flat ring ({fr - t['size'] // 2 + 48} blocks past the slums)",))
    for i, r in enumerate(SPEC["regions"]):
        if r["biome"] in MESA:
            xi = int(np.clip((r["x"] - x0) / step, 0, top.shape[0] - 1)); zi = int(np.clip((r["z"] - z0) / step, 0, top.shape[1] - 1))
            if r.get("town"):
                xi = int(np.clip((r["x"] + 1500 - x0) / step, 0, top.shape[0] - 1)); zi = int(np.clip((r["z"] + 1300 - z0) / step, 0, top.shape[1] - 1))
            marks.append((xi, top[xi, zi] + 1, zi, f"{i + 1} {r['name']}"))
    sub = f"the whole mesa biome, {int(x1 - x0)} x {int(z1 - z0)} blocks; 1 voxel = 4 blocks wide, 2 high (heights x2)"
    for nm, az in (("mesa_3d.png", 28), ("mesa_3d_west.png", 300)):
        S.render(w, os.path.join(OUT, nm), 0, 0, top.shape[0] - 1, top.shape[1] - 1, az=az, el=32, width=2200, height=1400, ss=1.5,
                 title="Mesa biome" + (" - from the south-east" if az == 28 else " - from the west"), sub=sub, haze=0.16, marks=marks)

def town3d():
    _colours()
    import showcase as S
    t = SPEC["towns"][0]
    R = 900
    gy = t["ground_y"]; y0 = gy - 40
    xs = np.arange(t["x"] - R, t["x"] + R) + 0.5; zs = np.arange(t["z"] - R, t["z"] + R) + 0.5
    hh, bb = fine(xs, zs)
    rng = np.random.default_rng(9)
    w, top = voxel_world(hh, bb, 1, 1, y0, 175, rng)
    stamp_city(w, t, t["x"] - R, t["z"] - R, 1, 1, y0)
    gx, gz = t["gate"]
    fr = t.get("flat_radius", 552)
    marks = [(R + gx, gy + 4 - y0, R + gz, "Main gate (city entrance)"),
             (int(R + fr * 0.70), gy + 2 - y0, int(R - fr * 0.70), "edge of the flat ring")]
    S.render(w, os.path.join(OUT, "town_3d.png"), 0, 0, 2 * R - 1, 2 * R - 1, az=32, el=30, width=2200, height=1400, ss=1.5,
             title="Canyon Cliff City - flat ring + mesa plateaus",
             sub=f"real build, 1:1 blocks; flat ground (+-3) to {fr} blocks from the centre = 300 past the slums, plateaus beyond", marks=marks)

def ocean_profile(h):
    """side cut through the west coast and the south coast, true block heights"""
    W, H = 2200, 900
    im = Image.new("RGB", (W, H), (24, 22, 26)); dr = ImageDraw.Draw(im)
    dr.text((40, 20), "Ocean floor profiles (side cuts, true heights)", fill=(255, 236, 205), font=font(30, True))
    cuts = [("West coast: z = 0, x -10000 -> -5000", "z", 0, -10000, -5000),
            ("South coast: x = 0, z 10000 -> 6000", "x", 0, 10000, 6000)]
    ytop, ybot = 140, -64
    for k, (lab, ax, fixed, a, b) in enumerate(cuts):
        y_off = 90 + k * 400; ph = 330; x_off = 120; pw = W - 180
        def PY(y):
            return y_off + (ytop - y) / (ytop - ybot) * ph
        n = abs(b - a) // PX
        pts = np.linspace(a, b, n)
        ii = ((pts + HALF) / PX).astype(int).clip(0, N - 1); jj = int((fixed + HALF) / PX)
        prof = h[jj, ii] if ax == "z" else h[ii, jj]
        dr.text((x_off, y_off - 34), lab, fill=(230, 225, 215), font=font(20, True))
        for i in range(n):
            x = x_off + i / n * pw; x2 = x_off + (i + 1) / n * pw + 1
            gy_ = prof[i]
            def rc(ya, yb, col):
                if ya > yb:
                    dr.rectangle((x, PY(ya), x2, PY(yb)), fill=col)
            rc(SEA, gy_, (52, 98, 190))
            rc(gy_, 0, (120, 118, 112))
            rc(min(gy_, 0), ybot + 2, (70, 70, 78))
            dr.rectangle((x, PY(gy_), x2, PY(gy_) + 3), fill=(200, 190, 150) if gy_ < SEA else (110, 160, 70))
            dr.rectangle((x, PY(ybot + 2), x2, PY(ybot)), fill=(30, 30, 30))
        for yl in (120, 63, 0, -32, -64):
            dr.line((x_off - 8, PY(yl), x_off + pw, PY(yl)), fill=(255, 255, 255) if yl in (63, 0) else (110, 110, 110), width=1)
            dr.text((x_off - 14, PY(yl)), f"y {yl}", fill=(220, 220, 220), font=font(16), anchor="rm")
        dr.text((x_off + pw - 10, PY(63) - 4), "sea level 63", fill=(200, 225, 255), font=font(16, True), anchor="rb")
        dr.text((x_off + pw - 10, PY(0) + 4), "deepslate starts (y 0)", fill=(220, 220, 220), font=font(16, True), anchor="rt")
        dr.text((x_off, y_off + ph + 8), f"{a}", fill=(200, 200, 200), font=font(15))
        dr.text((x_off + pw, y_off + ph + 8), f"{b}", fill=(200, 200, 200), font=font(15), anchor="ra")
    im.save(os.path.join(OUT, "ocean_profile.png")); print("ocean_profile.png")

def maze_plan(step=2):
    """top-down plan of the spire maze, `step` blocks per pixel"""
    t = SPEC["maze"]; rm = SPEC["maze"]["rmax"] + 250
    x0, x1 = max(-HALF, t["x"] - rm), min(HALF, t["x"] + rm); z0, z1 = max(-HALF, t["z"] - rm), min(HALF, t["z"] + rm)
    xs = np.arange(x0, x1, step) + step / 2; zs = np.arange(z0, z1, step) + step / 2
    img = np.zeros((len(zs), len(xs), 3), np.float32)
    cols = np.array([B[n][0] for n in NAMES], np.float32)
    mesa_ids = [BI[n] for n in MESA]
    for a in range(0, len(xs), 400):
        hh, bb = fine(xs[a:a + 400], zs)                      # [x, z]
        hh, bb = hh.T, bb.T                                    # [z, x]
        base = cols[bb] * 0.55
        ground = t["ground_y"]
        rel = hh - ground
        m = np.isin(bb, mesa_ids)
        floor = np.array([214, 140, 80], np.float32)
        wallc = np.array([150, 60, 36], np.float32) * (0.55 + 0.45 * np.clip(rel / 200, 0, 1))[..., None] + \
                np.array([60, 40, 30]) * np.clip(rel / 200, 0, 1)[..., None]
        c = np.where(m[..., None], np.where((rel > 12)[..., None], wallc, floor * (1 + 0.004 * rel)[..., None]), base)
        c = np.where((hh < SEA - 0.5)[..., None] & ~m[..., None], np.array([40, 80, 170], np.float32), c)
        c = np.where((rel < -20)[..., None] & m[..., None], np.array([20, 16, 14], np.float32), c)   # sinkhole
        img[:, a:a + 400] = c
    im = Image.fromarray(np.clip(img, 0, 255).astype(np.uint8))
    ov = "/home/user/mesa-town/out/v2/overview_v2.png"
    s2 = 0
    if False:
        o = Image.open(ov).convert("RGB").resize((s2, s2), Image.LANCZOS)
        im.paste(o, (int((t["x"] - t["size"] / 2 - x0) / step), int((t["z"] - t["size"] / 2 - z0) / step)))
    W, H = im.size
    can = Image.new("RGB", (W + 80, H + 150), (24, 22, 26)); can.paste(im, (40, 110))
    dr = ImageDraw.Draw(can)
    dr.text((40, 20), SPEC["maze"]["name"] + " - plan view", fill=(255, 236, 205), font=font(48, True))
    dr.text((40, 76), f"{step} blocks per pixel; dark red = spire walls (lighter = taller, up to ~{SPEC['maze']['height']} high), "
            "orange = passages and clearings, black = sinkhole", fill=(210, 200, 190), font=font(24))
    sk = t["sinkhole"]
    sx, sz = 40 + (t["x"] + sk["dx"] - x0) / step, 110 + (t["z"] + sk["dz"] - z0) / step
    dr.text((sx, sz - sk["r"] / step - 40), "town site + sinkhole -> ancient city", fill=(255, 236, 140), font=font(28, True), anchor="mm", stroke_width=4, stroke_fill=(0, 0, 0))
    bx = 60; by = H + 110 - 60
    dr.rectangle((bx, by, bx + 500 / step, by + 12), fill=(255, 255, 255))
    dr.text((bx + 250 / step, by - 26), "500 blocks", fill=(255, 255, 255), font=font(24, True), anchor="mm", stroke_width=3, stroke_fill=(0, 0, 0))
    can.save(os.path.join(OUT, "maze_plan_full.png"))
    sm = can.resize((2400, int(2400 * can.size[1] / can.size[0])), Image.LANCZOS)
    sm.save(os.path.join(OUT, "maze_plan.png"))
    # zoom crop: south-east of the town, 1 px = 2 blocks, 900 x 900 px
    cx, cz = 40 + (t["x"] - 900 - x0) / step, 110 + (t["z"] - 900 - z0) / step
    can.crop((int(cx), int(cz), int(cx) + 900, int(cz) + 900)).save(os.path.join(OUT, "maze_plan_zoom.png"))
    print("maze_plan.png")

def maze_centre():
    """1:1 close-up of the maze's central clearing: town site around the sinkhole, inner rings"""
    _colours()
    import showcase as S
    t = SPEC["maze"]; sk = t["sinkhole"]
    R_ = 850
    xs = np.arange(t["x"] - R_, t["x"] + R_) + 0.5; zs = np.arange(t["z"] - R_, t["z"] + R_) + 0.5
    hh, bb = fine(xs, zs)
    y0 = t["ground_y"] - 120
    w, top = voxel_world(hh, bb, 1, 1, y0, 345, np.random.default_rng(8))
    marks = [(R_ + sk["dx"], t["ground_y"] + 4 - y0, R_ + sk["dz"], "sinkhole -> ancient city"),
             (R_ - 230, t["ground_y"] + 2 - y0, R_ + 200, "town site (clearing)")]
    S.render(w, os.path.join(OUT, "maze_centre_3d.png"), 0, 0, 2 * R_ - 1, 2 * R_ - 1, az=32, el=34, width=2200, height=1400, ss=1.5,
             title=t["name"] + " - central clearing", sub=f"1:1 blocks, {2 * R_} x {2 * R_}; clearing ~{2 * t['clear_r']} wide for a town around the sinkhole, "
             f"spire walls up to ~{SPEC['maze']['height']} high", marks=marks)

def maze_detail():
    """1:1 close-up inside the maze"""
    _colours()
    import showcase as S
    t = SPEC["maze"]
    cx, cz = t["x"] - 800, t["z"] - 700
    Rr = 300
    xs = np.arange(cx - Rr, cx + Rr) + 0.5; zs = np.arange(cz - Rr, cz + Rr) + 0.5
    hh, bb = fine(xs, zs)
    y0 = t["ground_y"] - 20
    w, top = voxel_world(hh, bb, 1, 1, y0, 245, np.random.default_rng(4))
    S.render(w, os.path.join(OUT, "maze_detail.png"), 0, 0, 2 * Rr - 1, 2 * Rr - 1, az=35, el=42, width=2200, height=1400, ss=1.5,
             title="Inside the spire maze (1:1 blocks)", sub=f"600 x 600 blocks, ~1000 blocks north-west of the maze centre; walls up to ~{SPEC['maze']['height']} blocks, passages 2-20 wide")

def sinkhole_cut():
    """cut-away through the sinkhole and the empty cavern reserved for the ancient city"""
    _colours()
    import showcase as S
    t = SPEC["maze"]; sk = t["sinkhole"]
    cx, cz = t["x"] + sk["dx"], t["z"] + sk["dz"]
    Rr = sk["cavern_r"] + 120
    xs = np.arange(cx - Rr, cx + Rr) + 0.5; zs = np.arange(cz - Rr, cz + Rr) + 0.5
    hh, bb = fine(xs, zs)
    y0 = -64
    w, top = voxel_world(hh, bb, 1, 1, y0, 352, np.random.default_rng(6))
    X, Z = np.meshgrid(xs - cx, zs - cz, indexing="ij")
    ys = np.arange(w.H) + y0
    # cavern: wide flat-floored dome, floor y -50, roof up to y 25
    rr = np.hypot(X, Z) / (sk["cavern_r"] * (1 + 0.1 * cfbm(X + cx, Z + cz, 90, 2, 71)))
    roof = -50 + 75 * np.sqrt(np.clip(1 - rr ** 2, 0, 1))
    cav = (ys[None, :, None] >= -50) & (ys[None, :, None] < roof[:, None, :])
    w.v[cav] = 0
    w.v[:, :(-51 - y0), :][(rr < 1)[:, None, :].repeat(-51 - y0, 1)] = w.id("deepslate")
    fl = (rr < 1)
    layer = w.v[:, -51 - y0, :]; layer[fl] = w.id("polished_deepslate")
    # cut the near (south) half away
    w.v[:, :, Rr:] = 0
    S.render(w, os.path.join(OUT, "sinkhole_cut.png"), 0, 0, 2 * Rr - 1, Rr, az=0, el=12, width=2200, height=1300, ss=1.5,
             title="Cut-away: sinkhole + ancient city cavern", sub=f"sinkhole {2 * sk['r']} wide, ground y {t['ground_y']} -> bottom y {sk['bottom_y']}; "
             f"cavern {2 * sk['cavern_r']} wide, floor y -50 (empty, reserved for the ancient city build)",
             marks=[(Rr, t["ground_y"] + 30 - y0, Rr - 1, "sinkhole"), (Rr - 180, -45 - y0, Rr - 1, "ancient city cavern")])

if __name__ == "__main__":
    want = sys.argv[1:] or ["2d", "3d", "mesa", "town", "profile", "plan", "centre", "detail", "sink"]
    os.makedirs(OUT, exist_ok=True)
    X, Z, h, bio, arg = build()
    np.save(os.path.join(OUT, "height.npy"), h); np.save(os.path.join(OUT, "biome.npy"), bio)
    if "2d" in want:
        map2d(X, Z, h, bio, arg)
    if "profile" in want:
        ocean_profile(h)
    if "3d" in want:
        world3d(h, bio)
    if "mesa" in want:
        mesa3d()
    if "town" in want:
        town3d()
    if "plan" in want:
        maze_plan()
    if "centre" in want:
        maze_centre()
    if "detail" in want:
        maze_detail()
    if "sink" in want:
        sinkhole_cut()
