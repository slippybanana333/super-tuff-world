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
    "badlands":         ((214, 92, 40), 76, 14, "mesa"),
    "eroded_badlands":  ((196, 70, 30), 84, 34, "mesa"),
    "wooded_badlands":  ((170, 140, 90), 92, 16, "mesa"),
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
    mesa_w = np.zeros((N, N), np.float32)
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
        if r["biome"] in OCEANS:
            oc += wgt
        if style == "mesa":
            mesa_w += wgt
    hl /= wsum; oc /= wsum; mesa_w /= wsum
    # badlands terraces
    terr = np.floor(hl / 9) * 9 + 9 * smooth(0.55, 1.0, (hl / 9) % 1)
    hl = hl * (1 - mesa_w) + terr * mesa_w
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
    # town pads
    tmask = np.zeros((N, N), bool)
    for t in SPEC["towns"]:
        s2 = t["size"] / 2
        db = np.maximum(np.abs(X - t["x"]) - s2 - 60, np.abs(Z - t["z"]) - s2 - 60).clip(0)
        h = h + (t["ground_y"] - h) * (1 - smooth(0, 450, db))
        tmask |= (np.abs(X - t["x"]) <= s2) & (np.abs(Z - t["z"]) <= s2)
    # biomes
    bio = np.array([BI[r["biome"]] for r in regs], np.int16)[arg]
    land = h >= SEA - 0.5
    isoc = np.isin(bio, [BI[o] for o in OCEANS])
    bio = np.where(~land & ~isoc, BI["ocean"], bio)
    bio = np.where(~land & (h < 42) & (bio == BI["ocean"]), BI["deep_ocean"], bio)
    bio = np.where(land & isoc, BI["beach"], bio)
    shore = land & (h < SEA + 3) & (ocv > 0.15)
    nob = np.isin(bio, [BI[n] for n in ("swamp", "mangrove_swamp", "badlands", "eroded_badlands", "wooded_badlands")])
    snowy = np.isin(bio, [BI[n] for n in ("snowy_plains", "snowy_taiga", "ice_spikes", "frozen_peaks", "jagged_peaks")])
    bio = np.where(shore & ~nob, np.where(snowy, BI["snowy_beach"], BI["beach"]), bio)
    bio = np.where(river & ~tmask, BI["river"], bio)
    for lk in SPEC.get("lakes", []):
        pass
    bio = np.where(~land & (bio != BI["river"]) & ~isoc & (ocv < 0.3), BI["river"], bio)   # inland lakes
    h = np.clip(h, -40, 300)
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
    water = h < SEA - 0.5
    rgb = rgb * np.where(water, 1.0, shade)[..., None]
    dep = np.clip((SEA - h) / 35, 0, 1)
    rgb = np.where(water[..., None], rgb * (1 - 0.35 * dep[..., None]), rgb)
    # snow caps
    cap = smooth(165, 200, h)[..., None] * (~water)[..., None]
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
    dr.text((lx, ly), "Gold box = Canyon Cliff City (600 x 600). Star = spawn (main gate).", fill=(180, 175, 170), font=font(16)); ly += 34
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
                    ("dark_oak_leaves", (40, 78, 28)), ("mangrove_leaves", (60, 110, 40)), ("oak_leaves", (66, 124, 42))]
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

