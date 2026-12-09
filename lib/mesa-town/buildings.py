"""Building generators: stacked/setback houses, cliff dwellings, furnishing."""
import math, random
from mc import FACES, OPP, LEFT, stairs, slab, name, is_full

RIGHT = {v: k for k, v in LEFT.items()}

def call(b):
    return b() if callable(b) else b

# ============================================================================ palettes
def upper_pal(rnd):
    walls = rnd.choice([["white_terracotta"], ["white_terracotta", "white_terracotta", "smooth_red_sandstone"],
                        ["smooth_sandstone"], ["light_gray_terracotta", "white_terracotta"]])
    return dict(
        base="smooth_red_sandstone", wall=lambda: rnd.choice(walls), trim="cut_red_sandstone",
        frame="stripped_jungle_log", floor="jungle_planks", ceil="jungle_planks",
        roof_flat="smooth_red_sandstone", parapet="cut_red_sandstone", cap="cut_red_sandstone_slab",
        roof_mat=rnd.choice(["acacia", "dark_oak", "jungle"]), door="jungle_door", window="glass_pane",
        tall_windows=True, shutter=None, vigas=False, beds=["red", "white", "cyan", "light_blue", "yellow"],
        carpets=["red", "orange", "cyan", "white"], lamp="lantern", accent="orange_glazed_terracotta")

def lower_pal(rnd):
    wall = rnd.choice(["mud_bricks", "packed_mud", "orange_terracotta", "terracotta", "brown_terracotta",
                       "yellow_terracotta"])
    mix = {"mud_bricks": ["mud_bricks"] * 6 + ["packed_mud"], "packed_mud": ["packed_mud"] * 5 + ["mud_bricks"],
           }.get(wall, [wall] * 7 + ["terracotta"])
    return dict(
        base=rnd.choice(["red_sandstone", "cut_red_sandstone"]), wall=lambda: rnd.choice(mix),
        trim=rnd.choice(["stripped_acacia_log[axis=y]", "cut_red_sandstone"]),
        frame=rnd.choice(["stripped_acacia_log", "acacia_log", "stripped_jungle_log"]),
        floor="acacia_planks", ceil="acacia_planks", roof_flat=rnd.choice(["brown_terracotta", "mud_bricks", "packed_mud"]),
        parapet=rnd.choice(["brown_terracotta", "mud_bricks", "red_sandstone"]),
        cap=rnd.choice(["mud_brick_slab", "red_sandstone_slab", "acacia_slab"]),
        roof_mat=rnd.choice(["acacia", "jungle", "spruce"]), door=rnd.choice(["acacia_door", "jungle_door", "spruce_door"]),
        window="glass_pane", tall_windows=False, shutter=rnd.choice(["acacia_trapdoor", "jungle_trapdoor", None]),
        vigas=rnd.random() < 0.7, beds=["brown", "orange", "red", "yellow", "green"],
        carpets=["orange", "brown", "red", "yellow"], lamp="lantern", accent=None)

def slum_pal(rnd):
    woods = rnd.sample(["oak", "spruce", "jungle", "acacia", "birch", "dark_oak", "mangrove"], 3)
    mixw = [f"{x}_planks" for x in woods] + rnd.sample(["mud_bricks", "packed_mud", "stripped_oak_log[axis=y]",
                                                         "coarse_dirt", "terracotta", "cobblestone"], 2)
    return dict(
        base=rnd.choice(["cobblestone", "packed_mud", "coarse_dirt"]), wall=lambda: rnd.choice(mixw),
        trim=f"{woods[0]}_planks", frame=f"{rnd.choice(['oak', 'spruce', 'acacia'])}_log",
        floor=lambda: rnd.choice(["coarse_dirt", f"{woods[1]}_planks", "packed_mud"]), ceil=f"{woods[2]}_planks",
        roof_flat=None, parapet=None, cap=None, slab_roof=list(woods),
        roof_mat=woods[0], door=f"{rnd.choice(['oak', 'spruce', 'birch', 'jungle'])}_door", window="glass_pane",
        tall_windows=False, shutter=None, vigas=False, beds=["brown", "gray", "light_gray"],
        carpets=["brown", "gray", "light_gray"], lamp="lantern", accent=None)

# ============================================================================ helpers

