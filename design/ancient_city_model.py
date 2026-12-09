"""3D MODEL ONLY: a real vanilla ancient city (layout rebuilt from the game's jigsaw data, ancient_jigsaw.py) placed in
the cavern under the sinkhole and EDITED to the requirements:
  - intact: no degradation processors, ruined wall pieces swapped out for intact ones
  - sculk kept minimal: sensors, calibrated sensors and shriekers removed; catalysts -> chiseled deepslate;
    sculk blocks -> deepslate tiles except ~1 in 12 kept as accents; veins removed; no sculk-patch features
  - civilised + habitable: rooms under cover get beds, lived-in chests, tables, crafting/cooking, carpets;
    copper lanterns hung under cover and copper lamp posts in the open (deepslate + copper vibe)
  - vanilla portal centrepiece untouched (unlit)
  - Descent Tower (bubble columns to the surface) + bridge, Warden Vault (one shrieker, wool shell, no sensors)
Run: python3 design/ancient_city_model.py [seed] [views...]"""
import math, os, random, sys, time, collections
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import ancient_model as AM
import ancient_jigsaw as JG
import furn as F
from ancient_model import w, S, G, C, OUT

SEED = 3
SOLID_SKIP = ("air", "water", "lava", "carpet", "candle", "lantern", "torch", "sign", "banner", "button", "lever", "rail",
              "pressure_plate", "skull", "head", "pot", "vine", "lichen", "fire", "redstone_wire", "snow", "sculk_vein", "chain")
def full(b):
    n = b.split("[")[0]
    if any(k in n for k in SOLID_SKIP):
        return False
    if any(k in n for k in ("slab", "stairs", "wall", "fence", "pane", "bars", "door", "trapdoor", "ladder", "bed", "chest",
                             "barrel", "campfire", "anvil", "lectern", "table", "stand", "rod", "glass_pane", "candle", "skull")):
        return "slab" in n and "type=double" in b
    return True
def walk_floor(b):
    n = b.split("[")[0]
    return n not in ("air", "water", "lava") and not any(k in n for k in ("carpet", "candle", "lantern", "torch", "sign", "banner",
                                                                         "fire", "redstone_wire", "vine", "lichen", "button", "lever",
                                                                         "rail", "pressure_plate", "fence", "wall", "pane", "bars"))
def is_air(b): return b.split("[")[0] in ("air", "cave_air")

STATS = collections.Counter()

def edit_state(s, x, y, z):
    n = s.split("[")[0]
    if n in ("sculk_sensor", "calibrated_sculk_sensor", "sculk_shrieker", "sculk_vein"):
        STATS["sculk_removed"] += 1; return "air"
    if n == "sculk_catalyst":
        STATS["catalyst"] += 1; return "chiseled_deepslate"
    if n == "sculk":
        if ((x * 73856093) ^ (y * 19349663) ^ (z * 83492791)) % 12 == 0:
            STATS["sculk_kept"] += 1; return s
        STATS["sculk_tiled"] += 1; return "deepslate_tiles"
    if n == "cracked_deepslate_bricks":
        return "deepslate_bricks"
    if n == "cracked_deepslate_tiles":
        return "deepslate_tiles"
    return s

def place_city(seed, edits=True):
    ps = JG.generate(seed)          # the exact vanilla layout for this seed
    if edits:                       # ruined wall pieces -> their intact twins (same size, same joints)
        for p in ps:
            if "/ruined_" in p["name"]:
                alt = p["name"].replace("/ruined_", "/intact_")
                try:
                    t = JG.template("minecraft:" + alt)
                except KeyError:
                    alt = "ancient_city/walls/intact_corner_wall_1"; t = JG.template("minecraft:" + alt)
                p["t"] = [t]; p["name"] = alt; STATS["walls_restored"] += 1
    t0 = time.time()
    # beard_box: the game carves each piece's box; our cavern is open, so just clear the floor bumps inside the boxes
    for p in ps:
        x0, y0, z0, x1, y1, z1 = p["box"]
        w.v[C + x0:C + x1 + 1, (max(y0, -50)) + 64:y1 + 65, C + z0:C + z1 + 1] = 0
    n = 0
    for p in ps:
        for (x, y, z, s, nb) in JG.blocks(p):
            if edits:
                s = edit_state(s, x, y, z)
            S(x, y, z, s); n += 1
            if nb is not None and s.split("[")[0] in ("chest", "trapped_chest", "barrel") and "LootTable" in nb:
                w.be[(C + x, y, C + z)] = ("minecraft:" + s.split("[")[0], {"LootTable": nb["LootTable"]})
    drop_floating(ps)
    # foundations: fill under any floating floor down to the cavern floor (the game's 'beard')
    print(f"city seed {seed}: {len(ps)} pieces, {n} blocks, {time.time() - t0:.0f}s", dict(STATS))
    return ps

