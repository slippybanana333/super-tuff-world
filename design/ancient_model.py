"""3D MODEL ONLY (renders, no world build): the ancient city 'Hollowmere' in the cavern under the Red Spire sinkhole.
Local frame: 640 x 640, centre (C, C) = maze centre (7500, 6900); world y -64..80.
Run: python3 design/ancient_model.py [views...] -> design/out/ac3d_*.png"""
import math, os, random, sys, time
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, "/home/user/mesa-town", "/home/user/mesa-town/v2"]
from mc import World
import furn as F
from layout import cfbm, smooth

OUT = os.path.join(HERE, "out")
N = 640; C = 320
FLOOR = -51                     # street / floor block layer; feet at -50
OCULUS = 88; LEDGE1 = 101; RIM = 110; SURF = 71
CAV_R = 300
rnd = random.Random(11)

# palette 2 (deepslate + copper; all copper WAXED so it keeps its colour)
WALL, CRACK, TRIM, TILE, CHIS = "deepslate_bricks", "cracked_deepslate_bricks", "polished_deepslate", "deepslate_tiles", "chiseled_deepslate"
PIL = "polished_basalt[axis=y]"; WOOD = "spruce"; GLASS = "light_blue_stained_glass"
GRAD = ["waxed_oxidized_cut_copper", "waxed_weathered_cut_copper", "waxed_exposed_cut_copper", "waxed_cut_copper"]   # roof: verdigris eaves -> bright ridge
FULL = {m: m for m in GRAD}
FULL["deepslate_brick"] = "deepslate_bricks"
ACC = "waxed_weathered_cut_copper"
OPP = {"north": "south", "south": "north", "east": "west", "west": "east"}
D = {"north": (0, -1), "south": (0, 1), "east": (1, 0), "west": (-1, 0)}

w = World(N, N, -64, 80)
def S(x, y, z, b): w.set(C + x, y, C + z, b)
def G(x, y, z): return w.get(C + x, y, C + z)
def B(x0, y0, z0, x1, y1, z1, b): w.box(C + min(x0, x1), min(y0, y1), C + min(z0, z1), C + max(x0, x1), max(y0, y1), C + max(z0, z1), b)
def st(m, f, half="bottom"): return f"{m}_stairs[facing={f},half={half},shape=straight,waterlogged=false]"
def sl(m, t="bottom"): return f"{m}_slab[type={t},waterlogged=false]"
def wall_post(m="polished_deepslate"): return f"{m}_wall[east=none,north=none,south=none,up=true,waterlogged=false,west=none]"
SOUL = "waxed_copper_lantern[hanging=false,waterlogged=false]"
ROD = "waxed_lightning_rod[facing=up,powered=false,waterlogged=false]"
def lamp_post(x, z, y=FLOOR + 1, h=3):
    for k in range(h):
        S(x, y + k, z, wall_post())
    S(x, y + h, z, SOUL)
def wtex(x, y, z):
    v = (x * 73856093 ^ y * 19349663 ^ z * 83492791) & 31
    return CRACK if v < 3 else WALL
def rr(x, z): return math.hypot(x, z)

CLAIMS = []
def free(x0, z0, x1, z1, pad=2):
    for a in CLAIMS:
        if not (x1 + pad < a[0] or a[2] + pad < x0 or z1 + pad < a[1] or a[3] + pad < z0):
            return False
    return True
def claim(x0, z0, x1, z1): CLAIMS.append((x0, z0, x1, z1))
def in_ring(x0, z0, x1, z1, rin=50, rout=95):
    cs = [(x0, z0), (x1, z0), (x0, z1), (x1, z1)]
    near = min(rr(max(x0, min(0, x1)), max(z0, min(0, z1))), 1e9)
    return max(rr(*c) for c in cs) <= rout and near >= rin