ROOF_GRADS = [
    ["brick", "granite", "polished_granite", "polished_granite"],          # red tile
    ["dark_oak", "spruce", "spruce", "acacia"],                           # dark wood fading to orange
    ["mud_brick", "red_sandstone", "smooth_red_sandstone", "smooth_red_sandstone"],
    ["spruce", "jungle", "jungle", "acacia"],
]
_FULL = {"brick": "bricks", "mud_brick": "mud_bricks"}
_STONE = ("brick", "mud_brick", "granite", "polished_granite", "red_sandstone", "smooth_red_sandstone")
def roof_full(m):
    return _FULL.get(m, m if m in _STONE else f"{m}_planks")
def roof_post(m):
    if m in ("brick", "mud_brick", "granite", "red_sandstone"):
        return f"{m}_wall[east=none,north=none,south=none,up=true,west=none,waterlogged=false]"
    if m in _STONE:
        return "red_sandstone_wall[east=none,north=none,south=none,up=true,west=none,waterlogged=false]"
    return f"{m}_fence[east=false,north=false,south=false,west=false,waterlogged=false]"

def wall_dirs(x, z, r):
    """For a perimeter cell, the outward directions it faces."""
    x0, z0, x1, z1 = r
    out = []
    if z == z0: out.append("north")
    if z == z1: out.append("south")
    if x == x0: out.append("west")
    if x == x1: out.append("east")
    return out

def on_perim(x, z, r):
    x0, z0, x1, z1 = r
    return x0 <= x <= x1 and z0 <= z <= z1 and (x in (x0, x1) or z in (z0, z1))

def inside(x, z, r):
    x0, z0, x1, z1 = r
    return x0 <= x <= x1 and z0 <= z <= z1

def wall_cells(r, d):
    """Cells of the wall of rect r facing direction d, excluding corners."""
    x0, z0, x1, z1 = r
    if d == "north": return [(x, z0) for x in range(x0 + 1, x1)]
    if d == "south": return [(x, z1) for x in range(x0 + 1, x1)]
    if d == "west": return [(x0, z) for z in range(z0 + 1, z1)]
    return [(x1, z) for z in range(z0 + 1, z1)]

def door_block(mat, facing, half, hinge="left"):
    return f"{mat}[facing={facing},half={half},hinge={hinge},open=false,powered=false]"

def place_door(w, x, y, z, mat, facing, hinge="left"):
    w.set(x, y, z, door_block(mat, facing, "lower", hinge))
    w.set(x, y + 1, z, door_block(mat, facing, "upper", hinge))

def lantern(hanging):
    return f"lantern[hanging={'true' if hanging else 'false'},waterlogged=false]"

# ============================================================================ furnishing
ITEMS = {
    "kitchen": ["furnace", "smoker", "barrel", "crafting_table", "water_cauldron", "barrel", "composter"],
    "living": ["bookshelf", "bookshelf", "barrel", "chest", "flower", "barrel", "jukebox"],
    "bedroom": ["bed", "chest", "bookshelf", "barrel", "flower"],
    "bedroom2": ["bed", "bed", "chest", "barrel", "flower"],
    "study": ["lectern", "bookshelf", "bookshelf", "cartography_table", "bookshelf", "flower"],
    "storage": ["barrel", "barrel", "chest", "barrel", "composter", "hay_block", "barrel"],
    "smithy": ["anvil", "smithing_table", "grindstone", "blast_furnace", "lava_cauldron", "barrel", "barrel"],
    "bakery": ["smoker", "smoker", "hay_block", "barrel", "crafting_table", "composter", "barrel"],
    "tavern": ["barrel", "barrel", "barrel", "water_cauldron", "smoker", "barrel", "chest"],
    "apothecary": ["brewing_stand", "water_cauldron", "bookshelf", "flower", "brewing_stand", "barrel", "flower"],
    "tailor": ["loom", "white_wool", "red_wool", "loom", "orange_wool", "barrel", "chest"],
    "mapmaker": ["cartography_table", "lectern", "bookshelf", "bookshelf", "barrel", "chest"],
    "mason": ["stonecutter", "stonecutter", "barrel", "chest", "red_sandstone", "barrel"],
    "store": ["barrel", "barrel", "chest", "barrel", "lectern", "barrel", "chest"],
    "shack": ["bed", "barrel", "crafting_table", "flower"],
    "shack_kitchen": ["campfire", "barrel", "composter", "crafting_table"],
    "council": ["lectern", "bookshelf", "bookshelf", "bookshelf", "lectern", "bookshelf", "bookshelf", "bookshelf"],
    "office": ["lectern", "bookshelf", "cartography_table", "barrel", "chest", "flower"],
}
FLOWERS = ["potted_cactus", "potted_dead_bush", "potted_acacia_sapling", "potted_red_tulip", "potted_fern",
           "potted_azure_bluet", "potted_allium"]