def drop_floating(ps):
    """the game degrades/beards these away; our intact copy can leave a few blocks hanging in the air -> remove
    solid groups in the city boxes that touch neither the cavern floor nor another supported block"""
    x0 = min(p["box"][0] for p in ps); x1 = max(p["box"][3] for p in ps)
    z0 = min(p["box"][2] for p in ps); z1 = max(p["box"][5] for p in ps)
    sub = w.v[C + x0:C + x1 + 1, -51 + 64:-15 + 64, C + z0:C + z1 + 1]
    solid = sub != 0
    reach = np.zeros_like(solid); reach[:, 0, :] = solid[:, 0, :]
    while True:
        g = reach.copy()
        g[1:] |= reach[:-1]; g[:-1] |= reach[1:]; g[:, 1:] |= reach[:, :-1]; g[:, :-1] |= reach[:, 1:]
        g[:, :, 1:] |= reach[:, :, :-1]; g[:, :, :-1] |= reach[:, :, 1:]
        g &= solid
        if (g == reach).all():
            break
        reach = g
    bad = solid & ~reach
    print("floating blocks removed:", int(bad.sum()))
    sub[bad] = 0

# ------------------------------------------------------------------ habitability edits
LIVED = AM.LIVED
def cover_height(x, y, z, maxh=7):
    for k in range(2, maxh):
        if not is_air(G(x, y + k, z)):
            return k
    return None