def voxel_world(h, bio, step, vscale, y0, ymax_v, rng, sub_name=None):
    """h, bio sampled grid [x, z] -> mc.World with columns. vertical: v = (y - y0) / vscale"""
    from mc import World
    GX, GZ = h.shape
    w = World(GX, GZ, 0, ymax_v)
    top = np.clip(np.round((h - y0) / vscale).astype(np.int32), 1, ymax_v - 4)
    sea_v = int(round((SEA - y0) / vscale))
    ids = {}
    def I(n):
        if n not in ids:
            ids[n] = w.id(n)
        return ids[n]
    stone, water = np.uint16(I("stone")), np.uint16(I("water"))
    band_ids = np.array([I(b) for b in BANDS], np.uint16)
    names = np.array(NAMES)
    yy = np.arange(w.H)[None, :, None]
    t3 = top[:, None, :]
    v = np.where(yy < t3, stone, np.uint16(0))
    # badlands bands
    mesa = np.isin(bio, [BI["badlands"], BI["eroded_badlands"], BI["wooded_badlands"]])
    by = (((np.arange(w.H) * vscale + y0) // 4).astype(int)) % len(BANDS)
    bandcol = band_ids[by][None, :, None]
    v = np.where((yy < t3) & mesa[:, None, :] & (yy > t3 - 30), bandcol, v)
    # surface block
    surf = np.zeros(h.shape, np.uint16)
    for k, n in enumerate(NAMES):
        m = bio == k
        if m.any():
            surf[m] = I(surface_name(n, 0))
    snowcap = h > 172 + 8 * rng.random(h.shape)
    surf[snowcap] = I("snow_block")
    xi, zi = np.nonzero(np.ones(h.shape, bool))
    v[xi, top[xi, zi], zi] = surf[xi, zi]
    v[xi, top[xi, zi] - 1, zi] = np.where(mesa[xi, zi], v[xi, top[xi, zi] - 1, zi], surf[xi, zi])
    # water
    wet = (yy > t3) & (yy <= sea_v)
    v = np.where(wet, water, v)
    # trees: 1 voxel canopy
    for n, (leaf, dens) in TREES.items():
        m = (bio == BI[n]) & (rng.random(h.shape) < dens) & (top >= sea_v) & ~snowcap
        xs, zs = np.nonzero(m)
        v[xs, top[xs, zs] + 1, zs] = I(leaf)
    w.v = v
    return w, top

def world3d(h, bio):
    Rn = _colours()
    import showcase as S
    step = 25; vscale = 6; y0 = 24
    k = step // PX
    idx = (np.arange(0, SPEC["size"], step) / PX).astype(int)
    hs = h[np.ix_(idx, idx)].T.copy(); bs = bio[np.ix_(idx, idx)].T.copy()      # -> [x, z]
    rng = np.random.default_rng(5)
    w, top = voxel_world(hs, bs, step, vscale, y0, 52, rng)
    # stamp the town (downsampled real build)
    marks = []
    for t in SPEC["towns"]:
        city = _city()
        if city is not None:
            cw = city
            occ = cw.v != 0
            ys = np.arange(cw.H)[None, :, None] + cw.ymin
            htop = np.where(occ, ys, -999).max(1)                 # [x, z]
            tx0 = int((t["x"] - t["size"] / 2 + HALF) / step); tz0 = int((t["z"] - t["size"] / 2 + HALF) / step)
            n = t["size"] // step
            for i in range(n):
                for j in range(n):
                    blk = htop[i * step:(i + 1) * step, j * step:(j + 1) * step]
                    a, b = np.unravel_index(np.argmax(blk), blk.shape)
                    if blk[a, b] < -100:
                        continue
                    hy = blk[a, b] + t["ground_y"]
                    X, Zc = i * step + a, j * step + b
                    nm = cw.pal[cw.v[X, blk[a, b] - cw.ymin, Zc]]
                    if "leaves" in nm or "lantern" in nm or "banner" in nm:
                        nm = "red_sandstone"
                    vy = int(round((hy - y0) / vscale))
                    w.v[tx0 + i, :vy + 1, tz0 + j] = w.id("cut_red_sandstone")
                    w.v[tx0 + i, vy, tz0 + j] = w.id(nm)
        gy = t["ground_y"]
        marks.append(((t["x"] + HALF) / step, (gy + 60 - y0) / vscale, (t["z"] + HALF) / step, t["name"]))
    for i, r in enumerate(SPEC["regions"]):
        if r.get("pin"):
            xi, zi = int((r["x"] + HALF) / step), int((r["z"] + HALF) / step)
            xi, zi = np.clip(xi, 0, top.shape[0] - 1), np.clip(zi, 0, top.shape[1] - 1)
            marks.append((xi, top[xi, zi] + 1, zi, f"{i + 1} {r['name']}"))
    W2 = top.shape[0] - 1
    S.render(w, os.path.join(OUT, "world_3d.png"), 0, 0, W2, W2, az=30, el=38, width=2000, height=1300, ss=1.5,
             title=SPEC["title"] + " - 3D overview", sub="20,000 x 20,000 blocks, seen from the south-east (heights x4 for readability)",
             haze=0.18, marks=marks)
    S.render(w, os.path.join(OUT, "world_3d_nw.png"), 0, 0, W2, W2, az=210, el=38, width=2000, height=1300, ss=1.5,
             title=SPEC["title"] + " - from the north-west", sub="snowy north and peaks in front, the badlands and Canyon Cliff City far side",
             haze=0.18, marks=marks)

_CITY = []
def _city():
    if not _CITY:
        try:
            import pipeline
            c, i, r = pipeline.build_all()
            _CITY.append(c.w)
        except Exception as e:
            print("city build failed:", e); _CITY.append(None)
    return _CITY[0]

def town3d(h, bio):
    Rn = _colours()
    import showcase as S
    from mc import World
    t = SPEC["towns"][0]
    R = 560
    gy = t["ground_y"]
    xs = np.arange(t["x"] - R, t["x"] + R) + 0.5; zs = np.arange(t["z"] - R, t["z"] + R) + 0.5
    fx = (xs + HALF) / PX - 0.5; fz = (zs + HALF) / PX - 0.5
    ix = np.clip(np.floor(fx).astype(int), 0, N - 2); iz = np.clip(np.floor(fz).astype(int), 0, N - 2)
    ax = (fx - ix)[:, None]; az = (fz - iz)[None, :]
    hT = h.T
    hh = (hT[ix][:, iz] * (1 - ax) * (1 - az) + hT[ix + 1][:, iz] * ax * (1 - az) + hT[ix][:, iz + 1] * (1 - ax) * az + hT[ix + 1][:, iz + 1] * ax * az)
    bb = bio.T[np.clip(np.round(fx).astype(int), 0, N - 1)][:, np.clip(np.round(fz).astype(int), 0, N - 1)]
    rng = np.random.default_rng(9)
    # local detail: terraced buttes + mesas away from the town walls (badlands only)
    n2 = fbm(70, 4, 11)[:2 * R, :2 * R].T
    db = np.maximum(np.abs(xs[:, None] - t["x"]) - t["size"] / 2, np.abs(zs[None, :] - t["z"]) - t["size"] / 2).clip(0)
    mesa = np.isin(bb, [BI["badlands"], BI["eroded_badlands"], BI["wooded_badlands"]])
    butte = np.floor(smooth(0.12, 0.35, n2) * 4) * 9 + 3 * fbm(20, 3, 12)[:2 * R, :2 * R].T
    hh = hh + butte * smooth(40, 220, db) * mesa
    y0 = gy - 40
    w, top = voxel_world(hh, bb, 1, 1, y0, 141, rng)
    # real trees: trunk + 3x3 canopy instead of 1 voxel
    city = _city()
    if city is not None:
        remap = np.array([w.id(n) for n in city.pal], np.uint16)
        cx0 = R - t["size"] // 2
        dy = city.ymin + (gy - y0)
        sub = remap[city.v]
        # keep city terrain where the city has it; fill below its ymin with stone
        w.v[cx0:cx0 + 600, dy:dy + city.H, cx0:cx0 + 600] = sub
        w.v[cx0:cx0 + 600, :dy, cx0:cx0 + 600] = w.id("stone")
    gx, gz = t["gate"]
    marks = [(R + gx, gy + 1 - y0 + 3, R + gz, "Spawn - main gate")]
    S.render(w, os.path.join(OUT, "town_3d.png"), 0, 0, 2 * R - 1, 2 * R - 1, az=32, el=30, width=2000, height=1300, ss=1.5,
             title="Canyon Cliff City in the " + [r["name"] for r in SPEC["regions"] if r.get("town")][0],
             sub=f"town centre ({t['x']}, {t['z']}), ground y={gy}; {2 * R} x {2 * R} block close-up, real build", marks=marks)

if __name__ == "__main__":
    want = sys.argv[1:] or ["2d", "3d", "town"]
    os.makedirs(OUT, exist_ok=True)
    X, Z, h, bio, arg = build()
    np.save(os.path.join(OUT, "height.npy"), h); np.save(os.path.join(OUT, "biome.npy"), bio)
    if "2d" in want:
        map2d(X, Z, h, bio, arg)
    if "3d" in want:
        world3d(h, bio)
    if "town" in want:
        town3d(h, bio)