def item_block(item, facing, rnd, pal):
    """Block for a furniture item standing against a wall; `facing` points into the room."""
    f = facing
    m = {
        "furnace": f"furnace[facing={f},lit=false]", "smoker": f"smoker[facing={f},lit=false]",
        "blast_furnace": f"blast_furnace[facing={f},lit=false]", "barrel": f"barrel[facing=up,open=false]",
        "chest": f"chest[facing={f},type=single,waterlogged=false]", "lectern": f"lectern[facing={f},has_book=false,powered=false]",
        "anvil": f"anvil[facing={LEFT[f]}]", "grindstone": f"grindstone[face=floor,facing={f}]",
        "stonecutter": f"stonecutter[facing={f}]", "loom": f"loom[facing={f}]",
        "water_cauldron": "water_cauldron[level=3]", "lava_cauldron": "lava_cauldron",
        "composter": "composter[level=0]", "brewing_stand": "brewing_stand[has_bottle_0=false,has_bottle_1=false,has_bottle_2=false]",
        "campfire": f"campfire[facing={f},lit=true,signal_fire=false,waterlogged=false]",
        "hay_block": "hay_block[axis=y]", "jukebox": "jukebox[has_record=false]",
    }
    return m.get(item, item)

class Room:
    def __init__(self, y, rect, hole=None):
        self.y, self.rect, self.hole = y, rect, hole
        self.reserved = set()