def furnish(ps, seed=5):
    """beds / chests / tables / crafting / carpets in covered rooms of the structure pieces (not walls/centre)"""
    rnd = random.Random(seed)
    placed = collections.Counter()
    for p in ps:
        if not p["name"].startswith("ancient_city/structures/"):
            continue
        x0, y0, z0, x1, y1, z1 = p["box"]
        # candidate cells: walkable floor, 2 air above, covered within 7, wall on one side
        cells = []
        for x in range(x0, x1 + 1):
            for z in range(z0, z1 + 1):
                for y in range(y0, y1):
                    if walk_floor(G(x, y, z)) and is_air(G(x, y + 1, z)) and is_air(G(x, y + 2, z)):
                        ch = cover_height(x, y + 1, z)
                        if ch is None:
                            continue
                        walls = [d for d, (dx, dz) in (("north", (0, -1)), ("south", (0, 1)), ("west", (-1, 0)), ("east", (1, 0)))
                                 if full(G(x + dx, y + 1, z + dz))]
                        open_n = sum(1 for (dx, dz) in ((0, -1), (0, 1), (-1, 0), (1, 0))
                                     if is_air(G(x + dx, y + 1, z + dz)) and is_air(G(x + dx, y + 2, z + dz)) and walk_floor(G(x + dx, y, z + dz)))
                        cells.append((x, y, z, walls, open_n, ch))
        if not cells:
            continue
        rnd.shuffle(cells)
        used = set(); k = 0
        budget = max(2, len(cells) // 9)
        for (x, y, z, walls, open_n, ch) in cells:
            if k >= budget:
                break
            if not walls or open_n < 2 or (x, z) in used or any((x + dx, z + dz) in used for dx in (-1, 0, 1) for dz in (-1, 0, 1)):
                continue
            wall = walls[0]; face = AM.OPP[wall]
            dx, dz = AM.D[face]
            kind = ["bed", "chest", "table", "craft", "barrel", "bed", "chest", "shelf"][k % 8]
            if kind == "bed":
                # head against the wall, foot one step out; need the foot cell free and open
                fx, fz = x + dx, z + dz
                if not (is_air(G(fx, y + 1, fz)) and walk_floor(G(fx, y, fz)) and is_air(G(fx, y + 2, fz))):
                    continue
                S(x, y + 1, z, f"cyan_bed[facing={wall},occupied=false,part=head]")
                S(fx, y + 1, fz, f"cyan_bed[facing={wall},occupied=false,part=foot]")
                used |= {(x, z), (fx, fz)}
            elif kind == "chest":
                F.chest(w, C + x, y + 1, C + z, face, LIVED[rnd.randrange(len(LIVED))], rnd.randrange(999))
                used.add((x, z))
            elif kind == "barrel":
                F.chest(w, C + x, y + 1, C + z, face, [("glow_berries", 10), ("bread", 5), ("dried_kelp", 12)], rnd.randrange(999), kind="barrel")
                used.add((x, z))
            elif kind == "table":
                S(x, y + 1, z, "spruce_fence"); S(x, y + 2, z, "spruce_pressure_plate[powered=false]")
                used.add((x, z))
            elif kind == "craft":
                S(x, y + 1, z, rnd.choice(["crafting_table", "smoker[facing=%s,lit=false]" % face, "furnace[facing=%s,lit=false]" % face,
                                           "loom[facing=%s]" % face, "cartography_table"]))
                used.add((x, z))
            else:
                S(x, y + 1, z, "bookshelf"); used.add((x, z))
            placed[kind] += 1; k += 1
        # a rug of carpet on remaining covered open floor cells
        for (x, y, z, walls, open_n, ch) in cells:
            if (x, z) not in used and is_air(G(x, y + 1, z)) and rnd.random() < 0.35 and full(G(x, y, z)):
                S(x, y + 1, z, "cyan_carpet" if (x + z) % 4 else "orange_carpet"); placed["carpet"] += 1
    print("furnish:", dict(placed))

def lights(ps):
    """copper lanterns: hung under full-block cover, lamp posts in open plazas (spacing ~9)"""
    got = 0; posts = 0
    boxes = [p["box"] for p in ps]
    def in_city(x, z):
        return any(b[0] - 3 <= x <= b[3] + 3 and b[2] - 3 <= z <= b[5] + 3 for b in boxes)
    taken = []
    x0 = min(p["box"][0] for p in ps); x1 = max(p["box"][3] for p in ps)
    z0 = min(p["box"][2] for p in ps); z1 = max(p["box"][5] for p in ps)
    for x in range(x0, x1 + 1, 3):
        for z in range(z0, z1 + 1, 3):
            col = w.v[C + x, :, C + z]
            for y in range(-51, -20):
                if not (walk_floor(G(x, y, z)) and is_air(G(x, y + 1, z)) and is_air(G(x, y + 2, z))):
                    continue
                if any(abs(x - a) < 9 and abs(z - b) < 9 and abs(y - c) < 4 for a, b, c in taken):
                    continue
                ch = cover_height(x, y + 1, z, 9)
                if ch is not None and ch >= 3 and full(G(x, y + 1 + ch, z)):
                    S(x, y + ch, z, "waxed_copper_lantern[hanging=true,waterlogged=false]")
                    taken.append((x, z, y)); got += 1
                elif ch is None and in_city(x, z) and not any(abs(x - a) < 13 and abs(z - b) < 13 for a, b, c in taken):
                    around = all(walk_floor(G(x + dx, y, z + dz)) and is_air(G(x + dx, y + 1, z + dz))
                                 for dx in (-1, 0, 1) for dz in (-1, 0, 1))
                    if around:
                        S(x, y + 1, z, AM.wall_post("polished_deepslate")); S(x, y + 2, z, AM.wall_post("polished_deepslate"))
                        S(x, y + 3, z, "waxed_copper_lantern[hanging=false,waterlogged=false]")
                        taken.append((x, z, y)); posts += 1
                break
    print("lights: hanging", got, "posts", posts)

def tower_spot(ps):
    """least-built 9x9 spot inside the oculus (r <= 78) for the Descent Tower"""
    best = None
    for tx in range(-74, 75, 2):
        for tz in range(-74, 75, 2):
            if math.hypot(tx, tz) > 76 or math.hypot(tx, tz) < 40 or tz < 30:
                continue
            blk = np.count_nonzero(w.v[C + tx - 6:C + tx + 7, -50 + 64:-30 + 64, C + tz - 6:C + tz + 7])
            if best is None or blk < best[0]:
                best = (blk, tx, tz)
    return best[1], best[2]

def place_tower(ps):
    tx, tz = tower_spot(ps)
    AM.TX, AM.TZ = tx, tz
    # clear the footprint + a lobby path to the east and the bridge line to the rim (south) above the city
    w.v[C + tx - 5:C + tx + 6, -50 + 64:-30 + 64, C + tz - 5:C + tz + 6] = 0
    for x in range(tx + 5, tx + 9):
        for z in range(tz - 1, tz + 2):
            for y in range(-50, -46):
                S(x, y, z, "air")
            S(x, -51, z, "polished_deepslate")
    # bridge toward the nearest rim: rotate the tower model's south bridge only works for south; pick a spot with
    # the bridge running south (tz > 0 side preferred by the search below)
    AM.descent_tower()
    print("Descent Tower at", (tx, tz))
    return tx, tz

def vault_path(ps):
    """carpeted causeway from the vault to the city's nearest walkable edge"""
    vx, vz = AM.VX, AM.VZ
    ox1, oz1 = vx + 11, vz + 11
    L = int(math.hypot(ox1, oz1))
    for i in range(L):
        t = i / L
        px = round(ox1 + (0 - ox1) * t); pz = round(oz1 + (0 - oz1) * t)
        if not is_air(G(px, -50, pz)) and not G(px, -50, pz).startswith("light_gray_carpet"):
            break
        for dx in (-1, 0, 1):
            for dz in (-1, 0, 1):
                if is_air(G(px + dx, -50, pz + dz)):
                    S(px + dx, -51, pz + dz, "polished_deepslate"); S(px + dx, -50, pz + dz, "light_gray_carpet")

def build(seed=SEED, edits=True):
    t0 = time.time()
    AM.terrain()
    # keep the rock pillars out of the city footprint
    ps = place_city(seed, edits)
    if edits:
        furnish(ps); lights(ps)
        place_tower(ps)
        AM.warden_vault(); vault_path(ps)
    print(f"build {time.time() - t0:.0f}s")
    return ps

# ------------------------------------------------------------------ views
VIEWS = {}
def view(f): VIEWS[f.__name__] = f; return f
def _r(name, x0, z0, x1, z1, marks=(), **kw):
    S_ = AM.colours()
    kw["marks"] = [(C + mx, my, C + mz, lab) for (mx, my, mz, lab) in marks]
    S_.render(w, os.path.join(OUT, f"acv_{name}.png"), C + x0, C + z0, C + x1, C + z1, width=2200, height=1400, **kw)

@view
def overview():
    _r("overview", -125, -125, 125, 125, az=35, el=40, ycut=-17, ymin=-56,
       title="Hollowmere - a real ancient-city layout, edited (cavern roof removed)",
       sub="vanilla jigsaw layout from the game data; intact, sculk minimal, furnished + lit (copper); Descent Tower + Warden Vault added",
       marks=[(0, -30, 0, "portal (vanilla centrepiece)"), (AM.TX, -25, AM.TZ, "Descent Tower (cut)")])

@view
def wide():
    _r("wide", -300, -300, 300, 300, az=35, el=40, ycut=-17, ymin=-56,
       title="Hollowmere in its cavern", sub="Warden Vault to the north-west, outside the city",
       marks=[(AM.VX, -36, AM.VZ, "Warden Vault"), (0, -30, 0, "portal")])

@view
def centre():
    _r("centre", -45, -45, 45, 45, az=60, el=28, ycut=-17, ymin=-56, title="Centre: the vanilla portal and its walls", sub="unlit; copper lamps added around it")

@view
def quarter_ne():
    _r("quarter_ne", 0, -115, 115, 0, az=40, el=34, ycut=-17, ymin=-56, title="North-east quarter", sub="vanilla buildings kept intact; copper lanterns + lamp posts")

@view
def quarter_sw():
    _r("quarter_sw", -115, 0, 0, 115, az=220, el=34, ycut=-17, ymin=-56, title="South-west quarter (from the south-west)", sub="")

@view
def cut_ne():
    _r("cut_ne", 0, -115, 115, 0, az=40, el=55, ycut=-46, ymin=-56, title="North-east quarter - cut at y -46 (interiors)",
       sub="beds, lived-in chests, tables, crafting, carpets in the covered rooms")

@view
def cut_sw():
    _r("cut_sw", -115, 0, 0, 115, az=220, el=55, ycut=-46, ymin=-56, title="South-west quarter - cut at y -46 (interiors)", sub="")

@view
def tower():
    V0 = w.v.copy()
    w.v[C + AM.TX + 1:, :, :] = 0
    try:
        _r("tower", AM.TX - 130, AM.TZ - 60, AM.TX, AM.TZ + 70, az=90, el=8, ymin=-58,
           title="Descent Tower - cut through the two bubble columns", sub="soul sand (up) and magma (down) from the city floor y -50 to the surface y 71")
    finally:
        w.v[:] = V0

@view
def vault():
    V0 = w.v.copy()
    w.v[:, :, C + AM.VZ + 1:] = np.where(np.arange(w.v.shape[0])[:, None, None] < C - 120, 0, w.v[:, :, C + AM.VZ + 1:])
    try:
        _r("vault", AM.VX - 30, AM.VZ - 30, AM.VX + 30, AM.VZ + 30, az=20, el=22, ycut=-30, ymin=-62,
           title="Warden Vault - cut in half", sub="one sculk shrieker (can summon), wool shell all round, no door, no sensors",
           marks=[(AM.VX, -52, AM.VZ, "sculk shrieker")])
    finally:
        w.v[:] = V0

if __name__ == "__main__":
    args = sys.argv[1:]
    seed = int(args.pop(0)) if args and args[0].isdigit() else SEED
    raw = "raw" in args
    if raw:
        args.remove("raw")
        AM.terrain(); place_city(seed, edits=False)
        _r("raw", -150, -150, 150, 150, az=35, el=40, ycut=-17, ymin=-56, title=f"Vanilla ancient city layout (seed {seed}), as the game would build it",
           sub="before edits (no degradation applied)")
    else:
        build(seed)
        for v in (args or list(VIEWS)):
            t = time.time(); VIEWS[v](); print(v, f"{time.time() - t:.0f}s")
