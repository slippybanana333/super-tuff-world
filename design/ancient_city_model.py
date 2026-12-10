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

SEED = 5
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
    # vanilla layout for this seed, with the ruin-shaped buildings left out of the pool (whole buildings take their place)
    ps = JG.generate(seed, exclude=("structures/tall_ruin", "structures/medium_ruin", "structures/small_ruin", "structures/large_ruin") if edits else ())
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

PASS = ("air", "cave_air", "carpet", "candle", "torch", "sign", "button", "pressure_plate", "rail", "vine", "lichen",
        "sculk_vein", "short_grass", "fern", "redstone_wire", "snow")
def passable(b):
    n = b.split("[")[0]
    if n in ("air", "cave_air"):
        return True
    return any(k in n for k in PASS[2:]) and "pressure_plate" not in n or n.endswith("_carpet")
def standable(x, y, z):
    """feet at y+1: solid-ish floor at y, two passable cells above"""
    return walk_floor(G(x, y, z)) and passable(G(x, y + 1, z)) and passable(G(x, y + 2, z))

def walk(start, area, ylo=-52, yhi=-18):
    """BFS over standable cells (floor y): 4-neighbours, step up/down 1 (with headroom). -> set of (x, y, z)"""
    x0, z0, x1, z1 = area
    seen = {start}; q = collections.deque([start])
    while q:
        x, y, z = q.popleft()
        for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            nx, nz = x + dx, z + dz
            if not (x0 <= nx <= x1 and z0 <= nz <= z1):
                continue
            for dy in (0, 1, -1):
                ny = y + dy
                if (nx, ny, nz) in seen or not (ylo <= ny <= yhi):
                    continue
                if dy == 1 and not passable(G(x, y + 3, z)):
                    continue
                if dy == -1 and not passable(G(nx, ny + 3, nz)):
                    continue
                if standable(nx, ny, nz):
                    seen.add((nx, ny, nz)); q.append((nx, ny, nz)); break
    return seen

def city_area(ps, pad=12):
    return (min(p["box"][0] for p in ps) - pad, min(p["box"][2] for p in ps) - pad,
            max(p["box"][3] for p in ps) + pad, max(p["box"][5] for p in ps) + pad)

def walk_report(ps, start, label=""):
    R = walk(start, city_area(ps))
    pieces = [p for p in ps if p["name"].startswith("ancient_city/structures/") and "pillar" not in p["name"] and "statue" not in p["name"]]
    miss = []
    for p in pieces:
        x0, y0, z0, x1, y1, z1 = p["box"]
        if not any(x0 <= x <= x1 and z0 <= z <= z1 and y0 - 1 <= y <= y1 for (x, y, z) in R):
            miss.append(p["name"].split("/")[-1] + str(p["box"][:3]))
    print(f"walk {label}: {len(R)} cells reachable; structures unreachable: {len(miss)} {miss[:6]}")
    return R, miss

HOME_CHESTS = [[("bread", 7), ("cooked_cod", 4), ("glow_berries", 14), ("candle", 4), ("torch", 12)],
               [("baked_potato", 6), ("dried_kelp", 11), ("paper", 9), ("book", 3), ("feather", 4), ("ink_sac", 2)],
               [("wheat_seeds", 16), ("bone_meal", 8), ("carrot", 10), ("cyan_wool", 6), ("orange_wool", 4)],
               [("coal", 18), ("iron_ingot", 5), ("copper_ingot", 12), ("flint_and_steel", 1), ("shears", 1)],
               [("mushroom_stew", 2), ("brown_mushroom", 9), ("red_mushroom", 6), ("glass_bottle", 5), ("honey_bottle", 2)],
               [("string", 9), ("leather", 6), ("white_wool", 8), ("lead", 2), ("name_tag", 1)],
               [("stone_pickaxe", 1), ("stone_axe", 1), ("cobbled_deepslate", 40), ("ladder", 8), ("oak_planks", 24)],
               [("amethyst_shard", 5), ("echo_shard", 1), ("spyglass", 1), ("map", 1), ("compass", 1)]]
PANTRY = [("glow_berries", 22), ("bread", 9), ("dried_kelp_block", 3), ("cooked_mutton", 6), ("potato", 18), ("beetroot", 12)]