def furnish(w, room, kind, pal, rnd, ceiling_full=True, beam=None):
    """Furnish the interior of rect at floor y (items stand at y+1)."""
    x0, z0, x1, z1 = room.rect
    ix0, iz0, ix1, iz1 = x0 + 1, z0 + 1, x1 - 1, z1 - 1
    y = room.y + 1
    hole = room.hole
    def interior(x, z):
        if not (ix0 <= x <= ix1 and iz0 <= z <= iz1):
            return False
        if hole and hole[0] <= x <= hole[2] and hole[1] <= z <= hole[3]:
            return False
        return True
    def free(x, z):
        return interior(x, z) and (x, z) not in room.reserved and w.get(x, y, z) == "air"
    # wall-adjacent cells with "into room" facing
    cand = []
    for x in range(ix0, ix1 + 1):
        for z in range(iz0, iz1 + 1):
            if not interior(x, z):
                continue
            for d, (dx, _, dz) in FACES.items():
                nb = w.get(x + dx, y, z + dz)
                if is_full(nb) and not interior(x + dx, z + dz):
                    cand.append((x, z, OPP[d]))
                    break
    rnd.shuffle(cand)
    cand.sort(key=lambda c: (c[0] + c[1]) % 2)          # spread a bit
    items = list(ITEMS[kind])
    used = set()
    def ok(x, z):
        return free(x, z) and (x, z) not in used
    beds = pal["beds"]
    for item in items:
        for (x, z, f) in cand:
            if not ok(x, z):
                continue
            if item == "bed":
                dx, _, dz = FACES[f]
                fx, fz = x + dx, z + dz            # foot one step into the room
                if not ok(fx, fz) or not interior(fx, fz):
                    continue
                col = rnd.choice(beds)
                w.set(x, y, z, f"{col}_bed[facing={OPP[f]},part=head,occupied=false]")
                w.set(fx, y, fz, f"{col}_bed[facing={OPP[f]},part=foot,occupied=false]")
                used |= {(x, z), (fx, fz)}
                # keep the cell next to the bed's foot walkable
                used.add((fx + dx, fz + dz))
            elif item == "flower":
                w.set(x, y, z, f"barrel[facing=up,open=false]")
                w.set(x, y + 1, z, rnd.choice(FLOWERS))
                used.add((x, z))
            else:
                w.set(x, y, z, item_block(item, f, rnd, pal))
                used.add((x, z))
            break
    # centre: rug + table and chairs if there's room
    cx, cz = (ix0 + ix1) // 2, (iz0 + iz1) // 2
    if hole:
        cx, cz = None, None
    if cx is not None and ix1 - ix0 >= 4 and iz1 - iz0 >= 4:
        carpet = rnd.choice(pal["carpets"])
        for x in range(cx - 1, cx + 2):
            for z in range(cz - 1, cz + 2):
                if ok(x, z):
                    w.set(x, y, z, f"{carpet}_carpet")
        if kind not in ("storage",) and ok(cx, cz):
            fence = "acacia_fence" if "acacia" in str(pal["floor"]) else "jungle_fence"
            w.set(cx, y, cz, f"{fence}[east=false,west=false,north=false,south=false,waterlogged=false]")
            w.set(cx, y + 1, cz, "acacia_pressure_plate[powered=false]" if "acacia" in fence else "jungle_pressure_plate[powered=false]")
            used.add((cx, cz))
            for d in ("north", "south", "east", "west"):
                dx, _, dz = FACES[d]
                if ok(cx + dx, cz + dz) and rnd.random() < 0.8:
                    w.set(cx + dx, y, cz + dz, stairs(pal["roof_mat"] if pal["roof_mat"] else "acacia", d))
                    used.add((cx + dx, cz + dz))
    # light: hang from the ceiling (or beam) somewhere free of furniture
    spots = []
    if cx is not None:
        spots.append((cx, cz))
    spots += [((ix0 + ix1) // 2, iz0 + 1), ((ix0 + ix1) // 2, iz1 - 1), (ix0 + 1, (iz0 + iz1) // 2)]
    lit = 0
    for (lx, lz) in spots:
        if not interior(lx, lz):
            continue
        ytop = room.ytop
        above = w.get(lx, ytop + 1, lz)
        if (is_full(above) or name(above).endswith("chain")) and w.get(lx, ytop, lz) == "air" and w.get(lx, ytop - 1, lz) in ("air",) or (is_full(above) and w.get(lx, ytop, lz) == "air"):
            w.set(lx, ytop, lz, lantern(True))
            lit += 1
            if lit >= (2 if (ix1 - ix0) * (iz1 - iz0) > 60 else 1):
                break
    if lit == 0:   # fallback: standing lantern on a barrel
        for (x, z, f) in cand:
            if ok(x, z):
                w.set(x, y, z, "barrel[facing=up,open=false]"); w.set(x, y + 1, z, lantern(False))
                lit = 1; break
    return lit

# ============================================================================ stacked house
def build_house(w, rnd, *, name_, kind, levels, g, front, pal, rooms, roof="flat", hole=None, lh=4,
                porch_lamps=True, roof_hatch=True, leakcheck=True, clear_margin=1):
    """levels: list of rects (x0,z0,x1,z1); each subsequent rect shares the back & left walls of the previous."""
    back = OPP[front]; left = LEFT[front]; right = RIGHT[front]
    R0 = levels[0]
    nlev = len(levels)
    top_y = g + lh * nlev + 12
    # clear site + foundation
    X0, Z0, X1, Z1 = R0
    w.box(X0 - clear_margin, g + 1, Z0 - clear_margin, X1 + clear_margin, top_y, Z1 + clear_margin, "air")
    w.box(X0, g - 3, Z0, X1, g - 1, Z1, pal["base"] if not callable(pal["base"]) else "cobblestone")
    for x in range(X0 - clear_margin, X1 + clear_margin + 1):
        for z in range(Z0 - clear_margin, Z1 + clear_margin + 1):
            if not inside(x, z, R0) and w.get(x, g, z) == "air":
                w.set(x, g, z, "coarse_dirt")
                w.set(x, g - 1, z, "dirt")
    info = dict(name=name_, kind=kind, bbox=(X0 - 2, g, Z0 - 2, X1 + 2, top_y, Z1 + 2), levels=[], doors=[],
                leakcheck=leakcheck, rooms=[], hole=hole)
    reserved_cols = set()                       # wall columns that must stay solid (ladder backing)
    ladder_cells = {}
    # ladder positions between levels (and roof hatch)
    def ladder_pos(r):
        x0, z0, x1, z1 = r
        # interior cell next to the back wall, 2nd from the left wall
        if back == "north": bx, bz = (x0 + 2, z0 + 1) if left == "west" else (x1 - 2, z0 + 1)
        elif back == "south": bx, bz = (x1 - 2, z1 - 1) if left == "east" else (x0 + 2, z1 - 1)
        elif back == "west": bx, bz = (x0 + 1, z1 - 2) if left == "south" else (x0 + 1, z0 + 2)
        else: bx, bz = (x1 - 1, z0 + 2) if left == "north" else (x1 - 1, z1 - 2)
        return bx, bz
    # ------------------------------------------------------------------ shells
    for k, r in enumerate(levels):
        yk = g + lh * k
        x0, z0, x1, z1 = r
        nxt = levels[k + 1] if k + 1 < nlev else None
        is_top = nxt is None
        def in_hole(x, z):
            return hole is not None and hole[0] <= x <= hole[2] and hole[1] <= z <= hole[3]
        def on_hole_perim(x, z):
            return hole is not None and on_perim(x, z, (hole[0] - 1, hole[1] - 1, hole[2] + 1, hole[3] + 1))
        for x in range(x0, x1 + 1):
            for z in range(z0, z1 + 1):
                if in_hole(x, z):
                    continue
                per = on_perim(x, z, r) or on_hole_perim(x, z)
                # floor
                if k == 0:
                    w.set(x, yk, z, pal["base"] if per else pal["floor"])
                elif per and not (nxt is None and False):
                    w.set(x, yk, z, pal["trim"])
                else:
                    w.set(x, yk, z, pal["floor"])
                if per:
                    corner = (x in (x0, x1) and z in (z0, z1))
                    pil = corner or ((x - x0) % 4 == 0 and z in (z0, z1)) or ((z - z0) % 4 == 0 and x in (x0, x1))
                    for y in range(yk + 1, yk + lh):
                        if pil:
                            w.set(x, y, z, f"{pal['frame']}[axis=y]")
                        else:
                            w.set(x, y, z, pal["wall"])
                else:
                    for y in range(yk + 1, yk + lh):
                        w.set(x, y, z, "air")
        # ceiling / next floor / flat roof
        if not is_top or roof in ("flat", "slab"):
            for x in range(x0, x1 + 1):
                for z in range(z0, z1 + 1):
                    if in_hole(x, z):
                        continue
                    per = on_perim(x, z, r) or on_hole_perim(x, z)
                    covered = nxt is not None and inside(x, z, nxt)
                    if roof == "slab" and is_top:
                        w.set(x, yk + lh, z, slab(rnd.choice(pal["slab_roof"])))
                        continue
                    if covered:
                        w.set(x, yk + lh, z, pal["trim"] if on_perim(x, z, nxt) else pal["ceil"])
                    else:
                        w.set(x, yk + lh, z, pal["trim"] if per else (pal["roof_flat"] or pal["ceil"]))
            # parapet on exposed perimeter
            if pal.get("parapet"):
                for x in range(x0, x1 + 1):
                    for z in range(z0, z1 + 1):
                        if in_hole(x, z):
                            continue
                        per = on_perim(x, z, r) or on_hole_perim(x, z)
                        if per and not (nxt is not None and inside(x, z, nxt)):
                            w.set(x, yk + lh + 1, z, pal["parapet"])
                            if (x + z) % 2 == 0 and pal.get("cap"):
                                w.set(x, yk + lh + 2, z, slab(pal["cap"].replace("_slab", "")))
        # vigas: protruding beam ends under the roof line
        if pal.get("vigas"):
            for d in ("north", "south", "east", "west"):
                dx, _, dz = FACES[d]
                for i, (x, z) in enumerate(wall_cells(r, d)):
                    if i % 3 == 1:
                        ax = "x" if d in ("east", "west") else "z"
                        ox, oz = x + dx, z + dz
                        if w.get(ox, yk + lh - 1, oz) == "air":
                            w.set(ox, yk + lh - 1, oz, f"stripped_acacia_log[axis={ax}]")
        info["levels"].append(dict(y=yk, rect=r))
    # ------------------------------------------------------------------ pitched roof on top level
    ktop = nlev - 1; rt = levels[ktop]; ytop_wall = g + lh * ktop + lh - 1
    if roof in ("hip", "gable"):
        x0, z0, x1, z1 = rt
        grad = pal.get("roof_grad") or rnd.choice(ROOF_GRADS)
        span = (min(x1 - x0, z1 - z0) + 3) // 2 if roof == "hip" else ((z1 - z0) if (x1 - x0) >= (z1 - z0) else (x1 - x0)) // 2 + 2
        def gm(i):                                  # eave = darkest, gradient toward the ridge
            return grad[min(len(grad) - 1, i * len(grad) // max(1, span))]
        def cap(x, y, z, finial=False):
            w.set(x, y, z, roof_full(grad[0]))
            w.set(x, y + 1, z, roof_post(grad[0]) if finial else slab(grad[0]))
        if roof == "hip":
            i = 0
            while True:
                a, b, c, d = x0 - 1 + i, x1 + 1 - i, z0 - 1 + i, z1 + 1 - i
                if a > b or c > d:
                    break
                y = ytop_wall + i; mat = gm(i)
                for x in range(a, b + 1):
                    for z in range(c, d + 1):
                        if not (x in (a, b) or z in (c, d)):
                            continue
                        if a == b or c == d:
                            cap(x, y, z, finial=(x, z) in ((a, c), (b, d)))
                        elif x in (a, b) and z in (c, d):
                            w.set(x, y, z, roof_full(grad[0]))      # hip ridges in the accent colour
                        else:
                            f = "south" if z == c else "north" if z == d else "east" if x == a else "west"
                            w.set(x, y, z, stairs(mat, f))
                i += 1
        else:
            along_x = (x1 - x0) >= (z1 - z0)
            i = 0
            while True:
                y = ytop_wall + i; mat = gm(i)
                if along_x:
                    zf, zb = z0 - 1 + i, z1 + 1 - i
                    if zf > zb: break
                    for x in range(x0 - 1, x1 + 2):
                        if zf == zb:
                            cap(x, y, zf, finial=x in (x0 - 1, x1 + 1))
                        else:
                            w.set(x, y, zf, stairs(mat, "south")); w.set(x, y, zb, stairs(mat, "north"))
                    if i >= 1:
                        for x in (x0, x1):
                            for z in range(zf + 1, zb):
                                w.set(x, y, z, pal["wall"])
                else:
                    xf, xb = x0 - 1 + i, x1 + 1 - i
                    if xf > xb: break
                    for z in range(z0 - 1, z1 + 2):
                        if xf == xb:
                            cap(xf, y, z, finial=z in (z0 - 1, z1 + 1))
                        else:
                            w.set(xf, y, z, stairs(mat, "east")); w.set(xb, y, z, stairs(mat, "west"))
                    if i >= 1:
                        for z in (z0, z1):
                            for x in range(xf + 1, xb):
                                w.set(x, y, z, pal["wall"])
                i += 1
        # eave corbels: upside-down stairs under the overhang, backed by solid wall, never over doors/windows
        for d in ("north", "south", "east", "west"):
            ddx, _, ddz = FACES[d]
            for (x, z) in wall_cells(rt, d):
                ox, oz, y = x + ddx, z + ddz, ytop_wall - 1
                if (x + z) % 2 or w.get(ox, y, oz) != "air" or w.get(ox, y + 1, oz) == "air":
                    continue
                if not is_full(w.get(x, y, z)) or any(k in w.get(x, yy, z) for yy in (y - 1, y) for k in ("pane", "door")):
                    continue
                if any(k in w.get(ox, y - 1, oz) for k in ("lantern", "trapdoor", "door")):
                    continue
                w.set(ox, y, oz, stairs(grad[0], OPP[d], "top"))
        # beam across the middle for hanging lights
        cx, cz = (x0 + x1) // 2, (z0 + z1) // 2
        if (x1 - x0) >= (z1 - z0):
            for z in range(z0 + 1, z1):
                w.set(cx, ytop_wall + 1, z, "stripped_dark_oak_log[axis=z]")
        else:
            for x in range(x0 + 1, x1):
                w.set(x, ytop_wall + 1, cz, "stripped_dark_oak_log[axis=x]")
    # ------------------------------------------------------------------ ladders
    for k in range(nlev - 1):
        lx, lz = ladder_pos(levels[k + 1])
        yk = g + lh * k
        for y in range(yk + 1, yk + lh + 1):
            w.set(lx, y, lz, f"ladder[facing={front},waterlogged=false]")
        ladder_cells[k] = (lx, lz)
        bx, bz = lx + FACES[back][0], lz + FACES[back][2]
        reserved_cols.add((bx, bz))
    if roof == "flat" and roof_hatch and pal.get("parapet"):
        lx, lz = ladder_pos(rt)
        yk = g + lh * ktop
        for y in range(yk + 1, yk + lh):
            w.set(lx, y, lz, f"ladder[facing={front},waterlogged=false]")
        tdm = pal["door"].replace("_door", "_trapdoor")
        w.set(lx, yk + lh, lz, f"{tdm}[facing={front},half=top,open=false,powered=false,waterlogged=false]")
        ladder_cells[ktop] = (lx, lz)
        reserved_cols.add((lx + FACES[back][0], lz + FACES[back][2]))
    # ------------------------------------------------------------------ doors
    def pick_door(r, d, avoid):
        cells = wall_cells(r, d)
        mid = len(cells) // 2
        order = sorted(range(len(cells)), key=lambda i: abs(i - mid))
        for i in order:
            x, z = cells[i]
            if (x, z) in avoid or (x, z) in reserved_cols:
                continue
            if name(w.get(x, g + 1, z)).endswith("_log"):   # pilaster
                continue
            return x, z
        return cells[mid]
    doors = []
    fx, fz = pick_door(R0, front, set())
    place_door(w, fx, g + 1, fz, pal["door"], front)
    dx, _, dz = FACES[front]
    w.set(fx + dx, g + 1, fz + dz, "air"); w.set(fx + dx, g + 2, fz + dz, "air")
    if not is_full(w.get(fx + dx, g, fz + dz)):
        w.set(fx + dx, g, fz + dz, pal["base"])
    doors.append((fx, g + 1, fz, front))
    if porch_lamps:
        for side in (LEFT[front], RIGHT[front]):
            sx, _, sz = FACES[side]
            px, pz = fx + dx + sx * 2, fz + dz + sz * 2
            if w.get(px, g + 1, pz) == "air" and w.get(px, g + 2, pz) == "air" and is_full(w.get(px, g, pz)):
                fence = "acacia_fence" if "acacia" in pal["door"] else "jungle_fence" if "jungle" in pal["door"] else "spruce_fence"
                w.set(px, g + 1, pz, f"{fence}[east=false,west=false,north=false,south=false,waterlogged=false]")
                w.set(px, g + 2, pz, lantern(False))
                break
    # terrace doors
    for k in range(1, nlev):
        r, rb = levels[k], levels[k - 1]
        tx, tz = pick_door(r, front, set())
        ox, oz = tx + dx, tz + dz
        if inside(ox, oz, rb) and not on_perim(ox, oz, rb):
            yk = g + lh * k
            place_door(w, tx, yk + 1, tz, pal["door"], front)
            doors.append((tx, yk + 1, tz, front))
    info["doors"] = doors
    # ------------------------------------------------------------------ windows
    for k, r in enumerate(levels):
        yk = g + lh * k
        nxt = levels[k + 1] if k + 1 < nlev else None
        for d in ("north", "south", "east", "west"):
            ddx, _, ddz = FACES[d]
            cells = wall_cells(r, d)
            for i, (x, z) in enumerate(cells):
                if (x, z) in reserved_cols or i % 3 != 1:
                    continue
                if any((x, z) == (a, c) for (a, b, c, _) in doors):
                    continue
                if name(w.get(x, yk + 2, z)).endswith("_log") or "door" in w.get(x, yk + 2, z):
                    continue
                # never put a window behind a ladder
                if any(w.get(x - ddx, yy, z - ddz).startswith("ladder") for yy in range(yk + 1, yk + lh)):
                    continue
                ys = [yk + 2, yk + 3] if pal["tall_windows"] and lh >= 4 else [yk + 2]
                for yy in ys:
                    pane = f"{pal['window']}[east=false,west=false,north=false,south=false,waterlogged=false]"
                    w.set(x, yy, z, pane)
                if pal.get("shutter"):
                    for side in (LEFT[d], RIGHT[d]):
                        sx, _, sz = FACES[side]
                        ox, oz = x + sx + ddx, z + sz + ddz
                        if w.get(ox, yk + 2, oz) == "air" and not inside(ox, oz, r):
                            w.set(ox, yk + 2, oz, f"{pal['shutter']}[facing={d},half=bottom,open=true,powered=false,waterlogged=false]")
    # ------------------------------------------------------------------ interiors
    for k, r in enumerate(levels):
        yk = g + lh * k
        room = Room(yk, r, hole)
        room.ytop = yk + lh - 1
        if k == nlev - 1 and roof in ("hip", "gable"):
            room.ytop = ytop_wall          # lanterns hang from the beam
        # reserve door approaches, ladders
        for (ax, ay, az, af) in doors:
            if yk < ay <= yk + lh:
                ix, iz = ax - FACES[af][0], az - FACES[af][2]
                room.reserved |= {(ix, iz), (ix - FACES[af][0], iz - FACES[af][2])}
        for kk, (lx, lz) in ladder_cells.items():
            room.reserved |= {(lx, lz), (lx + FACES[front][0], lz + FACES[front][2])}
        kind_k = rooms[k] if k < len(rooms) else "storage"
        if roof in ("hip", "gable") and k == nlev - 1:
            # light under the beam
            x0, z0, x1, z1 = r
            cx, cz = (x0 + x1) // 2, (z0 + z1) // 2
            room.ytop = ytop_wall
        lit = furnish(w, room, kind_k, pal, rnd)
        info["rooms"].append(dict(y=yk, rect=r, kind=kind_k, lit=lit))
    w.buildings.append(info)
    return info

# ============================================================================ cliff dwelling
def cliff_dwelling(w, rnd, *, name_, cx, cz, g, facing, width, depth, pal, rooms=("living",)):
    """Room carved into rock. (cx,cz) = centre of the facade; facing = outward."""
    dx, _, dz = FACES[facing]
    lx, _, lz = FACES[LEFT[facing]]
    hw = width // 2
    # rect: facade line at (cx,cz), extends `depth` inward
    pts = [(cx + lx * s - dx * t, cz + lz * s - dz * t) for s in range(-hw, hw + 1) for t in range(0, depth)]
    xs = [p[0] for p in pts]; zs = [p[1] for p in pts]
    r = (min(xs), min(zs), max(xs), max(zs))
    lh = 5
    # shell: solid rock-coloured lining, then hollow interior
    for x in range(r[0], r[2] + 1):
        for z in range(r[1], r[3] + 1):
            for y in range(g, g + lh + 1):
                cur = w.get(x, y, z)
                if not is_full(cur) or on_perim(x, z, r) and y in (g, g + lh):
                    w.set(x, y, z, "terracotta" if not on_perim(x, z, r) else pal["base"])
            for y in range(g + 1, g + lh):
                if not on_perim(x, z, r):
                    w.set(x, y, z, "air")
            if not on_perim(x, z, r):
                w.set(x, g, z, pal["floor"])
    # make sure the outside in front of the facade is open ground
    for s in range(-hw - 2, hw + 3):
        for t in (1, 2):
            ox, oz = cx + lx * s + dx * t, cz + lz * s + dz * t
            for y in range(g + 1, g + lh + 1):
                if abs(s) <= hw + 1:
                    w.set(ox, y, oz, "air")
            if not is_full(w.get(ox, g, oz)):
                w.set(ox, g, oz, "coarse_dirt")
    # facade
    for s in range(-hw, hw + 1):
        x, z = cx + lx * s, cz + lz * s
        for y in range(g + 1, g + lh):
            if abs(s) == hw or s in (-2, 2) and width >= 7:
                w.set(x, y, z, f"{pal['frame']}[axis=y]")
            else:
                w.set(x, y, z, pal["wall"])
        w.set(x, g + lh, z, f"{pal['frame']}[axis={'x' if dx == 0 else 'z'}]")
        # awning
        w.set(x + dx, g + lh, z + dz, slab(pal["roof_mat"]))
    place_door(w, cx, g + 1, cz, pal["door"], facing)
    for s in (-hw + 1, hw - 1):
        if abs(s) >= 1 and s not in (-2, 2):
            x, z = cx + lx * s, cz + lz * s
            w.set(x, g + 2, z, "glass_pane[east=false,west=false,north=false,south=false,waterlogged=false]")
    for s in (-1, 1):
        x, z = cx + lx * s, cz + lz * s
        if abs(s) < hw and s not in (-2, 2):
            w.set(x, g + 2, z, "glass_pane[east=false,west=false,north=false,south=false,waterlogged=false]")
    # porch lantern
    px, pz = cx + lx * (hw + 1) + dx, cz + lz * (hw + 1) + dz
    w.set(px, g + 1, pz, "acacia_fence[east=false,west=false,north=false,south=false,waterlogged=false]")
    w.set(px, g + 2, pz, lantern(False))
    room = Room(g, r)
    room.ytop = g + lh - 1
    ix, iz = cx - dx, cz - dz
    room.reserved |= {(ix, iz), (ix - dx, iz - dz)}
    # ceiling beams
    for t in range(2, depth - 1, 3):
        for s in range(-hw + 1, hw):
            bx, bz = cx + lx * s - dx * t, cz + lz * s - dz * t
            pass
    lit = furnish(w, room, rooms[0], pal, rnd)
    info = dict(name=name_, kind="cliff dwelling", bbox=(r[0] - 3, g, r[1] - 3, r[2] + 3, g + lh + 1, r[3] + 3),
                levels=[dict(y=g, rect=r)], doors=[(cx, g + 1, cz, facing)], leakcheck=True,
                rooms=[dict(y=g, rect=r, kind=rooms[0], lit=lit)])
    w.buildings.append(info)
    return info