# ======================================================================= terrain
def terrain():
    t0 = time.time()
    X, Z = np.meshgrid(np.arange(N) - C, np.arange(N) - C, indexing="ij")
    R = np.hypot(X, Z)
    ids = {n: w.id(n) for n in ["bedrock", "deepslate", "tuff", "red_sand", "terracotta", "orange_terracotta", "yellow_terracotta",
                                "white_terracotta", "red_terracotta", "brown_terracotta", "light_gray_terracotta", "smooth_basalt"]}
    bands = ["terracotta", "orange_terracotta", "terracotta", "yellow_terracotta", "brown_terracotta", "red_terracotta",
             "terracotta", "white_terracotta", "light_gray_terracotta", "orange_terracotta"]
    v = w.v
    v[:, 0, :] = ids["bedrock"]
    tuffm = cfbm(X, Z, 30, 2, 81) > 0.45
    for y in range(-63, 0):
        v[:, y + 64, :] = np.where(tuffm & ((y % 9) < 3), ids["tuff"], ids["deepslate"])
    for y in range(0, SURF):
        v[:, y + 64, :] = ids[bands[(y // 3) % len(bands)]]
    v[:, SURF + 64, :] = ids["red_sand"]
    # sinkhole: rim ledges + shaft open to the sky
    rn = R * (1 + 0.03 * cfbm(X, Z, 40, 2, 82))
    for y in range(-50, SURF + 1):
        lay = v[:, y + 64, :]
        lay[rn < OCULUS] = 0
        if y > 50: lay[rn < LEDGE1] = 0
        if y > 66: lay[rn < RIM] = 0
    # cavern dome: floor -51, roof to ~y 2 near the oculus, stalactite ripples
    Rn_ = R / (CAV_R * (1 + 0.07 * cfbm(X, Z, 80, 2, 83)))
    roof = -50 + 52 * np.sqrt(np.clip(1 - Rn_ ** 2, 0, 1)) - 5 * np.clip(cfbm(X, Z, 9, 2, 84), 0, 1)
    floor = FLOOR + np.where(R > 108, np.round(np.clip(cfbm(X, Z, 35, 3, 85), 0, 1) * 4), 0).astype(int)
    floor = np.where(Rn_ < 1, floor, 200)
    for y in range(-50, 10):
        lay = v[:, y + 64, :]
        lay[(y > floor) & (y < roof)] = 0
    # pillars of rock holding up the dome
    for k in range(7):
        a = k * 2 * math.pi / 7 + 0.4; r0 = rnd.uniform(160, 250)
        px, pz = r0 * math.cos(a), r0 * math.sin(a); pr = rnd.uniform(6, 11)
        for y in range(-51, 10):
            yr = pr * (1 + 0.8 * max(0, (-40 - y) / 11) ** 2 + 0.9 * max(0, (y + 22) / 25) ** 2)
            m = np.hypot(X - px, Z - pz) < yr * (1 + 0.15 * cfbm(X, Z + y * 3, 7, 1, 86 + k))
            v[:, y + 64, :][m] = ids["deepslate"] if (y % 7) else ids["smooth_basalt"]
    # pointed dripstone hanging from the dome (outside the oculus)
    dr = w.id("pointed_dripstone[thickness=tip,vertical_direction=down,waterlogged=false]")
    drm = w.id("pointed_dripstone[thickness=middle,vertical_direction=down,waterlogged=false]")
    for _ in range(2600):
        x, z = rnd.randint(-290, 290), rnd.randint(-290, 290)
        if not (OCULUS + 6 < rr(x, z) < 285):
            continue
        col = v[C + x, :, C + z]
        ys = np.nonzero(col[14:64] == 0)[0]
        if not len(ys):
            continue
        top = int(ys.max()) + 14 - 64                   # highest air under the roof
        if top > 8 or top < -40 or v[C + x, top + 1 + 64, C + z] == 0:
            continue
        L = rnd.randint(1, 4)
        for i in range(L):
            v[C + x, top - i + 64, C + z] = drm if i < L - 1 else dr
    # minimal sculk patches on the cave floor, away from the city
    for _ in range(26):
        a = rnd.uniform(0, 2 * math.pi); r0 = rnd.uniform(120, 270)
        cx, cz = r0 * math.cos(a), r0 * math.sin(a); s = rnd.uniform(2.5, 6)
        for x in range(int(cx - s), int(cx + s) + 1):
            for z in range(int(cz - s), int(cz + s) + 1):
                d = math.hypot(x - cx, z - cz)
                if d > s or abs(x) > 300 or abs(z) > 300:
                    continue
                col = v[C + x, :, C + z]
                ys = np.nonzero(col[13:60] != 0)[0]
                if not len(ys):
                    continue
                y = int(ys.min()) + 13 - 64
                # the floor surface: lowest solid with air above
                yy = FLOOR
                while yy < 0 and v[C + x, yy + 1 + 64, C + z] != 0:
                    yy += 1
                if v[C + x, yy + 64, C + z] == 0:
                    continue
                if d < s * 0.6:
                    v[C + x, yy + 64, C + z] = w.id("sculk")
                elif rnd.random() < 0.5:
                    v[C + x, yy + 1 + 64, C + z] = w.id("sculk_vein[down=true,east=false,north=false,south=false,up=false,waterlogged=false,west=false]")
    print(f"terrain {time.time() - t0:.0f}s")

# ======================================================================= roofs
def hip_roof(x0, z0, x1, z1, yw, finial=True):
    """gradient hip roof over the wall rect (x0..x1, z0..z1) whose wall-top layer is yw. Overhang 1, eave fill,
    corbels under the overhang, ridge cap + lantern finials."""
    for x in range(x0, x1 + 1):                                      # eave fill directly above the wall top
        for z in (z0, z1):
            S(x, yw + 1, z, FULL[GRAD[0]])
    for z in range(z0, z1 + 1):
        for x in (x0, x1):
            S(x, yw + 1, z, FULL[GRAD[0]])
    k = 0
    a0, b0, a1, b1 = x0 - 1, z0 - 1, x1 + 1, z1 + 1
    while True:
        y = yw + 1 + k
        m = GRAD[min(len(GRAD) - 1, k * len(GRAD) // max(1, (min(x1 - x0, z1 - z0) // 2 + 1)))]
        if a1 - a0 < 2 or b1 - b0 < 2:                              # ridge
            for x in range(a0, a1 + 1):
                for z in range(b0, b1 + 1):
                    S(x, y, z, FULL[m])
                    S(x, y + 1, z, wall_post("polished_deepslate"))
            if finial:
                for (x, z) in ((a0, b0), (a1, b1)):
                    S(x, y + 2, z, ROD)
            break
        for x in range(a0, a1 + 1):
            S(x, y, b0, st(m, "south")); S(x, y, b1, st(m, "north"))
        for z in range(b0, b1 + 1):
            S(a0, y, z, st(m, "east")); S(a1, y, z, st(m, "west"))
        for (x, z) in ((a0, b0), (a1, b0), (a0, b1), (a1, b1)):
            S(x, y, z, FULL[m])
        if k == 0:                                                   # corbels under the overhang
            for x in range(a0 + 1, a1, 2):
                S(x, y - 1, b0, st("polished_deepslate", "north", "top")); S(x, y - 1, b1, st("polished_deepslate", "south", "top"))
            for z in range(b0 + 1, b1, 2):
                S(a0, y - 1, z, st("polished_deepslate", "west", "top")); S(a1, y - 1, z, st("polished_deepslate", "east", "top"))
        a0, b0, a1, b1 = a0 + 1, b0 + 1, a1 - 1, b1 - 1
        k += 1
        if a0 > a1 or b0 > b1:
            break

def flat_roof(x0, z0, x1, z1, yw, garden=True):
    for x in range(x0, x1 + 1):
        for z in range(z0, z1 + 1):
            edge = x in (x0, x1) or z in (z0, z1)
            if edge:
                S(x, yw + 1, z, wall_post("deepslate_brick") if (x + z) % 2 else FULL["deepslate_brick"])
            elif garden and rnd.random() < 0.25:
                S(x, yw + 1, z, "moss_carpet")
    for (x, z) in ((x0, z0), (x1, z0), (x0, z1), (x1, z1)):
        S(x, yw + 1, z, TRIM); S(x, yw + 2, z, SOUL)
    if garden:
        S((x0 + x1) // 2, yw + 1, (z0 + z1) // 2, "potted_azalea_bush")

def dome(cx, cz, r, y0, mat=TILE):
    for y in range(0, r + 1):
        rr_ = math.sqrt(max(0, r * r - y * y))
        for x in range(-r - 1, r + 2):
            for z in range(-r - 1, r + 2):
                d = math.hypot(x, z)
                if rr_ - 1.2 < d <= rr_ + 0.2 or (y == r and d < 1):
                    S(cx + x, y0 + y, cz + z, GLASS if (y in (r // 3, r // 3 + 1) and (x + z) % 3) else ("waxed_oxidized_cut_copper" if mat == TILE else mat))
    S(cx, y0 + r + 1, cz, wall_post()); S(cx, y0 + r + 2, cz, SOUL)

# ======================================================================= furniture
LIVED = [[("bread", 6), ("baked_potato", 4), ("glow_berries", 12), ("candle", 3), ("string", 5)],
         [("cooked_cod", 5), ("dried_kelp", 9), ("paper", 7), ("book", 2), ("black_dye", 3)],
         [("wheat", 14), ("carrot", 9), ("bone_meal", 6), ("lead", 1), ("cyan_wool", 4)],
         [("coal", 12), ("iron_nugget", 15), ("flint", 4), ("shears", 1), ("bowl", 3)],
         [("mushroom_stew", 1), ("brown_mushroom", 7), ("red_mushroom", 5), ("glass_bottle", 4), ("honeycomb", 2)],
         [("echo_shard", 1), ("amethyst_shard", 6), ("leather", 4), ("feather", 7), ("ink_sac", 3)]]
def furnish_floor(x0, z0, x1, z1, y, ground, seed, ladder=None):
    """furniture on the floor layer y (feet at y+1) inside the interior rect"""
    r = random.Random(seed)
    used = set()
    if ladder:
        used.add(ladder)
    def put(x, z, b):
        if (x, z) in used or not (x0 <= x <= x1 and z0 <= z <= z1):
            return False
        S(x, y + 1, z, b); used.add((x, z)); return True
    # bed along the north wall
    bx = r.randint(x0, max(x0, x1 - 1))
    if (bx, z0) not in used and (bx, z0 + 1) not in used:
        S(bx, y + 1, z0, "cyan_bed[facing=north,occupied=false,part=head]")
        S(bx, y + 1, z0 + 1, "cyan_bed[facing=north,occupied=false,part=foot]"); used |= {(bx, z0), (bx, z0 + 1)}
    if (bx + 1, z0) not in used and bx + 1 <= x1:
        F.chest(w, C + bx + 1, y + 1, C + z0, "south", LIVED[seed % len(LIVED)], seed); used.add((bx + 1, z0))
    if ground:
        put(x1, z1, "crafting_table"); put(x1 - 1, z1, "furnace[facing=north,lit=false]")
        put(x1 - 2, z1, "barrel[facing=up,open=false]")
    else:
        put(x1, z1, "bookshelf"); put(x1 - 1, z1, "bookshelf")
        put(x0, z1, "loom[facing=north]" if seed % 2 else "lectern[facing=north,has_book=false,powered=false]")
    tx, tz = (x0 + x1) // 2, (z0 + z1) // 2 + 1
    if put(tx, tz, "dark_oak_fence"):
        S(tx, y + 2, tz, "dark_oak_pressure_plate[powered=false]")
        put(tx - 1, tz, st("dark_oak", "east")); put(tx + 1, tz, st("dark_oak", "west"))
        if r.random() < 0.7:
            S(tx, y + 3, tz, "air")
    put(x0, (z0 + z1) // 2, "potted_fern" if seed % 3 else "potted_azalea_bush")
    for x in range(x0 + 1, x1):
        for z in range(z0 + 2, z1):
            if (x, z) not in used and G(x, y + 1, z) == "air":
                S(x, y + 1, z, "cyan_carpet" if (x + z) % 5 else "orange_carpet")

# ======================================================================= houses
def house(x0, z0, x1, z1, floors, front, roofk, seed, lh=5):
    """deepslate town house. Walls x0..x1, z0..z1; floor layer FLOOR; front = door side"""
    claim(x0, z0, x1, z1)
    y0 = FLOOR; top = y0 + floors * lh
    for y in range(y0 + 1, top + 1):
        for x in range(x0, x1 + 1):
            for z in range(z0, z1 + 1):
                if x in (x0, x1) or z in (z0, z1):
                    corner = x in (x0, x1) and z in (z0, z1)
                    band = (y - y0) % lh == 0
                    S(x, y, z, PIL if corner else (TRIM if band else wtex(x, y, z)))
                else:
                    S(x, y, z, "air")
    for f in range(floors):
        fy = y0 + f * lh
        for x in range(x0 + 1, x1):
            for z in range(z0 + 1, z1):
                S(x, fy, z, TILE if f == 0 else f"{WOOD}_planks")
        # windows: every 3rd block, two tall
        for x in range(x0 + 2, x1 - 1):
            if (x - x0) % 3 == 2:
                for z in (z0, z1):
                    S(x, fy + 2, z, GLASS); S(x, fy + 3, z, GLASS)
        for z in range(z0 + 2, z1 - 1):
            if (z - z0) % 3 == 2:
                for x in (x0, x1):
                    S(x, fy + 2, z, GLASS); S(x, fy + 3, z, GLASS)
    for x in range(x0 + 1, x1):                                          # ceiling of the top floor
        for z in range(z0 + 1, z1):
            S(x, top, z, f"{WOOD}_planks")
    # door
    dx, dz = D[front]
    if front in ("north", "south"):
        x = (x0 + x1) // 2; z = z0 if front == "north" else z1
    else:
        z = (z0 + z1) // 2; x = x0 if front == "west" else x1
    S(x, y0 + 1, z, f"{WOOD}_door[facing={OPP[front]},half=lower,hinge=left,open=false,powered=false]")
    S(x, y0 + 2, z, f"{WOOD}_door[facing={OPP[front]},half=upper,hinge=left,open=false,powered=false]")
    S(x, y0 + 3, z, CHIS)
    S(x + dx, y0 + 4, z + dz, st("polished_deepslate", OPP[front], "top"))       # door hood
    hx, hz = x + dx + (1 if front in ("north", "south") else 0), z + dz + (0 if front in ("north", "south") else 1)
    S(x - (1 if front in ("north", "south") else 0) + dx, y0 + 3, z + dz - (0 if front in ("north", "south") else 1),
      f"copper_wall_torch[facing={front}]")
    # ladder in the back-left corner (solid backing = outer wall)
    lx, lz = x1 - 1, z0 + 1 if front != "north" else z1 - 1
    lf = "south" if lz == z0 + 1 else "north"
    for f in range(floors):
        fy = y0 + f * lh
        furnish_floor(x0 + 1, z0 + 1, x1 - 1, z1 - 1, fy, f == 0, seed * 7 + f, ladder=(lx, lz))
        if f < floors - 1:
            for y in range(fy + 1, fy + lh + 1):
                S(lx, y, lz, f"ladder[facing={lf},waterlogged=false]")
        # ceiling lantern on a chain from the full plank ceiling
        cx, cz = (x0 + x1) // 2, (z0 + z1) // 2
        if G(cx, fy + lh - 1, cz) == "air" and G(cx, fy + lh - 2, cz) == "air":
            S(cx, fy + lh - 1, cz, "waxed_copper_chain[axis=y,waterlogged=false]"); S(cx, fy + lh - 2, cz, "waxed_copper_lantern[hanging=true,waterlogged=false]")
    # wall-top ring (bug #1) then roof
    for x in range(x0, x1 + 1):
        for z in range(z0, z1 + 1):
            if x in (x0, x1) or z in (z0, z1):
                S(x, top, z, TRIM)
    if roofk == "hip":
        hip_roof(x0, z0, x1, z1, top)
    else:
        flat_roof(x0, z0, x1, z1, top)
    # small sculk accent on an old foundation stone, sometimes
    if seed % 4 == 0:
        S(x0, y0 + 1, z1, "sculk"); S(x0 - 1, y0 + 1, z1, "sculk_vein[down=true,east=true,north=false,south=false,up=false,waterlogged=false,west=false]")

# ======================================================================= civic buildings (shell + themed interior)
def shell(x0, z0, x1, z1, h, front, door_w=3):
    claim(x0, z0, x1, z1)
    y0 = FLOOR
    for y in range(y0 + 1, y0 + h + 1):
        for x in range(x0, x1 + 1):
            for z in range(z0, z1 + 1):
                if x in (x0, x1) or z in (z0, z1):
                    corner = x in (x0, x1) and z in (z0, z1)
                    pil = (x - x0) % 6 == 0 if z in (z0, z1) else (z - z0) % 6 == 0
                    S(x, y, z, PIL if (corner or pil) else (ACC if (y - y0) % 6 == 0 else wtex(x, y, z)))
                else:
                    S(x, y, z, "air")
    for x in range(x0 + 1, x1):
        for z in range(z0 + 1, z1):
            S(x, y0, z, TILE if (x + z) % 2 else TRIM)
    for x in range(x0 + 3, x1 - 2):                         # tall windows between pilasters
        if (x - x0) % 6 == 3:
            for z in (z0, z1):
                for y in range(y0 + 3, y0 + h - 1):
                    S(x, y, z, GLASS)
    for z in range(z0 + 3, z1 - 2):
        if (z - z0) % 6 == 3:
            for x in (x0, x1):
                for y in range(y0 + 3, y0 + h - 1):
                    S(x, y, z, GLASS)
    # door opening with a portico
    if front in ("north", "south"):
        mx = (x0 + x1) // 2; z = z0 if front == "north" else z1; dz = -1 if front == "north" else 1
        for x in range(mx - door_w // 2, mx + door_w // 2 + 1):
            for y in range(y0 + 1, y0 + 5):
                S(x, y, z, "air")
        for x in range(mx - door_w // 2 - 2, mx + door_w // 2 + 3):
            for k in (1, 2):
                S(x, y0, z + dz * k, TRIM)
        for x in (mx - door_w // 2 - 2, mx + door_w // 2 + 2):
            for y in range(y0 + 1, y0 + 7):
                S(x, y, z + 2 * dz, PIL)
        for x in range(mx - door_w // 2 - 2, mx + door_w // 2 + 3):
            for k in (1, 2):
                S(x, y0 + 7, z + dz * k, sl("polished_deepslate"))
    else:
        mz = (z0 + z1) // 2; x = x0 if front == "west" else x1; dx = -1 if front == "west" else 1
        for z in range(mz - door_w // 2, mz + door_w // 2 + 1):
            for y in range(y0 + 1, y0 + 5):
                S(x, y, z, "air")
        for z in range(mz - door_w // 2 - 2, mz + door_w // 2 + 3):
            for k in (1, 2):
                S(x + dx * k, y0, z, TRIM)
        for z in (mz - door_w // 2 - 2, mz + door_w // 2 + 2):
            for y in range(y0 + 1, y0 + 7):
                S(x + 2 * dx, y, z, PIL)
        for z in range(mz - door_w // 2 - 2, mz + door_w // 2 + 3):
            for k in (1, 2):
                S(x + dx * k, y0 + 7, z, sl("polished_deepslate"))
    top = y0 + h
    for x in range(x0 + 1, x1):
        for z in range(z0 + 1, z1):
            S(x, top, z, f"{WOOD}_planks")
    for x in range(x0, x1 + 1):
        for z in range(z0, z1 + 1):
            if x in (x0, x1) or z in (z0, z1):
                S(x, top, z, TRIM)
    return top

def hang_row(x0, z0, x1, z1, yc, step=6):
    for x in range(x0 + 2, x1 - 1, step):
        for z in range(z0 + 2, z1 - 1, step):
            if G(x, yc - 1, z) == "air" and G(x, yc - 2, z) == "air" and G(x, yc - 3, z) == "air":
                S(x, yc - 1, z, "waxed_copper_chain[axis=y,waterlogged=false]"); S(x, yc - 2, z, "waxed_copper_lantern[hanging=true,waterlogged=false]")

def archive(x0, z0, x1, z1):
    top = shell(x0, z0, x1, z1, 14, "east")
    y = FLOOR
    for z in range(z0 + 3, z1 - 2, 3):                                   # shelf rows, 3 high
        for x in range(x0 + 3, x1 - 6):
            for k in (1, 2, 3):
                S(x, y + k, z, "bookshelf" if (x + k) % 5 else "chiseled_bookshelf[facing=north,slot_0_occupied=true,slot_1_occupied=false,slot_2_occupied=true,slot_3_occupied=true,slot_4_occupied=false,slot_5_occupied=true]")
    for z in range(z0 + 2, z1 - 1, 4):                                   # reading desks by the door
        S(x1 - 4, y + 1, z, "lectern[facing=east,has_book=true,powered=false]")
        S(x1 - 3, y + 1, z, st("dark_oak", "west"))
        S(x1 - 4, y + 1, z + 1, "candle[candles=3,lit=true,waterlogged=false]") if G(x1 - 4, y, z + 1) != "air" else None
    # mezzanine gallery at +7 around the walls
    for x in range(x0 + 1, x1):
        for z in range(z0 + 1, z1):
            if x < x0 + 3 or x > x1 - 3 or z < z0 + 3 or z > z1 - 3:
                S(x, y + 7, z, f"{WOOD}_planks")
                if x in (x0 + 3, x1 - 3) or z in (z0 + 3, z1 - 3):
                    S(x, y + 8, z, f"{WOOD}_fence")
    for x in range(x0 + 1, x1, 2):
        for k in (8, 9, 10):
            S(x, y + k, z0 + 1, "bookshelf"); S(x, y + k, z1 - 1, "bookshelf")
    for z in range(y + 1, y + 8):
        S(x0 + 2, z, z0 + 2, "ladder[facing=east,waterlogged=false]") if False else None
    for yy in range(y + 1, y + 8):
        S(x0 + 1, yy, z0 + 4, "ladder[facing=east,waterlogged=false]")
    F.chest(w, C + x0 + 2, y + 8, C + z1 - 2, "north", [("written_book", 1), ("paper", 30), ("ink_sac", 9), ("feather", 6), ("echo_shard", 2)], 5)
    hang_row(x0, z0, x1, z1, top)
    hip_roof(x0, z0, x1, z1, top)

def council(x0, z0, x1, z1):
    top = shell(x0, z0, x1, z1, 11, "south")
    y = FLOOR; cx, cz = (x0 + x1) // 2, (z0 + z1) // 2
    for a in range(0, 360, 12):                                          # ring table + chairs
        r0 = 6
        x, z = round(cx + r0 * math.cos(math.radians(a))), round(cz + r0 * math.sin(math.radians(a)))
        S(x, y + 1, z, sl("polished_deepslate", "top"))
        x2, z2 = round(cx + 8 * math.cos(math.radians(a))), round(cz + 8 * math.sin(math.radians(a)))
        f = "north" if abs(z2 - cz) >= abs(x2 - cx) and z2 < cz else "south" if abs(z2 - cz) >= abs(x2 - cx) else ("west" if x2 < cx else "east")
        if G(x2, y + 1, z2) == "air":
            S(x2, y + 1, z2, st(WOOD, OPP[f]))
    S(cx, y + 1, cz, "cyan_carpet")
    for x in range(x0 + 1, x1):
        S(x, y + 6, z0 + 1, "cyan_wall_banner[facing=south]") if (x - x0) % 4 == 2 else None
    F.chest(w, C + x0 + 1, y + 1, C + z0 + 1, "south", [("written_book", 1), ("paper", 20), ("map", 2), ("compass", 1)], 6)
    hang_row(x0, z0, x1, z1, top, 5)
    dome(cx, cz, min(x1 - x0, z1 - z0) // 2 - 1, top + 1)

def temple(x0, z0, x1, z1):
    top = shell(x0, z0, x1, z1, 16, "east", door_w=5)
    y = FLOOR; cz = (z0 + z1) // 2
    for x in range(x0 + 1, x1):                                          # wool-hung walls (silent temple)
        for k in range(2, 13):
            for z in (z0 + 1, z1 - 1):
                if G(x, y + k, z) == "air":
                    S(x, y + k, z, "orange_wool" if (x // 3) % 2 else "cyan_wool")
    for x in range(x0 + 4, x1 - 3):                                      # aisle carpet + pews
        S(x, y + 1, cz, "light_gray_carpet")
        if (x - x0) % 3 == 0:
            for z in list(range(z0 + 3, cz - 1)) + list(range(cz + 2, z1 - 2)):
                S(x, y + 1, z, st(WOOD, "west"))
    for z in range(cz - 3, cz + 4):                                      # altar
        S(x0 + 2, y + 1, z, CHIS); S(x0 + 2, y + 2, z, sl("polished_deepslate"))
    for z in (cz - 2, cz, cz + 2):
        S(x0 + 2, y + 3, z, "cyan_candle[candles=4,lit=true,waterlogged=false]")
    S(x0 + 1, y + 1, cz, "sculk"); S(x0 + 1, y + 2, cz, "sculk")
    hang_row(x0, z0, x1, z1, top, 5)
    hip_roof(x0, z0, x1, z1, top)
    # bell tower at the back corner
    bx, bz = x0 + 2, z0 + 2
    for yy in range(top + 1, top + 12):
        for (dx, dz) in ((0, 0), (3, 0), (0, 3), (3, 3)):
            S(bx + dx, yy, bz + dz, PIL)
    S(bx + 1, top + 9, bz + 1, "bell[attachment=ceiling,facing=north,powered=false]")
    for xx in range(bx, bx + 4):
        for zz in range(bz, bz + 4):
            S(xx, top + 10, zz, TRIM)
    hip_roof(bx, bz, bx + 3, bz + 3, top + 10)

def market(x0, z0, x1, z1):
    """open colonnade hall: player-run stalls with EMPTY counters; stockroom chests at the back"""
    claim(x0, z0, x1, z1); y = FLOOR; h = 9
    for x in range(x0, x1 + 1):
        for z in range(z0, z1 + 1):
            S(x, y, z, TILE if (x + z) % 2 else "polished_deepslate")
            edge = x in (x0, x1) or z in (z0, z1)
            if edge and ((x - x0) % 4 == 0 if z in (z0, z1) else (z - z0) % 4 == 0):
                for k in range(1, h):
                    S(x, y + k, z, PIL)
    for x in range(x0, x1 + 1):
        for z in range(z0, z1 + 1):
            if x in (x0, x1) or z in (z0, z1):
                S(x, y + h, z, TRIM)
            else:
                S(x, y + h, z, f"{WOOD}_planks")
    # stalls: counter (stripped log + slab top) with a canopy of cyan / light-blue wool
    k = 0
    for x in range(x0 + 3, x1 - 4, 7):
        for z in range(z0 + 3, z1 - 4, 8):
            for dx in range(5):
                S(x + dx, y + 1, z + 3, f"stripped_{WOOD}_log[axis=x]")
                S(x + dx, y + 2, z + 3, sl(WOOD, "bottom")) if False else None
            for dx in range(5):
                for dz in range(0, 4):
                    S(x + dx, y + 4, z + dz, "cyan_wool" if (dx + k) % 2 else "orange_wool")
            for (dx, dz) in ((0, 0), (4, 0)):
                for yy in range(y + 1, y + 4):
                    S(x + dx, yy, z + dz, f"{WOOD}_fence")
            F.chest(w, C + x + 1, y + 1, C + z, "south", [("emerald", 2 + k % 5)], 40 + k, kind="barrel")
            k += 1
    hang_row(x0, z0, x1, z1, y + h, 6)
    hip_roof(x0, z0, x1, z1, y + h)

def inn(x0, z0, x1, z1):
    house(x0, z0, x1, z1, 3, "south", "hip", 77, lh=5)
    y = FLOOR
    for x in range(x0 + 2, x1 - 2):                                       # bar counter on the ground floor
        S(x, y + 1, z0 + 4, sl("polished_deepslate", "top")) if G(x, y + 1, z0 + 4) in ("air", "cyan_carpet", "orange_carpet") else None
    for x in range(x0 + 2, x1 - 2, 2):
        S(x, y + 1, z0 + 1, "barrel[facing=south,open=false]")
        S(x, y + 2, z0 + 1, "barrel[facing=south,open=false]")
    F.chest(w, C + x0 + 3, y + 1, C + z0 + 2, "south", [("honey_bottle", 8), ("bread", 16), ("cooked_cod", 10), ("glass_bottle", 12), ("sweet_berries", 20)], 9)
    S(x1 + 1, y + 5, (z0 + z1) // 2, f"{WOOD}_wall_sign[facing=east,waterlogged=false]")

def forge(x0, z0, x1, z1):
    top = shell(x0, z0, x1, z1, 9, "west", door_w=5)
    y = FLOOR
    for z in range(z0 + 2, z1 - 1, 4):
        S(x1 - 2, y + 1, z, "blast_furnace[facing=west,lit=true]")
        S(x1 - 2, y + 2, z, "blast_furnace[facing=west,lit=false]")
    for x in range(x0 + 4, x1 - 4, 5):
        S(x, y + 1, z0 + 2, "anvil[facing=east]"); S(x + 1, y + 1, z0 + 2, "smithing_table"); S(x + 2, y + 1, z0 + 2, "grindstone[face=floor,facing=north]")
        F.chest(w, C + x, y + 1, C + z1 - 2, "north", [("iron_ingot", 14), ("coal", 30), ("copper_ingot", 20), ("iron_chain", 4)], 60 + x)
    # chimneys with soul campfires (smoke rises through the roof)
    for x in range(x0 + 6, x1 - 4, 10):
        S(x, y + 1, (z0 + z1) // 2, "soul_campfire[facing=north,lit=true,signal_fire=false,waterlogged=false]")
        for yy in range(top + 1, top + 9):
            for (dx, dz) in ((-1, -1), (1, -1), (-1, 1), (1, 1), (0, -1), (0, 1), (-1, 0), (1, 0)):
                S(x + dx, yy, (z0 + z1) // 2 + dz, "deepslate_bricks")
        for yy in range(top, top + 9):
            S(x, yy, (z0 + z1) // 2, "air")
    hang_row(x0, z0, x1, z1, top, 7)
    flat_roof(x0, z0, x1, z1, top, garden=False)
    for x in range(x0 + 6, x1 - 4, 10):
        for yy in range(top, top + 9):
            S(x, yy, (z0 + z1) // 2, "air")

def gardens(x0, z0, x1, z1):
    claim(x0, z0, x1, z1); y = FLOOR
    crops = ["wheat[age=7]", "carrots[age=7]", "potatoes[age=7]", "beetroots[age=3]"]
    for x in range(x0, x1 + 1):
        for z in range(z0, z1 + 1):
            edge = x in (x0, x1) or z in (z0, z1)
            if edge:
                S(x, y, z, TRIM); S(x, y + 1, z, wall_post("deepslate_brick") if (x + z) % 6 else TRIM)
                continue
            if (z - z0) % 9 == 0:                                         # water channels
                S(x, y, z, "water"); continue
            if (x - x0) % 12 == 6:                                        # paths
                S(x, y, z, "deepslate_tiles"); continue
            S(x, y, z, "farmland[moisture=7]")
            S(x, y + 1, z, crops[((x - x0) // 12 + (z - z0) // 9) % 4])
    # froglight 'sun lamps' on posts (light 15 for the crops)
    for x in range(x0 + 6, x1, 12):
        for z in range(z0 + 4, z1, 9):
            for k in range(1, 6):
                S(x, y + k, z, wall_post())
            S(x, y + 6, z, "pearlescent_froglight[axis=y]")
    # glow-berry pergola along the north edge
    for x in range(x0 + 1, x1):
        S(x, y + 5, z0 + 1, f"{WOOD}_planks")
        if x % 2:
            S(x, y + 4, z0 + 1, "cave_vines[age=0,berries=true]"); S(x, y + 3, z0 + 1, "cave_vines_plant[berries=false]") if False else None
        if x % 5 == 0:
            for k in range(1, 5):
                S(x, y + k, z0 + 1, f"{WOOD}_fence")
    # fish pond + moss and azaleas in the south-west corner
    for x in range(x0 + 2, x0 + 9):
        for z in range(z1 - 8, z1 - 1):
            if math.hypot(x - x0 - 5, z - z1 + 5) < 3.6:
                S(x, y, z, "water"); S(x, y - 1, z, "water"); S(x, y + 1, z, "air")
            else:
                S(x, y, z, "moss_block"); S(x, y + 1, z, "azalea" if (x + z) % 4 == 0 else ("moss_carpet" if (x + z) % 2 else "air"))
    S(x0 + 5, y + 1, z1 - 5, "lily_pad")

def baths(x0, z0, x1, z1):
    top = shell(x0, z0, x1, z1, 10, "north")
    y = FLOOR
    for x in range(x0 + 3, x1 - 2):
        for z in range(z0 + 4, z1 - 3):
            edge = x in (x0 + 3, x1 - 3) or z in (z0 + 4, z1 - 4)
            S(x, y, z, "polished_deepslate" if edge else "water")
            if not edge:
                S(x, y - 1, z, "water"); S(x, y - 2, z, "dark_prismarine")
    for x in range(x0 + 3, x1 - 2, 4):
        for k in range(1, 10):
            S(x, y + k, z0 + 3, PIL); S(x, y + k, z1 - 3, PIL)
    for x in range(x0 + 2, x1 - 1, 3):
        S(x, y + 1, z1 - 1, st("polished_deepslate", "north"))
    F.chest(w, C + x0 + 1, y + 1, C + z1 - 1, "east", [("white_wool", 6), ("soap" if False else "white_dye", 4), ("honey_bottle", 3)], 70)
    hang_row(x0, z0, x1, z1, top, 6)
    hip_roof(x0, z0, x1, z1, top)

def watch(x0, z0, x1, z1):
    house(x0, z0, x1, z1, 4, "east", "flat", 91, lh=5)
    F.chest(w, C + x0 + 1, FLOOR + 1, C + z0 + 1, "east", [("arrow", 32), ("bow", 1), ("bread", 6), ("torch", 12)], 91)

# ======================================================================= city fabric
def city_fabric():
    y = FLOOR
    # plaza + rings
    for x in range(-104, 105):
        for z in range(-104, 105):
            d = rr(x, z)
            if d > 104:
                continue
            a = math.degrees(math.atan2(z, x)) % 360
            if d < 40:
                S(x, y, z, CHIS if (int(d) % 6 == 0 or int(a) % 45 < 2) else (TILE if int(d) % 2 else "polished_deepslate"))
            elif d < 46:
                S(x, y, z, TILE if (x + z) % 2 else "polished_deepslate")
            else:
                S(x, y, z, "deepslate_tiles" if (x * 7 + z * 3) % 11 else "cobbled_deepslate")
    for x in range(-3, 4):                                               # avenues
        for t in range(40, 104):
            for (a, b) in ((x, t), (x, -t), (t, x), (-t, x)):
                S(a, y, b, "polished_deepslate" if abs(x) == 3 else TILE)
    # moat ring r26..33 around the centrepiece, with 4 bridges on the avenues
    for x in range(-35, 36):
        for z in range(-35, 36):
            d = rr(x, z)
            on_axis = abs(x) <= 2 or abs(z) <= 2
            if 26 <= d < 33 and not on_axis:
                S(x, y, z, "water"); S(x, y - 1, z, "water"); S(x, y - 2, z, "dark_prismarine")
            elif (25 <= d < 26 or 33 <= d < 34.2) and not on_axis:
                S(x, y + 1, z, wall_post())
            elif 26 <= d < 33 and on_axis and (abs(x) == 2 or abs(z) == 2) and not (abs(x) <= 1 or abs(z) <= 1):
                S(x, y + 1, z, wall_post())
    # lamp posts along the avenues and around the plaza
    for t in range(48, 100, 10):
        for s in (-5, 5):
            for (a, b) in ((s, t), (s, -t), (t, s), (-t, s)):
                lamp_post(a, b)
    for a in range(0, 360, 30):
        x, z = round(38 * math.cos(math.radians(a + 15))), round(38 * math.sin(math.radians(a + 15)))
        lamp_post(x, z, h=4)

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tools")); import get_vanilla; JAR = get_vanilla.jar_path()  # MC 1.21.11 (the server version)
def vanilla_piece(path):
    """blocks of a vanilla structure template from the server jar: [(x, y, z), blockstate]; jigsaws -> their final state"""
    import zipfile, io, gzip, nbtlib
    f = nbtlib.File.parse(io.BytesIO(gzip.decompress(zipfile.ZipFile(JAR).read(path))))
    pal = []
    for p in f["palette"]:
        n = str(p["id"] if "id" in p else p["Name"]).replace("minecraft:", "")
        pr = p.get("properties", p.get("Properties"))
        if pr:
            n += "[" + ",".join(f"{k}={pr[k]}" for k in sorted(pr)) + "]"
        pal.append(n)
    out = []
    for b in f["blocks"]:
        n = pal[int(b["state"])]
        if n.startswith("jigsaw"):
            nb = b.get("nbt")
            n = str(nb["final_state"]).replace("minecraft:", "") if nb is not None and "final_state" in nb else "air"
        out.append((tuple(map(int, b["pos"])), n))
    return list(map(int, f["size"])), out

def silent_gate():
    """the vanilla ancient-city centrepiece (city_center_1: the reinforced-deepslate portal frame on its base with the
    hidden room), copied block for block from the game files. Its sculk sensor is swapped for chiseled deepslate (no sensors).
    The frame is unlit: reinforced deepslate can't hold a portal."""
    size, blocks = vanilla_piece("data/minecraft/structure/ancient_city/city_center/city_center_1.nbt")
    ox, oy, oz = -9, FLOOR - 1, -20                    # piece x 9 / z 20 on the city centre; piece y 1 = street level
    for (x, y, z), n in blocks:
        if n.startswith("sculk_sensor"):
            n = CHIS
        if n.startswith("structure_void"):
            continue
        S(x + ox, y + oy, z + oz, n)
    print("centrepiece:", size, len(blocks), "blocks")

def city_wall():
    y = FLOOR
    gates = [(0, 1), (0, -1), (1, 0), (-1, 0)]
    post_a = math.atan2(-150, -175)
    for x in range(-104, 105):
        for z in range(-104, 105):
            d = rr(x, z)
            if not (99.5 <= d < 103):
                continue
            if abs(x) <= 4 or abs(z) <= 4:
                continue                                                 # 4 gates on the avenues
            a = math.atan2(z, x)
            if abs((a - post_a + math.pi) % (2 * math.pi) - math.pi) < 0.022:
                continue                                                 # postern towards the vault
            for k in range(1, 7):
                S(x, y + k, z, wtex(x, y + k, z) if k < 6 else TRIM)
            if d > 102 and ((x * 3 + z * 5) % 4 < 2):
                S(x, y + 7, z, FULL["deepslate_brick"])
    for (gx, gz) in gates:                                               # gate towers + lintels
        for s in (-1, 1):
            cx, cz = gx * 101 + s * 7 * (gz != 0), gz * 101 + s * 7 * (gx != 0)
            for x in range(cx - 2, cx + 3):
                for z in range(cz - 2, cz + 3):
                    for k in range(1, 11):
                        S(x, y + k, z, PIL if (abs(x - cx) == 2 and abs(z - cz) == 2) else wtex(x, y + k, z))
            hip_roof(cx - 2, cz - 2, cx + 2, cz + 2, y + 10)
        for t in range(-4, 5):
            x, z = (t, gz * 101) if gz else (gx * 101, t)
            for dd in (-1, 0, 1):
                xx, zz = (x, z + dd) if gz else (x + dd, z)
                S(xx, y + 6, zz, TRIM); S(xx, y + 7, zz, FULL["deepslate_brick"])

def homes(target=30):
    n = 0; k = 0
    cands = []
    for _ in range(4000):
        sx, sz = rnd.choice([(9, 9), (11, 9), (9, 11), (11, 11), (13, 9), (9, 13)])
        cands.append((rnd.randint(-97, 88), rnd.randint(-97, 88), sx, sz))
    rnd.shuffle(cands)
    for (x0, z0, sx, sz) in cands:
        x1, z1 = x0 + sx - 1, z0 + sz - 1
        if not in_ring(x0 - 1, z0 - 1, x1 + 1, z1 + 1, 48, 97):
            continue
        if min(abs(x0), abs(x1)) <= 6 or min(abs(z0), abs(z1)) <= 6 or (x0 < 0 < x1) or (z0 < 0 < z1):
            continue                                                     # keep the avenues clear
        if not free(x0, z0, x1, z1, 2):
            continue
        cx, cz = (x0 + x1) / 2, (z0 + z1) / 2
        front = ("north" if cz > 0 else "south") if abs(cz) > abs(cx) else ("west" if cx > 0 else "east")   # face the centre
        house(x0, z0, x1, z1, rnd.choice([2, 2, 3]), front, "hip" if rnd.random() < 0.65 else "flat", 100 + k)
        n += 1; k += 1
        if n >= target:
            break
    print("homes:", n)
    return n

# ======================================================================= Descent Tower (bubble lifts) + bridge
TX, TZ = 8, 80          # tower centre (local); columns at (8, 78) up and (8, 82) down
def descent_tower():
    y0 = FLOOR; ytop = SURF
    x0, x1, z0, z1 = TX - 4, TX + 4, TZ - 4, TZ + 4
    claim(x0 - 2, z0 - 2, x1 + 2, z1 + 2)
    for y in range(y0 + 1, ytop + 1):
        for x in range(x0, x1 + 1):
            for z in range(z0, z1 + 1):
                edge = x in (x0, x1) or z in (z0, z1)
                corner = x in (x0, x1) and z in (z0, z1)
                band = (y - y0) % 16 == 0
                S(x, y, z, PIL if corner else (TRIM if band else (wtex(x, y, z) if edge else WALL)))
        if (y - y0) % 16 == 0:                                           # string-course corbels
            for x in range(x0, x1 + 1):
                S(x, y, z0 - 1, st("polished_deepslate", "north", "top")); S(x, y, z1 + 1, st("polished_deepslate", "south", "top"))
            for z in range(z0, z1 + 1):
                S(x0 - 1, y, z, st("polished_deepslate", "west", "top")); S(x1 + 1, y, z, st("polished_deepslate", "east", "top"))
    UP, DN = (TX, TZ - 2), (TX, TZ + 2)
    S(*(UP[0], y0, UP[1]), "soul_sand"); S(DN[0], y0, DN[1], "magma_block")
    for y in range(y0 + 1, ytop + 1):
        S(UP[0], y, UP[1], "bubble_column[drag=false]")
        S(DN[0], y, DN[1], "bubble_column[drag=true]")
        # glass faces on the west side so the bubbles can be seen from the city
        if y > y0 + 6 and y < ytop - 1:
            S(x0, y, UP[1], GLASS); S(x0, y, DN[1], GLASS)
            for x in range(x0 + 1, UP[0]):
                S(x, y, UP[1], GLASS); S(x, y, DN[1], GLASS)
    # ground-floor lobby on the east side, doors into both columns (doors hold the water back)
    for y in range(y0 + 1, y0 + 5):
        for x in range(TX + 1, x1):
            for z in range(z0 + 1, z1):
                S(x, y, z, "air")
    for x in range(TX + 1, x1):
        for z in range(z0 + 1, z1):
            S(x, y0, z, TILE)
    for (cx, cz), lab in ((UP, "UP"), (DN, "DOWN")):
        S(cx + 1, y0 + 1, cz, "dark_oak_door[facing=west,half=lower,hinge=left,open=false,powered=false]")
        S(cx + 1, y0 + 2, cz, "dark_oak_door[facing=west,half=upper,hinge=left,open=false,powered=false]")
    for (cx, cz) in (UP, DN):
        for yy in (y0 + 3, y0 + 4):
            S(cx + 1, yy, cz, TRIM)
    S(TX + 2, y0 + 4, TZ, "waxed_copper_lantern[hanging=true,waterlogged=false]")
    # tower door to the arrival court (east face)
    S(x1, y0 + 1, TZ, "dark_oak_door[facing=west,half=lower,hinge=left,open=false,powered=false]")
    S(x1, y0 + 2, TZ, "dark_oak_door[facing=west,half=upper,hinge=left,open=false,powered=false]")
    S(x1 + 1, y0 + 3, TZ - 1, "copper_wall_torch[facing=east]"); S(x1 + 1, y0 + 3, TZ + 1, "copper_wall_torch[facing=east]")
    S(x1 - 1, y0 + 4, TZ, "waxed_copper_chain[axis=y,waterlogged=false]") if False else None
    # top: platform floor at y SURF with holes = the water columns, guard walls, pavilion
    for x in range(x0, x1 + 1):
        for z in range(z0, z1 + 1):
            if (x, z) in (UP, DN):
                continue
            S(x, ytop, z, TILE)
    for (cx, cz) in (UP, DN):
        for (dx, dz) in ((-1, -1), (-1, 0), (-1, 1), (0, -1) if (cx, cz) == UP else (0, 1)):
            S(cx + dx, ytop + 1, cz + dz, wall_post())
    for x in range(x0, x1 + 1):                                          # parapet, open to the bridge (south)
        for z in range(z0, z1 + 1):
            if (x in (x0, x1) or z in (z0, z1)) and not (z == z1 and TX - 1 <= x <= TX + 1):
                S(x, ytop + 1, z, wall_post("deepslate_brick"))
    for (x, z) in ((x0, z0), (x1, z0), (x0, z1), (x1, z1)):
        for y in range(ytop + 1, ytop + 6):
            S(x, y, z, PIL)
    for x in range(x0, x1 + 1):
        for z in range(z0, z1 + 1):
            S(x, ytop + 6, z, f"{WOOD}_planks" if not (x in (x0, x1) or z in (z0, z1)) else TRIM)
    S(TX, ytop + 5, TZ, "waxed_copper_chain[axis=y,waterlogged=false]") if False else None
    S(TX + 2, ytop + 5, TZ, "waxed_copper_lantern[hanging=true,waterlogged=false]")
    hip_roof(x0, z0, x1, z1, ytop + 6)
    # signs
    S(TX + 2, ytop + 1, UP[1], "dark_oak_sign[rotation=4,waterlogged=false]") if False else None
    # bridge: tower south face -> rim (3 wide deck at SURF, railings, lantern posts, arch underneath)
    zb0 = z1 + 1
    zb1 = int(math.sqrt(RIM ** 2 - TX ** 2)) + 3
    for z in range(zb0, zb1 + 1):
        for x in range(TX - 1, TX + 2):
            S(x, ytop, z, TILE if x == TX else "polished_deepslate")
        S(TX - 2, ytop + 1, z, wall_post()); S(TX + 2, ytop + 1, z, wall_post())
        S(TX - 2, ytop, z, TRIM); S(TX + 2, ytop, z, TRIM)
        if (z - zb0) % 6 == 3:
            S(TX - 2, ytop + 2, z, SOUL); S(TX + 2, ytop + 2, z, SOUL)
        t = (z - zb0) / max(1, zb1 - zb0)
        sag = int(round(4 * math.sin(math.pi * t)))                       # arch rib below the deck
        for x in (TX - 1, TX + 1):
            for yy in range(ytop - 5 + sag, ytop):
                S(x, yy, z, "polished_deepslate_bricks" if False else WALL)
    # landing on the rim
    for x in range(TX - 5, TX + 6):
        for z in range(zb1, zb1 + 7):
            S(x, ytop, z, "polished_deepslate" if (x + z) % 2 else TILE)
    for (x, z) in ((TX - 5, zb1 + 6), (TX + 5, zb1 + 6)):
        lamp_post(x, z, y=ytop + 1, h=3)
    print("descent tower: columns", UP, DN, "y", y0, "->", ytop)

def arrival_court():
    claim(-12, 70, 28, 98)
    for x in range(-12, 28):
        for z in range(70, 98):
            if rr(x, z) < 99 and G(x, FLOOR + 1, z) == "air":
                S(x, FLOOR, z, "polished_deepslate" if (x + z) % 2 else TILE)
    watch(-12, 80, -4, 90)

# ======================================================================= aqueduct from the waterfall
def aqueduct(bx0, bz0):
    """waterfall from a crack in the dome (west) into a basin, then an arched aqueduct to the baths"""
    wx, wz = -262, 60
    roof_y = None
    for y in range(-50, 10):
        if G(wx, y, wz) != "air":
            roof_y = y; break
    roof_y = roof_y or -20
    for y in range(FLOOR + 1, roof_y):
        for dz in (-1, 0, 1):
            S(wx, y, wz + dz, "water")
    for x in range(wx - 4, wx + 5):
        for z in range(wz - 5, wz + 6):
            if math.hypot(x - wx, z - wz) < 5:
                S(x, FLOOR, z, "water"); S(x, FLOOR - 1, z, "water")
            elif math.hypot(x - wx, z - wz) < 6:
                S(x, FLOOR + 1, z, TRIM)
    # aqueduct channel at y -42 from the basin to the baths roof edge, on arches
    yc = FLOOR + 9
    x, z = wx + 6, wz
    tx, tz = bx0, bz0
    L = int(math.hypot(tx - x, tz - z))
    for i in range(L + 1):
        px = round(x + (tx - x) * i / L); pz = round(z + (tz - z) * i / L)
        if rr(px, pz) < 99.5 and i > L - 3:
            break
        S(px, yc, pz, "water"); S(px, yc - 1, pz, TRIM)
        S(px + (1 if abs(tz - z) > abs(tx - x) else 0), yc, pz + (0 if abs(tz - z) > abs(tx - x) else 1), WALL)
        S(px - (1 if abs(tz - z) > abs(tx - x) else 0), yc, pz - (0 if abs(tz - z) > abs(tx - x) else 1), WALL)
        if i % 8 == 0:
            for yy in range(FLOOR + 1, yc - 1):
                S(px, yy, pz, PIL)
        else:
            j = i % 8
            arch = int(round(3 * math.sin(math.pi * j / 8)))
            for yy in range(yc - 2 - (3 - arch), yc - 1):
                S(px, yy, pz, WALL)

# ======================================================================= the Warden Vault (shrieker only)
VX, VZ = -175, -150
def warden_vault():
    """sealed core 15x15x9 with ONE sculk shrieker (can_summon=true) on a sculk dais. No sensors.
    Shell outward from the core: 2 layers of wool on every side incl. floor and ceiling, then 2 layers of deepslate."""
    y0 = FLOOR - 4                                                       # sink the vault floor so the wool can go under it
    core = (VX - 7, y0 + 1, VZ - 7, VX + 7, y0 + 10, VZ + 7)
    def ring(k, b):
        B(core[0] - k, core[1] - k, core[2] - k, core[3] + k, core[4] + k, core[5] + k, b)
    ring(4, "deepslate_tiles"); ring(3, "polished_deepslate"); ring(2, "light_gray_wool"); ring(1, "white_wool")
    B(*core, "air")
    for x in range(core[0], core[3] + 1):                                # sculk floor + dais
        for z in range(core[2], core[5] + 1):
            S(x, y0 + 1, z, "sculk")
    for x in range(VX - 1, VX + 2):
        for z in range(VZ - 1, VZ + 2):
            S(x, y0 + 2, z, "sculk")
    S(VX, y0 + 3, VZ, "sculk_shrieker[can_summon=true,shrieking=false,waterlogged=false]")
    for (x, z) in ((VX - 6, VZ - 6), (VX + 6, VZ + 5), (VX - 5, VZ + 6)):
        S(x, y0 + 2, z, "sculk_vein[down=true,east=false,north=false,south=false,up=false,waterlogged=false,west=false]")
    # exterior: reinforced-deepslate corner piers, stepped roof, warning signs, causeway
    ox0, oz0, ox1, oz1 = core[0] - 4, core[2] - 4, core[3] + 4, core[5] + 4
    ytop = core[4] + 4
    for (x, z) in ((ox0, oz0), (ox1, oz0), (ox0, oz1), (ox1, oz1)):
        for y in range(FLOOR + 1, ytop + 3):
            S(x, y, z, "reinforced_deepslate")
    for k in range(4):
        for x in range(ox0 + k, ox1 - k + 1):
            for z in range(oz0 + k, oz1 - k + 1):
                if x in (ox0 + k, ox1 - k) or z in (oz0 + k, oz1 - k):
                    S(x, ytop + 1 + k, z, TILE if k % 2 else "polished_deepslate")
    S(VX, ytop + 5, VZ, CHIS)
    # causeway: carpet on a raised deepslate path from the postern in the city wall
    sx, sz = -76, -66
    L = int(math.hypot(ox1 - sx, oz1 - sz))
    for i in range(L + 6):
        px = round(sx + (ox1 + 2 - sx) * i / L); pz = round(sz + (oz1 + 2 - sz) * i / L)
        for dx in (-1, 0, 1):
            for dz in (-1, 0, 1):
                if G(px + dx, FLOOR + 1, pz + dz) == "air" and rr(px + dx, pz + dz) > 103:
                    S(px + dx, FLOOR, pz + dz, "polished_deepslate"); S(px + dx, FLOOR + 1, pz + dz, "light_gray_carpet")
    for (x, z, f) in ((ox1 + 1, oz1 - 3, "east"), (ox1 - 3, oz1 + 1, "south")):
        S(x, FLOOR + 3, z, f"{WOOD}_wall_sign[facing={f},waterlogged=false]")
    F.lectern(w, C + ox1 + 3, FLOOR + 1, C + oz1 + 3, "south",
              F.book("The Sleeper", "Keeper of Hollowmere",
                     ["Beneath this stone sleeps the Warden's call. The wool keeps it quiet.",
                      "Do not cut the wool. Do not step upon the shrieker. Four warnings, then it comes."]))
    claim(ox0, oz0, ox1, oz1)
    print("vault: shrieker at local", (VX, y0 + 3, VZ), "core", core)

# ======================================================================= build + render
def build():
    t0 = time.time()
    terrain()
    city_fabric(); silent_gate(); city_wall()
    descent_tower(); arrival_court()
    # civic buildings (rects checked inside the ring)
    plan = [(council, (-41, -85, -11, -63)), (archive, (-72, -62, -48, -38)), (temple, (-89, -32, -63, -6)),
            (market, (50, 8, 80, 40)), (inn, (10, 52, 30, 66)), (forge, (40, 46, 66, 68)),
            (gardens, (-46, 50, -8, 80)), (baths, (-76, 30, -52, 58))]
    for fn, r in plan:
        assert in_ring(*r, 46, 97), (fn.__name__, r)
        fn(*r)
    aqueduct(-76, 44)
    warden_vault()
    homes(30)
    print(f"build {time.time() - t0:.0f}s, palette {len(w.pal)}")
    return w

def colours():
    import render as Rn
    Rn.EXTRA[:0] = [("wheat", (196, 172, 84)), ("carrots", (72, 140, 48)), ("potatoes", (80, 146, 54)), ("beetroots", (96, 128, 52)),
                    ("oxidized_cut_copper", (80, 154, 128)), ("weathered_cut_copper", (108, 153, 110)), ("exposed_cut_copper", (161, 125, 103)),
                    ("cut_copper", (192, 107, 79)), ("copper_lantern", (160, 235, 150)), ("copper_wall_torch", (160, 235, 150)),
                    ("copper_chain", (120, 100, 80)), ("lightning_rod", (205, 115, 85)), ("pearlescent_froglight", (245, 225, 235)),
                    ("sculk_shrieker", (60, 80, 74)), ("sculk_vein", (20, 50, 58)), ("sculk", (13, 42, 50)),
                    ("reinforced_deepslate", (92, 100, 92)), ("soul_lantern", (110, 220, 230)), ("copper_wall_torch", (110, 220, 230)),
                    ("soul_campfire", (90, 210, 220)), ("soul_sand", (81, 62, 50)), ("bubble_column", (60, 110, 210)),
                    ("polished_basalt", (98, 97, 102)), ("smooth_basalt", (72, 72, 78)), ("cobbled_deepslate", (78, 78, 82)),
                    ("deepslate_tile", (58, 58, 62)), ("chiseled_deepslate", (54, 54, 58)), ("polished_deepslate", (86, 86, 90)),
                    ("cracked_deepslate", (64, 64, 66)), ("deepslate", (74, 74, 78)), ("pointed_dripstone", (134, 107, 92)),
                    ("verdant_froglight", (229, 244, 228)), ("moss", (89, 109, 45)), ("cave_vines", (90, 120, 40)),
                    ("glow_lichen", (110, 140, 120)), ("tuff", (108, 109, 102)), ("dark_prismarine", (51, 91, 75)),
                    ("bedrock", (40, 40, 40)), ("blast_furnace", (100, 100, 104)), ("chiseled_bookshelf", (150, 100, 60))]
    import showcase as S_
    return S_

VIEWS = {}
def view(f):
    VIEWS[f.__name__] = f; return f

def _r(name, x0, z0, x1, z1, marks=(), **kw):
    S_ = colours()
    kw["marks"] = [(C + mx, my, C + mz, lab) for (mx, my, mz, lab) in marks]
    S_.render(w, os.path.join(OUT, f"ac3d_{name}.png"), C + x0, C + z0, C + x1, C + z1, width=2200, height=1400, **kw)

@view
def overview():
    _r("overview", -300, -300, 300, 300, az=35, el=38, ycut=-14, ymin=-58,
       title="Hollowmere - the ancient city under the sinkhole (deepslate + copper; cavern roof removed)",
       sub="city ~210 across at y -50 in a 600-wide cavern; Silent Gate in the middle; Warden Vault to the north-west",
       marks=[(0, -22, 0, "the Silent Gate (unlit)"), (VX, -36, VZ, "Warden Vault"),
              (TX, -15, TZ, "Descent Tower (cut)"), (-262, -40, 60, "waterfall + aqueduct")])

@view
def tower():
    # slice through both water columns (x <= TX) and look from the east
    V0 = w.v.copy()
    w.v[C + TX + 1:, :, :] = 0
    try:
        _r("tower_section", -120, 20, TX, 150, az=90, el=8, ymin=-58,
           title="Descent Tower - cut through the two bubble columns",
           sub="soul sand (up) and magma (down) columns from the city floor y -50 to the surface y 71; bridge to the south rim",
           marks=[(TX, 80, TZ, "top platform + bridge"), (TX, -44, TZ - 2, "UP: soul sand"),
                  (TX, -44, TZ + 2, "DOWN: magma (sneak at the bottom)")])
    finally:
        w.v[:] = V0

@view
def tower_top():
    _r("tower_top", -30, 60, 45, 135, az=210, el=30, ymin=40,
       title="Top of the Descent Tower and the bridge from the south rim", sub="two holes in the platform floor: left = up column, right = down column")

@view
def gate():
    _r("gate", -45, -45, 45, 45, az=60, el=24, ycut=-16, ymin=-56, title="The portal - the vanilla ancient-city centrepiece, unlit",
       sub="copied block for block from the game's ancient_city/city_center structure; moat ring + four bridges around it")

@view
def homes_view():
    _r("homes", 5, -100, 100, -5, az=40, el=32, ycut=-16, ymin=-56, title="North-east quarter - homes",
       sub="deepslate town houses, gradient hip roofs with corbels and ridge lanterns, roof terraces")

@view
def homes_cut():
    _r("homes_cut", 5, -100, 100, -5, az=40, el=48, ycut=-47, ymin=-56, title="North-east quarter - cut through the ground floors",
       sub="beds, lived-in chests, tables, crafting, carpets, ladders up, soul lanterns on chains")

@view
def civic():
    _r("civic", -100, -100, -2, 2, az=315, el=30, ycut=-14, ymin=-56, title="North-west: Council House, Archive of Echoes, Hall of Silence",
       sub="viewed from the north-west")

@view
def civic_cut():
    _r("civic_cut", -100, -100, -2, 2, az=315, el=50, ycut=-44, ymin=-56, title="North-west - interiors (cut at y -44)",
       sub="council ring table, archive shelves + gallery, wool-hung temple with pews and altar")

@view
def south_east():
    _r("south_east", 2, 2, 100, 100, az=45, el=32, ycut=-14, ymin=-56, title="South-east: market hall, inn, forge", sub="stalls with empty counters for players")

@view
def south_west():
    _r("south_west", -100, 2, -2, 100, az=135, el=32, ycut=-14, ymin=-56, title="South-west: gardens + baths + aqueduct",
       sub="crops under froglight sun-lamps, glow-berry pergola, fish pond; baths fed by the aqueduct")

@view
def vault():
    V0 = w.v.copy()
    w.v[:, :, C + VZ + 1:] = np.where(np.arange(N)[:, None, None] < C - 120, 0, w.v[:, :, C + VZ + 1:])
    try:
        _r("vault_cut", VX - 30, VZ - 30, VX + 30, VZ + 30, az=20, el=22, ycut=-30, ymin=-62,
           title="Warden Vault - cut in half", sub="one sculk shrieker (can summon) on a sculk dais, 2 layers of wool all round (incl. floor + ceiling), deepslate outside; no door, no sensors",
           marks=[(VX, -52, VZ, "sculk shrieker")])
    finally:
        w.v[:] = V0

if __name__ == "__main__":
    build()
    want = sys.argv[1:] or list(VIEWS)
    for v in want:
        t = time.time(); VIEWS[v](); print(v, f"{time.time() - t:.0f}s")