def enclosed(x, y, z, reach=6, need=6):
    """walls (full blocks at head height) within `reach` in at least `need` of the 8 directions"""
    k = 0
    for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (1, -1), (-1, 1), (-1, -1)):
        for i in range(1, reach + 1):
            if full(G(x + dx * i, y + 2, z + dz * i)):
                k += 1; break
    return k >= need

def rooms_of(p):
    """covered standable cells of a structure piece, split into same-level 4-connected rooms"""
    x0, y0, z0, x1, y1, z1 = p["box"]
    cells = set()
    for x in range(x0, x1 + 1):
        for z in range(z0, z1 + 1):
            for y in range(y0, y1 - 1):
                if standable(x, y, z) and (cover_height(x, y + 1, z) is not None or enclosed(x, y, z)):
                    cells.add((x, y, z))
    out = []
    while cells:
        c0 = cells.pop(); comp = {c0}; q = [c0]
        while q:
            x, y, z = q.pop()
            for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                n = (x + dx, y, z + dz)
                if n in cells:
                    cells.remove(n); comp.add(n); q.append(n)
        out.append(comp)
    return out

def connected(cells):
    if not cells:
        return True
    c0 = next(iter(cells)); seen = {c0}; q = [c0]
    while q:
        x, y, z = q.pop()
        for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            n = (x + dx, y, z + dz)
            if n in cells and n not in seen:
                seen.add(n); q.append(n)
    return len(seen) == len(cells)

def furnish(ps, seed=5):
    """lived-in homes: every covered room of a vanilla building gets a kit against its walls; nothing may cut a room
    in two or stand in a doorway (a cell with an open neighbour outside the room)"""
    rnd = random.Random(seed)
    placed = collections.Counter(); nrooms = 0
    for p in ps:
        if not p["name"].startswith("ancient_city/structures/"):
            continue
        for room in rooms_of(p):
            if len(room) < 6:
                continue
            nrooms += 1
            free = set(room); reserved = set()
            def door(c):
                x, y, z = c
                for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    n = (x + dx, y, z + dz)
                    if n not in room and any(standable(x + dx, y + dy, z + dz) for dy in (-1, 0, 1)):
                        return True
                return False
            def wall_dirs(c):
                x, y, z = c
                return [d for d, (dx, dz) in AM.D.items() if full(G(x + dx, y + 1, z + dz)) and full(G(x + dx, y + 2, z + dz))]
            def take(cs):
                if any(c not in free or c in reserved or door(c) for c in cs):
                    return False
                rest = free - set(cs)
                if not connected(rest):
                    return False
                free.difference_update(cs); return True
            def spot():
                cand = [c for c in free if c not in reserved and wall_dirs(c) and not door(c)]
                rnd.shuffle(cand)
                for c in cand:
                    wd = wall_dirs(c)[0]; face = AM.OPP[wd]; dx, dz = AM.D[face]
                    front = (c[0] + dx, c[1], c[2] + dz)
                    if front in free:
                        yield c, wd, face, front
            area = len(room)
            kit = ["bed"] * max(1, min(4, area // 14)) + ["chest", "craft", "cook", "table", "barrel", "shelf", "plant"]
            if area > 40:
                kit += ["chest", "table", "lectern", "plant"]
            for item in kit:
                for c, wd, face, front in spot():
                    x, y, z = c
                    if item == "bed":
                        if not take([c, front]):
                            continue
                        col = rnd.choice(["cyan", "light_blue", "orange", "white", "gray"])
                        S(x, y + 1, z, f"{col}_bed[facing={wd},occupied=false,part=head]")
                        S(front[0], y + 1, front[2], f"{col}_bed[facing={wd},occupied=false,part=foot]")
                    elif item == "table":
                        if not take([c]):
                            continue
                        S(x, y + 1, z, "spruce_fence[east=false,north=false,south=false,waterlogged=false,west=false]")
                        S(x, y + 2, z, "spruce_pressure_plate[powered=false]")
                        # chair in front of the table, back turned away from it
                        if take([front]):
                            S(front[0], y + 1, front[2], f"spruce_stairs[facing={face},half=bottom,shape=straight,waterlogged=false]")
                    else:
                        if not take([c]):
                            continue
                        if item == "chest":
                            F.chest(w, C + x, y + 1, C + z, face, HOME_CHESTS[rnd.randrange(len(HOME_CHESTS))], rnd.randrange(999))
                        elif item == "barrel":
                            F.chest(w, C + x, y + 1, C + z, face, PANTRY, rnd.randrange(999), kind="barrel")
                        elif item == "craft":
                            S(x, y + 1, z, rnd.choice(["crafting_table", "cartography_table", "fletching_table", "smithing_table"]))
                        elif item == "cook":
                            S(x, y + 1, z, rnd.choice([f"smoker[facing={face},lit=false]", f"furnace[facing={face},lit=false]",
                                                       f"blast_furnace[facing={face},lit=false]"]))
                        elif item == "shelf":
                            S(x, y + 1, z, "bookshelf")
                            if passable(G(x, y + 2, z)) and full(G(x + AM.D[wd][0], y + 2, z + AM.D[wd][1])):
                                S(x, y + 2, z, "bookshelf")
                        elif item == "lectern":
                            S(x, y + 1, z, f"lectern[facing={face},has_book=false,powered=false]")
                        elif item == "plant":
                            S(x, y + 1, z, rnd.choice(["potted_fern", "potted_azalea_bush", "potted_red_mushroom", "potted_crimson_roots"]))
                    reserved.add(front); placed[item] += 1
                    break
            # rug: carpet on the free floor that is a full block
            for (x, y, z) in free:
                if full(G(x, y, z)) and passable(G(x, y + 1, z)) and is_air(G(x, y + 1, z)):
                    S(x, y + 1, z, "cyan_carpet" if (x + z) % 5 else "orange_carpet"); placed["carpet"] += 1
    print("furnish:", nrooms, "rooms", dict(placed))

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


# ------------------------------------------------------------------ whole houses (user: "undone walls and no roofs")
HOUSE_KINDS = ("structures/barracks", "structures/chamber_1", "structures/chamber_2", "structures/chamber_3", "structures/ice_box_1")
ROOF_GRAD = ("waxed_cut_copper", "waxed_exposed_cut_copper", "waxed_weathered_cut_copper", "waxed_oxidized_cut_copper")
STATS_H = collections.Counter()

def _set_if_air(x, y, z, b):
    if is_air(G(x, y, z)):
        S(x, y, z, b); return True
    return False

def house_up(p):
    """close the walls of a vanilla ancient-city building along its piece box, put a deepslate ceiling over it and a
    hipped copper roof (weathering gradient, hip lines, ridge cap, corbels, lightning-rod finial) on top.
    Only air is ever written, so the vanilla building inside stays as it is; real openings stay as doors."""
    x0, y0, z0, x1, y1, z1 = p["box"]
    f = y0                                                     # the piece's floor layer
    top = f
    for x in range(x0, x1 + 1):
        for z in range(z0, z1 + 1):
            for y in range(y1, f, -1):
                if not is_air(G(x, y, z)):
                    top = max(top, y); break
    eave = max(top + 1, f + 5)
    ring = [(x, z0, 0, -1) for x in range(x0, x1 + 1)] + [(x, z1, 0, 1) for x in range(x0, x1 + 1)]
    ring += [(x0, z, -1, 0) for z in range(z0 + 1, z1)] + [(x1, z, 1, 0) for z in range(z0 + 1, z1)]
    corner = lambda x, z: x in (x0, x1) and z in (z0, z1)
    # doors: wall cells with a floor and 2 free cells, open to a standable cell outside -> runs per side
    def is_door(x, z, dx, dz):
        if corner(x, z):
            return False
        for fy in (f, f + 1, f - 1):
            if standable(x, fy, z) and any(standable(x + dx, fy + d, z + dz) or standable(x + 2 * dx, fy + d, z + 2 * dz)
                                           for d in (-1, 0, 1)) and any(standable(x - dx, fy + d, z - dz) for d in (-1, 0, 1)):
                return fy
        return None
    doors = {}
    for side in ((0, -1), (0, 1), (-1, 0), (1, 0)):
        cells = [(x, z) for (x, z, dx, dz) in ring if (dx, dz) == side]
        run = []
        for c in cells + [None]:
            fy = is_door(c[0], c[1], *side) if c is not None else None
            if fy is not None:
                run.append((c[0], c[1], fy)); continue
            if run:
                keep = run if len(run) <= 3 else run[len(run) // 2 - 1:len(run) // 2 + 1]
                for (a, b, fy_) in keep:
                    doors[(a, b)] = fy_
                run = []
    for (x, z, dx, dz) in ring:
        along = x - x0 + z - z0
        for y in range(f + 1, eave):
            if (x, z) in doors and y <= doors[(x, z)] + 2:
                continue
            if corner(x, z):
                b = "polished_deepslate"
            elif y == eave - 1:
                b = "deepslate_tiles"
            elif y in (f + 2, f + 3) and along % 4 == 2 and (x, z) not in doors and eave - f >= 5:
                b = "tinted_glass"
            else:
                b = "deepslate_bricks"
            STATS_H["wall"] += _set_if_air(x, y, z, b)
    for x in range(x0, x1 + 1):                                # ceiling (lanterns hang from it)
        for z in range(z0, z1 + 1):
            STATS_H["ceiling"] += _set_if_air(x, eave, z, "deepslate_tiles")
    # hipped roof: ring k at y = eave + k over the box grown by 1 (overhang)
    ax0, ax1, az0, az1 = x0 - 1, x1 + 1, z0 - 1, z1 + 1
    K = (min(ax1 - ax0, az1 - az0) + 1) // 2
    for k in range(K + 1):
        xa, xb, za, zb = ax0 + k, ax1 - k, az0 + k, az1 - k
        if xa > xb or za > zb:
            break
        y = eave + k
        mat = ROOF_GRAD[min(3, k * 4 // max(1, K))]
        if xb - xa <= 1 or zb - za <= 1:                       # last strip: ridge
            for x in range(xa, xb + 1):
                for z in range(za, zb + 1):
                    STATS_H["roof"] += _set_if_air(x, y, z, mat)
                    _set_if_air(x, y + 1, z, ROOF_GRAD[3] + "_slab[type=bottom,waterlogged=false]")
            cx_, cz_ = (xa + xb) // 2, (za + zb) // 2
            _set_if_air(cx_, y + 2, cz_, "lightning_rod[facing=up,powered=false,waterlogged=false]")
            break
        for x in range(xa, xb + 1):
            for z in range(za, zb + 1):
                if xa < x < xb and za < z < zb:
                    continue
                if (x in (xa, xb)) and (z in (za, zb)):
                    b = mat                                    # hip line
                elif z == za: b = f"{mat}_stairs[facing=south,half=bottom,shape=straight,waterlogged=false]"
                elif z == zb: b = f"{mat}_stairs[facing=north,half=bottom,shape=straight,waterlogged=false]"
                elif x == xa: b = f"{mat}_stairs[facing=east,half=bottom,shape=straight,waterlogged=false]"
                else:         b = f"{mat}_stairs[facing=west,half=bottom,shape=straight,waterlogged=false]"
                STATS_H["roof"] += _set_if_air(x, y, z, b)
        if k >= 1:                                             # fill the step under this ring so no gaps show
            for x in range(xa, xb + 1):
                for z in range(za, zb + 1):
                    if x in (xa, xb) or z in (za, zb):
                        _set_if_air(x, y - 1, z, "deepslate_tiles")
    # corbels under the overhang, every other cell
    for (x, z, dx, dz) in ring:
        if not corner(x, z) and (x - x0 + z - z0) % 2 == 0:
            face = {(0, -1): "south", (0, 1): "north", (-1, 0): "east", (1, 0): "west"}[(dx, dz)]
            STATS_H["corbel"] += _set_if_air(x + dx, eave - 1, z + dz,
                                             f"deepslate_brick_stairs[facing={face},half=top,shape=straight,waterlogged=false]")
    return len(doors)

def houses(ps):
    n = 0; d = 0
    for p in ps:
        if any(p["name"].endswith(k) for k in HOUSE_KINDS):
            d += house_up(p); n += 1
    print(f"houses closed + roofed: {n}, doors kept {d}", dict(STATS_H))

def build(seed=SEED, edits=True):
    t0 = time.time()
    AM.terrain()
    # keep the rock pillars out of the city footprint
    ps = place_city(seed, edits)
    if edits:
        place_tower(ps)
        houses(ps)
        start = (AM.TX + 7, -51, AM.TZ)
        R0, _ = walk_report(ps, start, "before furnishing")
        furnish(ps); lights(ps)
        R1, miss = walk_report(ps, start, "after furnishing + lights")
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
