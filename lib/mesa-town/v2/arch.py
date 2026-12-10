"""Architecture kit for Canyon Cliff City v2: textured fortifications, round towers with machicolations and cones,
the keep, the cathedral, and house exteriors in several styles. All blocks are placed through w.set."""
import math
from mc import stairs, slab, FACES, OPP, LEFT

RIGHT = {"north": "east", "south": "west", "east": "south", "west": "north"}

# ------------------------------------------------------------------ deterministic noise + weighted texture tables
def h(x, y, z, s=0):
    n = (x * 374761393 + y * 668265263 + z * 1442695041 + s * 1274126177) & 0xffffffff
    n = ((n ^ (n >> 13)) * 1274126177) & 0xffffffff
    return ((n ^ (n >> 16)) & 0xffff) / 65536.0

def mix(tab, x, y, z, s=0):
    r = h(x, y, z, s) * sum(wt for _, wt in tab)
    for b, wt in tab:
        r -= wt
        if r <= 0:
            return b
    return tab[-1][0]

FORT_BASE = [("granite", 3), ("red_terracotta", 2), ("brown_terracotta", 1), ("red_sandstone", 3), ("polished_granite", 1)]
FORT_BODY = [("red_sandstone", 7), ("cut_red_sandstone", 4), ("smooth_red_sandstone", 3), ("terracotta", 1.2),
             ("granite", 0.8), ("chiseled_red_sandstone", 0.25)]
PALE = [("smooth_sandstone", 3), ("cut_sandstone", 2), ("sandstone", 1)]
GRAD_TILE = ["bricks", "granite", "polished_granite", "polished_granite"]
GRAD_DARK = ["dark_oak_planks", "spruce_planks", "spruce_planks", "acacia_planks"]
GRAD_TEAL = ["warped_planks", "prismarine_bricks", "prismarine_bricks", "dark_prismarine"]
_STAIR = {"bricks": "brick", "granite": "granite", "polished_granite": "polished_granite", "dark_oak_planks": "dark_oak",
          "spruce_planks": "spruce", "acacia_planks": "acacia", "mud_bricks": "mud_brick", "red_sandstone": "red_sandstone",
          "smooth_red_sandstone": "smooth_red_sandstone", "jungle_planks": "jungle", "warped_planks": "warped",
          "prismarine_bricks": "prismarine_brick", "dark_prismarine": "dark_prismarine", "cut_sandstone": "sandstone",
          "smooth_sandstone": "smooth_sandstone", "sandstone": "sandstone", "cobblestone": "cobblestone",
          "resin_bricks": "resin_brick", "waxed_oxidized_cut_copper": "waxed_oxidized_cut_copper",
          "waxed_weathered_cut_copper": "waxed_weathered_cut_copper"}
def stair_of(full):
    return _STAIR.get(full, "red_sandstone")
FENCE = "{}[east=false,north=false,south=false,west=false,waterlogged=false]"
WALLB = "{}[east=none,north=none,south=none,up=true,west=none,waterlogged=false]"

def outward(x, z, cx, cz):
    vx, vz = x - cx, z - cz
    return ("east" if vx > 0 else "west") if abs(vx) >= abs(vz) else ("south" if vz > 0 else "north")

def fort_tex(x, y, z, gy, top, s=0):
    """Weathered base, pale string courses, varied body."""
    if y <= gy + 2:
        return mix(FORT_BASE, x, y, z, s)
    if y == gy + 4 or y == top - 2:
        return mix(PALE, x, y, z, s)
    return mix(FORT_BODY, x, y, z, s)

def door(w, x, y, z, mat, facing, hinge="left"):
    w.set(x, y, z, f"{mat}_door[facing={facing},half=lower,hinge={hinge},open=false,powered=false]")
    w.set(x, y + 1, z, f"{mat}_door[facing={facing},half=upper,hinge={hinge},open=false,powered=false]")

# ------------------------------------------------------------------ fortified wall (any shape)
def fort_wall(w, cells, gy_of, h_, banners=("red", "yellow"), buttress=11, slit=7, s=0):
    """cells: dict (x,z) -> (depth, outdir, t). depth 0 = outer face. Builds body, walk, inner parapet,
    battered plinth, buttresses, arrow slits, machicolations with merlons, banners."""
    thick = max(d for d, _, _ in cells.values()) + 1
    for (x, z), (dep, od, t) in cells.items():
        gy = gy_of(x, z); top = gy + h_
        for y in range(gy - 2, top + 1):
            w.set(x, y, z, fort_tex(x, y, z, gy, top, s) if dep in (0, thick - 1) else "red_sandstone")
        for y in range(top + 1, top + 6):
            w.set(x, y, z, "air")
        if dep == thick - 1:
            w.set(x, top + 1, z, slab("cut_red_sandstone"))
    for (x, z), (dep, od, t) in cells.items():
        if dep != 0:
            continue
        gy = gy_of(x, z); top = gy + h_
        dx, _, dz = FACES[od]; ox, oz = x + dx, z + dz
        if (ox, oz) in cells:
            continue
        back = OPP[od]
        is_b = buttress and t % buttress in (0, 1)
        go = gy_of(ox, oz)
        for y in range(go - 1, gy + 1):
            w.set(ox, y, oz, mix(FORT_BASE, ox, y, oz, s))
        # plinth
        if w.get(ox, gy + 1, oz) in ("air",) or True:
            w.set(ox, gy + 1, oz, mix(FORT_BASE, ox, gy + 1, oz, s))
            w.set(ox, gy + 2, oz, stairs(stair_of(mix([("red_sandstone", 2), ("granite", 1)], ox, 0, oz)), back))
        if is_b:
            for y in range(gy + 1, top - 4):
                w.set(ox, y, oz, fort_tex(ox, y, oz, gy, top, s))
            w.set(ox, top - 4, oz, stairs("red_sandstone", back))
            o2x, o2z = ox + dx, oz + dz
            for y in range(gy_of(o2x, o2z) - 1, gy + 1):
                w.set(o2x, y, o2z, mix(FORT_BASE, o2x, y, o2z, s))
            for y in range(gy + 1, top - 8):
                w.set(o2x, y, o2z, fort_tex(o2x, y, o2z, gy, top, s))
            w.set(o2x, top - 8, o2z, stairs("red_sandstone", back))
            w.set(o2x, gy + 1, o2z, mix(FORT_BASE, o2x, gy + 1, o2z, s))
        elif slit and t % slit == 3:
            ix, iz = x - dx, z - dz
            for y in (gy + 6, gy + 7, gy + 8):
                w.set(x, y, z, "air"); w.set(ix, y, iz, "air")
            w.set(x, gy + 9, z, "chiseled_red_sandstone")
        # machicolation: corbels, projecting parapet, merlons with caps
        w.set(ox, top - 1, oz, stairs("cut_red_sandstone" if False else "red_sandstone", back, "top") if t % 2 == 0 else "air")
        w.set(ox, top, oz, mix(FORT_BODY, ox, top, oz, s))
        w.set(ox, top + 1, oz, mix(PALE, ox, top + 1, oz, s))
        if t % 3 != 2:
            w.set(ox, top + 2, oz, mix(FORT_BODY, ox, top + 2, oz, s + 1))
            w.set(ox, top + 3, oz, slab("smooth_sandstone"))
        if banners and t % 16 == 8 and not is_b:
            col = banners[(t // 16) % len(banners)]
            w.set(ox, top - 3, oz, f"{col}_wall_banner[facing={od}]")

def ring_cells(cx, cz, r_out, thick, skip=None):
    cells = {}
    R = int(r_out) + 2
    for x in range(cx - R, cx + R + 1):
        for z in range(cz - R, cz + R + 1):
            d = math.hypot(x - cx, z - cz)
            if r_out - thick < d <= r_out:
                a = math.atan2(z - cz, x - cx)
                if skip and skip(x, z, a):
                    continue
                cells[(x, z)] = (min(thick - 1, int(r_out - d)), outward(x, z, cx, cz), int(round((a % (2 * math.pi)) * r_out)))
    return cells

def square_cells(cx, cz, half, thick, skip=None):
    cells = {}
    for x in range(cx - half, cx + half + 1):
        for z in range(cz - half, cz + half + 1):
            d = max(abs(x - cx), abs(z - cz))
            if half - thick < d <= half:
                if skip and skip(x, z):
                    continue
                od = outward(x, z, cx, cz) if abs(abs(x - cx) - abs(z - cz)) else ("north" if z < cz else "south")
                t = x - cx if od in ("north", "south") else z - cz
                cells[(x, z)] = (half - d, od, t + 1000)
    return cells

# ------------------------------------------------------------------ round tower
def disc(cx, cz, r):
    R = int(r) + 1
    for x in range(cx - R, cx + R + 1):
        for z in range(cz - R, cz + R + 1):
            d = math.hypot(x - cx, z - cz)
            if d <= r:
                yield x, z, d

def cone(w, cx, cz, r0, y0, height, grad, band=None, flag=None, finial="lightning_rod"):
    for k in range(height):
        rr = r0 * (1 - k / height)
        if rr < 0.45:
            break
        mat = grad[min(len(grad) - 1, k * len(grad) // height)]
        if band and k == height // 3:
            mat = band
        for x, z, d in disc(cx, cz, rr):
            w.set(x, y0 + k, z, mat)
    ytop = y0 + k
    w.set(cx, ytop, cz, "gold_block" if finial == "gold" else grad[-1])
    if flag:
        for y in range(ytop + 1, ytop + 4):
            w.set(cx, y, cz, FENCE.format("dark_oak_fence"))
        for y in (ytop + 2, ytop + 3):
            w.set(cx + 1, y, cz, f"{flag[0]}_wool"); w.set(cx + 2, y, cz, f"{flag[1 if len(flag) > 1 else 0]}_wool")
    else:
        w.set(cx, ytop + 1, cz, "lightning_rod[facing=up,powered=false,waterlogged=false]")
    return ytop

def round_tower(w, cx, cz, r, gy, h_, roof="cone", grad=GRAD_TILE, flag=("red", "yellow"), s=0, windows=False, flare=True, ground=None):
    top = gy + h_
    for x, z, d in disc(cx, cz, r + 0.35):
        shell = d > r - 1.1
        for y in range(min(gy - 2, ground(x, z) - 1) if ground else gy - 2, top + 1):
            if shell:
                w.set(x, y, z, fort_tex(x, y, z, gy, top, s) if (y - gy) % 7 != 4 or y > top - 3 else mix(PALE, x, y, z, s))
            else:
                w.set(x, y, z, "smooth_red_sandstone" if (y - gy) % 7 == 0 else "air")
    # battered base
    if flare:
        for x, z, d in disc(cx, cz, r + 1.35):
            if d > r + 0.35:
                od = outward(x, z, cx, cz)
                if ground:
                    for y in range(ground(x, z) - 1, gy + 1):
                        w.set(x, y, z, mix(FORT_BASE, x, y, z, s))
                w.set(x, gy + 1, z, mix(FORT_BASE, x, gy + 1, z, s))
                w.set(x, gy + 2, z, stairs("red_sandstone", OPP[od]))
    # arrow slits / windows, rotating per stage
    for k, y0 in enumerate(range(gy + 5, top - 4, 7)):
        for j in range(4):
            a = math.radians(45 * (k % 2) + 90 * j)
            sx, sz = round(cx + r * math.cos(a)), round(cz + r * math.sin(a))
            for y in range(y0, y0 + (3 if not windows else 2)):
                w.set(sx, y, sz, "air" if not windows else "glass")
            w.set(sx, y0 + 3, sz, "chiseled_red_sandstone")
    # machicolation ring + parapet
    for x, z, d in disc(cx, cz, r + 1.35):
        if d > r + 0.35:
            od = outward(x, z, cx, cz)
            w.set(x, top - 1, z, stairs("red_sandstone", OPP[od], "top") if (x + z) % 2 == 0 else "air")
            w.set(x, top, z, mix(FORT_BODY, x, top, z, s))
            w.set(x, top + 1, z, mix(PALE, x, top + 1, z, s))
            if roof != "cone" and (x * 3 + z) % 3 != 0:
                w.set(x, top + 2, z, mix(FORT_BODY, x, top + 2, z, s)); w.set(x, top + 3, z, slab("smooth_sandstone"))
    if roof == "cone":
        return cone(w, cx, cz, r + 1.6, top + 2, max(6, int((r + 1.6) * 2.6)), grad, band="cut_red_sandstone", flag=flag)
    return top + 3

def bartizan(w, cx, cz, r, y0, h_, od_x, od_z, grad=GRAD_TILE):
    """Small corbelled corner turret starting in mid-air at y0."""
    for k in range(3):
        for x, z, d in disc(cx, cz, r - 1 + k * 0.6):
            if d > r - 2 + k * 0.6:
                w.set(x, y0 - 3 + k, z, stairs("red_sandstone", OPP[outward(x, z, cx, cz)], "top"))
    for x, z, d in disc(cx, cz, r + 0.3):
        for y in range(y0, y0 + h_):
            w.set(x, y, z, mix(FORT_BODY, x, y, z) if d > r - 1 else "air")
        w.set(x, y0 - 1, z, "red_sandstone")
    for j in range(4):
        a = math.radians(90 * j + 45)
        w.set(round(cx + r * math.cos(a)), y0 + 2, round(cz + r * math.sin(a)), "air")
    cone(w, cx, cz, r + 1.2, y0 + h_, int((r + 1.2) * 2.8), grad, finial="rod")

# ------------------------------------------------------------------ gable / hip roofs with gradient, ridge cap, eave corbels
def roof(w, rect, y, kind, grad, wall, corbel=True, chimney=None):
    x0, z0, x1, z1 = rect
    if kind == "hip":
        i = 0; n = (min(x1 - x0, z1 - z0) + 3) // 2
        while x0 - 1 + i <= x1 + 1 - i and z0 - 1 + i <= z1 + 1 - i:
            a, b, c, d = x0 - 1 + i, x1 + 1 - i, z0 - 1 + i, z1 + 1 - i
            mat = grad[min(len(grad) - 1, i * len(grad) // max(1, n))]; st = stair_of(mat)
            for x in range(a, b + 1):
                for z in range(c, d + 1):
                    if not (x in (a, b) or z in (c, d)):
                        continue
                    if a == b or c == d:
                        w.set(x, y + i, z, grad[0]); w.set(x, y + i + 1, z, slab(stair_of(grad[0])))
                    elif x in (a, b) and z in (c, d):
                        w.set(x, y + i, z, grad[0])
                    else:
                        f = "south" if z == c else "north" if z == d else "east" if x == a else "west"
                        w.set(x, y + i, z, stairs(st, f))
            i += 1
        ytop = y + i
    else:
        ax = (x1 - x0) >= (z1 - z0); i = 0
        n = ((z1 - z0) if ax else (x1 - x0)) // 2 + 2
        while True:
            mat = grad[min(len(grad) - 1, i * len(grad) // n)]; st = stair_of(mat)
            if ax:
                a, b = z0 - 1 + i, z1 + 1 - i
                if a > b: break
                for x in range(x0 - 1, x1 + 2):
                    if a == b:
                        w.set(x, y + i, a, grad[0]); w.set(x, y + i + 1, a, slab(stair_of(grad[0])))
                    else:
                        w.set(x, y + i, a, stairs(st, "south")); w.set(x, y + i, b, stairs(st, "north"))
                if i >= 1:
                    for x in (x0, x1):
                        for z in range(a + 1, b):
                            w.set(x, y + i, z, wall(x, y + i, z) if callable(wall) else wall)
                for x in (x0 - 1, x1 + 1):         # finials at the gable ends
                    if a == b:
                        w.set(x, y + i + 1, a, WALLB.format("red_sandstone_wall") if stair_of(grad[0]) not in ("dark_oak", "spruce") else FENCE.format("dark_oak_fence"))
            else:
                a, b = x0 - 1 + i, x1 + 1 - i
                if a > b: break
                for z in range(z0 - 1, z1 + 2):
                    if a == b:
                        w.set(a, y + i, z, grad[0]); w.set(a, y + i + 1, z, slab(stair_of(grad[0])))
                    else:
                        w.set(a, y + i, z, stairs(st, "east")); w.set(b, y + i, z, stairs(st, "west"))
                if i >= 1:
                    for z in (z0, z1):
                        for x in range(a + 1, b):
                            w.set(x, y + i, z, wall(x, y + i, z) if callable(wall) else wall)
                for z in (z0 - 1, z1 + 1):
                    if a == b:
                        w.set(a, y + i + 1, z, WALLB.format("red_sandstone_wall") if stair_of(grad[0]) not in ("dark_oak", "spruce") else FENCE.format("dark_oak_fence"))
            i += 1
        ytop = y + i
    if corbel:
        for d in ("north", "south", "east", "west"):
            dx, _, dz = FACES[d]
            for (x, z) in edge(rect, d):
                if (x + z) % 2 == 0 and w.get(x + dx, y - 1, z + dz) == "air" and w.get(x + dx, y - 2, z + dz) == "air":
                    w.set(x + dx, y - 1, z + dz, stairs(stair_of(grad[0]), OPP[d], "top"))
    if chimney:
        cx, cz = chimney
        for yy in range(y - 1, ytop + 2):
            w.set(cx, yy, cz, mix([("bricks", 3), ("mud_bricks", 1)], cx, yy, cz))
        w.set(cx, ytop + 2, cz, "campfire[facing=north,lit=true,signal_fire=false,waterlogged=false]")
    return ytop

def edge(rect, d):
    x0, z0, x1, z1 = rect
    if d == "north": return [(x, z0) for x in range(x0, x1 + 1)]
    if d == "south": return [(x, z1) for x in range(x0, x1 + 1)]
    if d == "west": return [(x0, z) for z in range(z0, z1 + 1)]
    return [(x1, z) for z in range(z0, z1 + 1)]

def flat_roof(w, rect, y, parapet, cap="smooth_red_sandstone_slab", notch=True, terrace=None, exclude=None):
    x0, z0, x1, z1 = rect
    for x in range(x0, x1 + 1):
        for z in range(z0, z1 + 1):
            if exclude and exclude[0] <= x <= exclude[2] and exclude[1] <= z <= exclude[3]:
                continue
            per = x in (x0, x1) or z in (z0, z1)
            w.set(x, y, z, parapet(x, y, z) if per and callable(parapet) else parapet if per else "smooth_red_sandstone")
            if per:
                w.set(x, y + 1, z, parapet(x, y + 1, z) if callable(parapet) else parapet)
                if notch and (x + z) % 4 == 0:
                    w.set(x, y + 2, z, parapet(x, y + 2, z) if callable(parapet) else parapet)
                else:
                    w.set(x, y + 2, z, cap + "[type=bottom,waterlogged=false]")
            elif terrace and h(x, y, z, 9) < terrace:
                w.set(x, y + 1, z, "potted_" + ["red_tulip", "cactus", "dead_bush", "azure_bluet", "oxeye_daisy"][int(h(x, y, z, 4) * 5)])

# ------------------------------------------------------------------ house exteriors
STYLE = {
    "adobe":     dict(wall=[("terracotta", 4), ("packed_mud", 3), ("mud_bricks", 1)], base=[("mud_bricks", 3), ("packed_mud", 1)],
                      frame=None, trim="stripped_spruce_log", shutter="warped_trapdoor", door="spruce"),
    "timber":    dict(wall=[("white_terracotta", 5), ("smooth_sandstone", 2), ("calcite", 1)], base=[("cobblestone", 2), ("red_sandstone", 2), ("granite", 1)],
                      frame="stripped_dark_oak_log", trim="stripped_dark_oak_log", shutter="spruce_trapdoor", door="dark_oak"),
    "townhouse": dict(wall=[("smooth_red_sandstone", 5), ("red_sandstone", 2), ("cut_red_sandstone", 1)], base=[("cut_red_sandstone", 3), ("chiseled_red_sandstone", 0.3)],
                      frame=None, trim="smooth_sandstone", shutter="jungle_trapdoor", door="jungle"),
    "rich":      dict(wall=[("white_terracotta", 4), ("smooth_sandstone", 3), ("calcite", 2)], base=[("cut_red_sandstone", 3), ("smooth_red_sandstone", 1)],
                      frame=None, trim="cut_red_sandstone", shutter="jungle_trapdoor", door="jungle"),
    "slum":      dict(wall=[("oak_planks", 3), ("spruce_planks", 2), ("birch_planks", 2), ("stripped_oak_log[axis=y]", 1), ("mud_bricks", 1),
                            ("dark_oak_planks", 1), ("barrel[facing=up,open=false]", 0.4), ("composter[level=0]", 0.3)],
                      base=[("cobblestone", 1), ("mud_bricks", 1)], frame=None, trim="stripped_oak_log", shutter=None, door="oak"),
}
AWNING = [("red", "white"), ("yellow", "orange"), ("cyan", "white"), ("lime", "yellow"), ("blue", "white"), ("orange", "brown"),
          ("purple", "white"), ("green", "lime")]
TRADE_ITEM = {"smithy": "anvil[facing=north]", "bakery": "hay_block[axis=y]", "tavern": "barrel[facing=up,open=false]",
              "apothecary": "brewing_stand[has_bottle_0=false,has_bottle_1=false,has_bottle_2=false]", "mason": "stonecutter[facing=north]",
              "library": "bookshelf", "potter": "decorated_pot[cracked=false,facing=north,waterlogged=false]",
              "carpenter": "stripped_oak_log[axis=y]", "cooper": "barrel[facing=up,open=false]", "tannery": "cauldron",
              "dyer": "cauldron", "weaver": "loom[facing=north]", "cartwright": "oak_log[axis=x]", "bank": "gold_block",
              "jeweller": "amethyst_block", "candlemaker": "beehive[facing=north,honey_level=0]", "herbalist": "flowering_azalea",
              "spice merchant": "melon", "glassblower": "glass", "cobbler": "barrel[facing=up,open=false]", "mapmaker": "cartography_table",
              "butcher": "smoker[facing=north,lit=false]", "general store": "barrel[facing=up,open=false]",
              "tailor": "white_wool", "bookbinder": "lectern[facing=north,has_book=false,powered=false]", "guard post": "target"}

def window(w, x, y, z, od, st, tall, sill=True, shutters=True, hood=None, flowers=True):
    dx, _, dz = FACES[od]; ox, oz = x + dx, z + dz
    for k in range(2 if tall else 1):
        w.set(x, y + k, z, "glass_pane[east=false,north=false,south=false,west=false,waterlogged=false]")
    if sill and w.get(ox, y - 1, oz) == "air":
        if flowers and h(x, y, z, 3) < 0.45:
            w.set(ox, y - 1, oz, f"{st.get('shutter') or 'spruce_trapdoor'}[facing={od},half=top,open=false,powered=false,waterlogged=false]")
            w.set(ox, y, oz, "potted_" + ["red_tulip", "poppy", "dandelion", "azure_bluet", "cactus", "orange_tulip"][int(h(x, y, z, 5) * 6)])
        else:
            w.set(ox, y - 1, oz, slab("smooth_sandstone" if st is not STYLE["adobe"] else "mud_brick", "top"))
    if shutters and st.get("shutter"):
        for side in (LEFT[od], RIGHT[od]):
            sx, _, sz = FACES[side]
            for k in range(2 if tall else 1):
                if w.get(ox + sx, y + k, oz + sz) == "air" and w.get(x + sx, y + k, z + sz) not in ("air",) and "pane" not in w.get(x + sx, y + k, z + sz):
                    w.set(ox + sx, y + k, oz + sz, f"{st['shutter']}[facing={od},half=bottom,open=true,powered=false,waterlogged=false]")
    if hood and w.get(ox, y + (2 if tall else 1), oz) == "air":
        w.set(ox, y + (2 if tall else 1), oz, stairs(hood, OPP[od], "top"))

# ---- structured wall textures (user: "interesting texture and gradient, not completely random")
TEX_MODE = "random"            # random (old) | gradient | strata | weathered
WALL_GRAD = {                  # bottom -> top (clear steps in colour, dithered at the seams)
    "adobe":     ["packed_mud", "mud_bricks", "terracotta", "white_terracotta"],
    "timber":    ["light_gray_terracotta", "white_terracotta", "calcite"],
    "townhouse": ["brown_terracotta", "red_terracotta", "terracotta", "orange_terracotta"],
    "rich":      ["sandstone", "smooth_sandstone", "white_terracotta", "calcite"],
}
WALL_BANDS = {                 # repeating horizontal courses (mesa strata look), from the ground up
    "adobe":     ["packed_mud", "terracotta", "terracotta", "mud_bricks", "white_terracotta", "terracotta"],
    "timber":    ["white_terracotta", "calcite", "calcite", "light_gray_terracotta"],
    "townhouse": ["red_terracotta", "terracotta", "terracotta", "orange_terracotta", "terracotta", "yellow_terracotta"],
    "rich":      ["smooth_sandstone", "calcite", "calcite", "white_terracotta", "calcite"],
}
WALL_ACCENT = {"adobe": "brown_terracotta", "timber": "light_gray_terracotta", "townhouse": "brown_terracotta", "rich": "cut_sandstone"}

def vnoise(a, b, s=0, sc=3.0):
    """Smooth value noise in [0,1): blobby, so texture forms patches instead of single random blocks."""
    fa, fb = a / sc, b / sc; ia, ib = math.floor(fa), math.floor(fb); ta, tb = fa - ia, fb - ib
    ta, tb = ta * ta * (3 - 2 * ta), tb * tb * (3 - 2 * tb)
    v = lambda i, j: h(i, 0, j, s)
    return (v(ia, ib) * (1 - ta) + v(ia + 1, ib) * ta) * (1 - tb) + (v(ia, ib + 1) * (1 - ta) + v(ia + 1, ib + 1) * ta) * tb

def wall_tex(style, x, y, z, gy, top, mode=None):
    mode = mode or TEX_MODE
    st = STYLE[style]
    if mode == "random" or style not in WALL_GRAD:
        return mix(st["wall"], x, y, z, 7)
    u = x + z                                              # position along the wall
    t = (y - gy) / max(1, top - gy)                        # 0 at the ground, 1 at the eaves
    if mode == "strata":
        band = WALL_BANDS[style]
        k = int(y - gy + (vnoise(u, 0, 5, 6.0) > 0.72))    # courses wave by one block now and then
        return band[k % len(band)]
    g = WALL_GRAD[style]
    f = t * (len(g) - 1) + (vnoise(u, y, 3, 2.5) - 0.5) * 1.1 + (h(x, y, z, 9) - 0.5) * 0.35   # soft dithered steps
    b = g[max(0, min(len(g) - 1, int(round(f))))]
    if mode == "weathered" and vnoise(u, y * 1.6, 11, 3.0) > 0.78:
        b = WALL_ACCENT[style]                                 # grime / repair patches in clusters
    return b

QUOIN = "cut_red_sandstone"
CORNICE = "sandstone"
RELIEF = False                 # (rejected by the user: "random lines aren't depth")
CHIMNEYS = False               # user: no chimneys
FRAME = True

def frame_walls(w, lv, gy, lh, style, front, shop):
    """Real depth: a frame (corner + bay pillars every 4 blocks, floor lines) stays on the outer face and the wall
    panels between pillars are set one block back, windows sitting in the recess on a sill. Adobe: only the
    windows are set back (deep reveals). Door columns and shop fronts stay flush."""
    if TEX_MODE == "random" or style == "slum" or not FRAME:
        return
    a0r, b0r = lv[0][0], lv[0][1]
    for k, r in enumerate(lv):
        yk = gy + lh * k
        for d in ("north", "south", "east", "west"):
            dx, _, dz = FACES[d]
            cells = edge(r, d)
            for i, (x, z) in enumerate(cells):
                if i in (0, len(cells) - 1):
                    continue
                ix, iz = x - dx, z - dz
                pillar = (x - a0r + z - b0r) % 4 == 0
                col = [w.get(x, y, z) for y in range(yk + 1, yk + lh)]
                if any("door" in b for b in col) or (k == 0 and d == front and shop):
                    continue
                if style == "adobe" and not any("glass" in b for b in col):
                    continue
                if pillar:
                    if style != "adobe":
                        for y in range(yk + 1, yk + lh):
                            if is_solid_wall(w.get(x, y, z)):
                                w.set(x, y, z, f"{st_frame(style)}")
                    continue
                if any(w.get(ix, y, iz) != "air" for y in range(yk + 1, yk + lh)):
                    continue                                     # something inside (partition / stair): keep flush
                for y in range(yk + 1, yk + lh):
                    w.set(ix, y, iz, w.get(x, y, z)); w.set(x, y, z, "air")
                if any("glass" in w.get(ix, y, iz) for y in range(yk + 1, yk + lh)) and "glass" not in w.get(ix, yk + 1, iz):
                    w.set(x, yk + 1, z, slab(CORNICE, "bottom"))       # sill in the recess

def is_solid_wall(b):
    n = b.split("[")[0]
    return n != "air" and "glass" not in n and "door" not in n and "trapdoor" not in n and "sign" not in n and "lantern" not in n

def st_frame(style):
    if style == "timber":
        return "stripped_dark_oak_log[axis=y]"
    return QUOIN if "[" in QUOIN or not QUOIN.endswith("_wood") else QUOIN + "[axis=y]"

def add_relief(w, lv, gy, lh, style, front):
    """Give flat walls depth: a stepped plinth (walkable slab), cornices of upside-down stairs at every floor line,
    beam ends, and window sills/hoods - everything that sticks out is above head height except the plinth slab."""
    if TEX_MODE == "random" or not RELIEF or style == "slum":
        return
    top = gy + lh * len(lv)
    for k, r in enumerate(lv):
        yk = gy + lh * k
        for d in ("north", "south", "east", "west"):
            dx, _, dz = FACES[d]
            cells = edge(r, d)
            for i, (x, z) in enumerate(cells):
                ox, oz = x + dx, z + dz
                if k == 0 and w.get(ox, gy + 1, oz) == "air" and w.get(ox, gy, oz) != "air" and "door" not in w.get(x, gy + 1, z):
                    w.set(ox, gy + 1, oz, slab(CORNICE, "bottom"))                       # plinth step
                cy = yk + lh - 1                                                         # floor line / eave line
                if cy >= gy + 3 and w.get(ox, cy, oz) == "air":
                    if style == "adobe" or style == "timber":
                        if i % 2 == 0:
                            w.set(ox, cy, oz, f"stripped_spruce_log[axis={'z' if d in ('north', 'south') else 'x'}]")   # vigas / joists
                    else:
                        w.set(ox, cy, oz, stairs(CORNICE, OPP[d], "top"))                 # cornice
                # window sill + hood: find panes in this wall
                for y in range(yk + 1, yk + lh):
                    if "glass_pane" in w.get(x, y, z) and "glass_pane" not in w.get(x, y - 1, z):
                        if y - 1 >= gy + 2 and w.get(ox, y - 1, oz) == "air":
                            w.set(ox, y - 1, oz, stairs(CORNICE, OPP[d], "top"))         # sill
                        yt = y
                        while "glass_pane" in w.get(x, yt + 1, z): yt += 1
                        if yt + 1 < top and w.get(ox, yt + 1, oz) == "air" and yt + 1 != cy:
                            w.set(ox, yt + 1, oz, slab(CORNICE, "top"))                    # hood

TRIM = "smooth_sandstone"
def pale(x, y, z):
    return mix(PALE, x, y, z) if TEX_MODE == "random" else TRIM                  # clean trim instead of speckles

# Colour schemes (user: "its the colors they look bad"). Each: per-style wall gradient (bottom -> top) + base course,
# roof gradients (tile roofs for townhouses/villas, timber roofs), quoins, trim, shutters.
SCHEMES = {
    "desert_cream": dict(cornice="sandstone", 
        walls={"townhouse": ["sandstone", "smooth_sandstone", "smooth_sandstone", "white_terracotta"],
               "rich": ["smooth_sandstone", "calcite", "calcite"],
               "adobe": ["mud_bricks", "smooth_sandstone", "smooth_sandstone"],
               "timber": ["smooth_sandstone", "calcite"]},
        base="cut_sandstone", tile=["bricks", "resin_bricks", "resin_bricks", "resin_bricks"],
        timber_roof=["spruce_planks", "spruce_planks", "dark_oak_planks", "dark_oak_planks"],
        quoin="cut_sandstone", trim="chiseled_sandstone", shutter="spruce_trapdoor"),
    "whitewash_teal": dict(cornice="polished_diorite", 
        walls={"townhouse": ["smooth_sandstone", "white_terracotta", "calcite", "calcite"],
               "rich": ["calcite", "white_concrete", "white_concrete"],
               "adobe": ["white_terracotta", "calcite", "calcite"],
               "timber": ["calcite", "white_concrete"]},
        base="smooth_stone", tile=["dark_prismarine", "prismarine_bricks", "prismarine_bricks", "prismarine_bricks"],
        timber_roof=["dark_prismarine", "dark_prismarine", "prismarine_bricks", "prismarine_bricks"],
        quoin="smooth_stone", trim="polished_diorite", shutter="warped_trapdoor"),
    "adobe_earth": dict(cornice="spruce", 
        walls={"townhouse": ["packed_mud", "mud_bricks", "mud_bricks"],
               "rich": ["mud_bricks", "smooth_sandstone", "smooth_sandstone"],
               "adobe": ["packed_mud", "packed_mud", "mud_bricks"],
               "timber": ["mud_bricks", "smooth_sandstone"]},
        base="packed_mud", tile=["dark_oak_planks", "spruce_planks", "spruce_planks", "spruce_planks"],
        timber_roof=["dark_oak_planks", "dark_oak_planks", "spruce_planks", "spruce_planks"],
        quoin="stripped_spruce_wood", trim="stripped_spruce_wood", shutter="spruce_trapdoor"),
    "red_rock_copper": dict(cornice="smooth_sandstone", 
        walls={"townhouse": ["red_sandstone", "cut_red_sandstone", "smooth_red_sandstone", "smooth_red_sandstone"],
               "rich": ["smooth_red_sandstone", "smooth_sandstone", "smooth_sandstone"],
               "adobe": ["red_sandstone", "smooth_red_sandstone", "smooth_red_sandstone"],
               "timber": ["smooth_red_sandstone", "smooth_sandstone"]},
        base="cut_red_sandstone", tile=["waxed_oxidized_cut_copper", "waxed_weathered_cut_copper", "waxed_weathered_cut_copper", "waxed_oxidized_cut_copper"],
        timber_roof=["waxed_weathered_cut_copper", "waxed_oxidized_cut_copper", "waxed_oxidized_cut_copper", "waxed_oxidized_cut_copper"],
        quoin="cut_red_sandstone", trim="smooth_sandstone", shutter="dark_oak_trapdoor"),
}

def apply_scheme(name):
    global QUOIN, TRIM
    sc = SCHEMES[name]
    for st, g in sc["walls"].items():
        WALL_GRAD[st] = g
        STYLE[st]["base"] = [(sc["base"], 1)]
        STYLE[st]["shutter"] = sc["shutter"]
    GRAD_TILE[:] = sc["tile"]; GRAD_DARK[:] = sc["timber_roof"]
    QUOIN, TRIM = sc["quoin"], sc["trim"]
    global CORNICE; CORNICE = sc["cornice"]

def house(w, rect, gy, style, floors, roofk, front, shop=None, rich=False, rnd=None, lh=4, grad=None, steps=False):
    st = STYLE[style]
    x0, z0, x1, z1 = rect
    _top = gy + lh * floors
    tex = lambda x, y, z: wall_tex(style, x, y, z, gy, _top)
    btex = lambda x, y, z: mix(st["base"], x, y, z, 8)
    lv = []
    r = rect
    for k in range(floors):
        if (style == "adobe" or steps) and k > 0:       # pueblo / terraced step-backs
            r = shrink(r, front, 2 + (h(*r[:2], k) < 0.5)); r = shrink(r, RIGHT[front] if h(r[0], 0, r[1], k) < 0.5 else LEFT[front], 2)
            if r[2] - r[0] < 4 or r[3] - r[1] < 4:
                break
        elif style == "timber" and k > 0:    # jetty: upper floors overhang the street by 1
            r = grow(lv[0], front, 1)
        lv.append(r)
    fdx, _, fdz = FACES[front]
    for k, r in enumerate(lv):
        yk = gy + lh * k
        a0, b0, a1, b1 = r
        for x in range(a0, a1 + 1):
            for z in range(b0, b1 + 1):
                per = x in (a0, a1) or z in (b0, b1)
                w.set(x, yk, z, btex(x, yk, z) if (k == 0 or per) else "smooth_red_sandstone")
                if not per:
                    for y in range(yk + 1, yk + lh):
                        w.set(x, y, z, "air")
                    continue
                corner = x in (a0, a1) and z in (b0, b1)
                for y in range(yk + 1, yk + lh):
                    if k == 0 and y == yk + 1 and style in ("timber", "rich", "townhouse"):
                        b = btex(x, y, z)
                    elif st["frame"] and (corner or (x - a0 + z - b0) % 4 == 0):
                        b = f"{st['frame']}[axis=y]"
                    elif style in ("townhouse", "rich") and corner:
                        b = pale(x, y, z) if (y // 2) % 2 else (QUOIN if TEX_MODE != "random" else "cut_red_sandstone")
                    else:
                        b = tex(x, y, z)
                    w.set(x, y, z, b)
                # floor beam band (timber) / pale course (stone)
                if st["frame"]:
                    ax = "x" if z in (b0, b1) else "z"
                    w.set(x, yk + lh - 1 if k == len(lv) - 1 else yk + lh - 1, z, f"{st['frame']}[axis={ax}]") if not corner else None
                elif style in ("townhouse", "rich") and not corner:
                    w.set(x, yk + lh - 1, z, pale(x, yk, z))
        # jetty corbels under the overhang
        if style == "timber" and k > 0:
            for (x, z) in edge(r, front):
                if (x + z) % 2 == 0 and w.get(x, yk - 1, z) == "air":
                    w.set(x, yk - 1, z, stairs("dark_oak", OPP[front], "top"))
        # windows on all four sides
        for d in ("north", "south", "east", "west"):
            cells = edge(r, d)[1:-1]
            for i, (x, z) in enumerate(cells):
                if TEX_MODE == "random":
                    if i % 3 != 1 or (st["frame"] and (x - a0 + z - b0) % 4 == 0):
                        continue
                elif (x - a0 + z - b0) % 4 != 2 or i in (0, len(cells) - 1):       # framed: one window per bay, centred
                    continue
                if k == 0 and d == front and (shop or i == len(cells) // 2 or abs(i - len(cells) // 2) <= 1):
                    continue
                if TEX_MODE == "random":
                    window(w, x, yk + 2, z, d, st, tall=style != "adobe" and style != "slum",
                           hood=("sandstone" if style in ("townhouse", "rich") else None))
                else:                                   # framed walls: bare window, the recess gives the depth
                    window(w, x, yk + 2, z, d, st, tall=style != "adobe", sill=False, shutters=False, hood=None)
        # vigas (adobe): log beams poking out under the roof line
        if style == "adobe":
            for d in (front, OPP[front]):
                dx, _, dz = FACES[d]
                for i, (x, z) in enumerate(edge(r, d)[1:-1]):
                    if i % 2 == 0 and w.get(x + dx, yk + lh - 1, z + dz) == "air":
                        w.set(x + dx, yk + lh - 1, z + dz, f"stripped_spruce_log[axis={'z' if d in ('north', 'south') else 'x'}]")
    # front door + shop front + awning + sign + goods
    r0 = lv[0]; cells = edge(r0, front)
    _relief_later = (lv, gy, lh, style, front)
    mid = cells[len(cells) // 2]
    door(w, mid[0], gy + 1, mid[1], st["door"], front)
    w.set(mid[0], gy + 3, mid[1], "chiseled_red_sandstone" if style != "timber" else "stripped_dark_oak_log[axis=y]")
    ox, oz = mid[0] + fdx, mid[1] + fdz
    if shop:
        for (x, z) in cells[1:-1]:
            if (x, z) == mid:
                continue
            for y in (gy + 1, gy + 2):
                w.set(x, y, z, "glass_pane[east=false,north=false,south=false,west=false,waterlogged=false]")
        ca, cb = AWNING[int(h(x0, 0, z0, 11) * len(AWNING))]
        for i, (x, z) in enumerate(cells):
            w.set(x + fdx, gy + 4, z + fdz, f"{ca if i % 2 == 0 else cb}_wool")
            w.set(x + 2 * fdx, gy + 3, z + 2 * fdz, f"{ca if i % 2 == 0 else cb}_wool")
        side = cells[1] if cells[1] != mid else cells[2]
        w.set(side[0] + fdx, gy + 1, side[1] + fdz, TRADE_ITEM.get(shop, "barrel[facing=up,open=false]"))
        w.set(side[0] + fdx, gy + 3, side[1] + fdz, f"{ca}_wall_banner[facing={front}]")
    elif style == "adobe":
        w.set(ox + FACES[LEFT[front]][0], gy + 1, oz + FACES[LEFT[front]][2], "decorated_pot[cracked=false,facing=north,waterlogged=false]")
    # lantern next to the door, hung from a full block / viga or on a post
    lx, lz = ox + FACES[RIGHT[front]][0], oz + FACES[RIGHT[front]][2]
    if w.get(lx, gy + 1, lz) == "air":
        w.set(lx, gy + 1, lz, WALLB.format("red_sandstone_wall")); w.set(lx, gy + 2, lz, "lantern[hanging=false,waterlogged=false]")
    # roofs
    top = lv[-1]; yt = gy + lh * len(lv)
    g = grad or (GRAD_DARK if style == "timber" else GRAD_TILE if style in ("townhouse", "rich") else ["mud_bricks", "red_sandstone", "smooth_red_sandstone"])
    if style == "adobe" or roofk == "flat" or steps:
        for k, r in enumerate(lv):         # every step-back is a roof terrace; same-size floors get no roof between them
            nxt = lv[k + 1] if k + 1 < len(lv) else None
            if nxt == r:
                continue
            yk = gy + lh * (k + 1)
            flat_roof(w, r, yk, (lambda x, y, z: tex(x, y, z)) if style == "adobe" else (lambda x, y, z: pale(x, y, z)),
                      cap="mud_brick_slab" if style == "adobe" else "smooth_sandstone_slab", notch=style == "adobe",
                      terrace=0.06 if rich or style != "adobe" else 0.03, exclude=nxt)
        if style == "adobe" and TEX_MODE == "random":     # kiva ladder poles + horno oven
            tx, tz = (top[0] + top[2]) // 2, (top[1] + top[3]) // 2
            w.set(tx, yt + 1, tz, FENCE.format("spruce_fence")); w.set(tx, yt + 2, tz, FENCE.format("spruce_fence"))
    else:
        ch = None
        if style in ("timber", "townhouse") and (TEX_MODE == "random" or CHIMNEYS):
            ch = (top[0] + 1, top[3] - 1) if h(top[0], 0, top[1], 2) < 0.5 else (top[2] - 1, top[1] + 1)
        roof(w, top, yt, roofk, g, tex, chimney=ch)
        # lower step roofs for multi-rect levels (timber jetty covers the base)
    add_relief(w, *_relief_later)
    frame_walls(w, lv, gy, lh, style, front, shop)
    return lv

def shrink(r, side, n):
    x0, z0, x1, z1 = r
    if side == "north": z0 += n
    elif side == "south": z1 -= n
    elif side == "west": x0 += n
    else: x1 -= n
    return (x0, z0, x1, z1)

def _ins(r, n):
    return (r[0] + n, r[1] + n, r[2] - n, r[3] - n)

def grow(r, side, n):
    return shrink(r, side, -n)

# ------------------------------------------------------------------ slum shack
SHACK_BOARDS = ["spruce_planks", "oak_planks", "spruce_planks", "dark_oak_planks", "oak_planks", "birch_planks"]

def shack_tex(x, y, z, gy, s):
    if TEX_MODE == "random":
        return mix(STYLE["slum"]["wall"], x, y, z, s + (y > gy + 1))
    if y == gy + 1:                                     # mud skirting at the bottom
        return "mud_bricks" if vnoise(x + z, 0, s, 2.0) > 0.35 else "packed_mud"
    u = x + z
    plank = SHACK_BOARDS[int(vnoise(u, 0, s + 1, 1.5) * len(SHACK_BOARDS)) % len(SHACK_BOARDS)]   # vertical boards
    if vnoise(u, y * 1.5, s + 7, 2.0) > 0.8:                                                        # patched sections
        plank = "stripped_spruce_log[axis=y]" if h(x, y, z, s) < 0.5 else "barrel[facing=up,open=false]"
    return plank
def shack(w, rect, gy, kind, front, s=0):
    x0, z0, x1, z1 = rect
    st = STYLE["slum"]
    if "stilt" in kind:
        for x, z in ((x0, z0), (x1, z0), (x0, z1), (x1, z1)):
            for y in (gy + 1, gy + 2):
                w.set(x, y, z, FENCE.format("oak_fence"))
        gy += 2
        w.set(x0 - 1, gy, z0, "ladder[facing=west,waterlogged=false]") if False else None
    hgt = 3 if "two-room" not in kind else 3
    for x in range(x0, x1 + 1):
        for z in range(z0, z1 + 1):
            per = x in (x0, x1) or z in (z0, z1)
            w.set(x, gy, z, mix([("oak_planks", 2), ("coarse_dirt", 1)], x, gy, z, s) if not per else mix(st["base"], x, gy, z, s))
            for y in range(gy + 1, gy + hgt + 1):
                if per:
                    w.set(x, y, z, shack_tex(x, y, z, gy, s))
                else:
                    w.set(x, y, z, "air")
    # lean roof: higher at the back, slabs + tarp patches
    fdx, _, fdz = FACES[front]
    for x in range(x0 - 1, x1 + 2):
        for z in range(z0 - 1, z1 + 2):
            along = (x - x0) * -fdx + (z - z0) * -fdz
            hi = h(x, 0, z, s) < 0.5
            if TEX_MODE == "random":
                mat = mix([("oak", 3), ("spruce", 2), ("dark_oak", 2), ("birch", 1)], x, 0, z, s)
            else:                                   # one timber per roof, a second for the patched strip
                woods = ["spruce", "dark_oak", "oak", "spruce"]
                mat = woods[int(h(x0, 0, z0, s) * 4)] if vnoise(x - z, 0, s + 3, 2.5) < 0.7 else woods[int(h(x0, 1, z0, s) * 4)]
                hi = along % 2 == 0
            b = f"{mat}_slab[type={'top' if hi else 'bottom'},waterlogged=false]"
            if (h(x, 1, z, s) < 0.12) if TEX_MODE == "random" else (vnoise(x, z, s + 9, 2.0) > 0.82):
                b = mix([("brown_wool", 1), ("green_wool", 1), ("light_gray_wool", 1), ("orange_wool", 1)], *((x, 2, z) if TEX_MODE == "random" else (x0, 2, z0)), s)
            w.set(x, gy + hgt + 1, z, b)
    cells = edge(rect, front); m = cells[len(cells) // 2]
    w.set(m[0], gy + 1, m[1], "air"); w.set(m[0], gy + 2, m[1], "air")
    w.set(m[0], gy + 3, m[1], "stripped_oak_log[axis=x]" if front in ("north", "south") else "stripped_oak_log[axis=z]")
    for i, (x, z) in enumerate(cells):
        if i in (1, len(cells) - 2) and (x, z) != m:
            w.set(x, gy + 2, z, f"spruce_trapdoor[facing={front},half=bottom,open=true,powered=false,waterlogged=false]")
    # yard / junk
    ox, oz = m[0] + fdx * 2, m[1] + fdz * 2
    if "yard" in kind:
        for i in range(-3, 4):
            lx, _, lz = FACES[LEFT[front]]
            w.set(ox + fdx + lx * i, gy + 1, oz + fdz + lz * i, FENCE.format("oak_fence"))
    junk = [("barrel[facing=up,open=false]", 2), ("composter[level=0]", 1), ("hay_block[axis=y]", 1), ("cauldron", 1),
            ("campfire[facing=north,lit=true,signal_fire=false,waterlogged=false]", 1)]
    sx, _, sz = FACES[LEFT[front]]
    if w.get(ox + sx * 2, gy + 1, oz + sz * 2) == "air":
        w.set(ox + sx * 2, gy + 1, oz + sz * 2, mix(junk, x0, 0, z0, s))

# ------------------------------------------------------------------ church / cathedral
def church(w, rect, gy, front, big=True):
    """Nave + aisles with buttresses, lancet stained-glass windows, rose window, west front with portal and a bell tower spire."""
    x0, z0, x1, z1 = rect
    ax = front in ("east", "west")          # nave runs along the front direction
    L = (x1 - x0) if ax else (z1 - z0); W = (z1 - z0) if ax else (x1 - x0)
    fdx, _, fdz = FACES[front]
    def P(u, v):                             # u along nave from the front (0 = facade), v across (0..W)
        if front == "south": return x0 + v, z1 - u
        if front == "north": return x0 + v, z0 + u
        if front == "east": return x1 - u, z0 + v
        return x0 + u, z0 + v
    side_dirs = (LEFT[front], RIGHT[front])
    tower_len = 9 if big else 0
    wall = lambda x, y, z: mix([("smooth_sandstone", 4), ("cut_sandstone", 2), ("sandstone", 1), ("white_terracotta", 1)], x, y, z, 21)
    wallH = 14 if big else 7
    aisle = 4 if big else 0
    # nave + aisles shell
    for u in range(tower_len, L + 1):
        for v in range(0, W + 1):
            x, z = P(u, v)
            in_aisle = big and (v < aisle or v > W - aisle)
            hgt = 8 if in_aisle else wallH
            per = u in (tower_len, L) or v in (0, W) or (big and v in (aisle, W - aisle))
            w.set(x, gy, z, "polished_granite" if (u + v) % 2 else "smooth_sandstone")
            for y in range(gy + 1, gy + hgt + 1):
                if per and not (big and v in (aisle, W - aisle) and y <= 8 and (u - tower_len) % 3 != 0):
                    w.set(x, y, z, "cut_red_sandstone" if (y - gy) in (1, hgt) else wall(x, y, z))
                else:
                    w.set(x, y, z, "air")
    # lancet windows (stained glass), clerestory, buttresses
    GL = ["orange_stained_glass_pane", "yellow_stained_glass_pane", "red_stained_glass_pane", "blue_stained_glass_pane"]
    for u in range(tower_len + 2, L - 1, 3):
        for v, sd in ((0, side_dirs[0]), (W, side_dirs[1])):
            x, z = P(u, v)
            dx, _, dz = FACES[sd]
            if (u - tower_len) % 3 == 2:
                for y in range(gy + 2, gy + 7):
                    w.set(x, y, z, GL[(y + u) % 4] + "[east=false,north=false,south=false,west=false,waterlogged=false]")
                w.set(x, gy + 7, z, "chiseled_sandstone")
            else:
                for y in range(gy + 1, gy + 7):
                    w.set(x + dx, y, z + dz, mix(FORT_BODY, x + dx, y, z + dz))
                w.set(x + dx, gy + 7, z + dz, stairs("red_sandstone", OPP[sd]))
                if big:            # flying buttress: pier 2 out, arch up to the clerestory
                    for y in range(gy + 1, gy + 10):
                        w.set(x + 2 * dx, y, z + 2 * dz, mix(FORT_BODY, x + 2 * dx, y, z + 2 * dz))
                    w.set(x + 2 * dx, gy + 10, z + 2 * dz, WALLB.format("red_sandstone_wall"))
                    w.set(x + 2 * dx, gy + 11, z + 2 * dz, "lightning_rod[facing=up,powered=false,waterlogged=false]")
            if big:
                cx, cz = P(u, aisle if v == 0 else W - aisle)
                if (u - tower_len) % 3 == 2:
                    for y in range(gy + 10, gy + 13):
                        w.set(cx, y, cz, GL[(y + u + 1) % 4] + "[east=false,north=false,south=false,west=false,waterlogged=false]")
    # roofs: steep nave roof + lean-to aisle roofs, gradient
    gL = [P(u, 0) for u in (tower_len, L)]
    if big:
        nave = (min(P(tower_len, aisle)[0], P(L, W - aisle)[0]), min(P(tower_len, aisle)[1], P(L, W - aisle)[1]),
                max(P(tower_len, aisle)[0], P(L, W - aisle)[0]), max(P(tower_len, aisle)[1], P(L, W - aisle)[1]))
        roof(w, nave, gy + wallH, "gable", ["bricks", "bricks", "granite", "polished_granite"], wall, corbel=False)
        for vv in (range(0, aisle), range(W - aisle + 1, W + 1)):
            for v in vv:
                for u in range(tower_len, L + 1):
                    x, z = P(u, v)
                    dist_out = v if v < aisle else W - v
                    sd = side_dirs[0] if v < aisle else side_dirs[1]
                    w.set(x, gy + 9 + (dist_out >= 2), z, stairs("brick", OPP[sd]))
    else:
        nave = (min(P(tower_len, 0)[0], P(L, W)[0]), min(P(tower_len, 0)[1], P(L, W)[1]),
                max(P(tower_len, 0)[0], P(L, W)[0]), max(P(tower_len, 0)[1], P(L, W)[1]))
        roof(w, nave, gy + wallH, "gable", GRAD_DARK, wall, corbel=True)
    # apse at the back (half disc)
    bx, bz = P(L, W // 2)
    for x, z, d in disc(bx, bz, W // 2 - (2 if big else 1)):
        u = (x - bx) * -fdx + (z - bz) * -fdz
        if u > 0:
            for y in range(gy + 1, gy + (10 if big else 6)):
                w.set(x, y, z, wall(x, y, z) if d > W // 2 - (3 if big else 2) - 0.2 else "air")
            w.set(x, gy + (10 if big else 6), z, "bricks")
    # facade + tower
    if big:
        tw0, tw1 = W // 2 - 4, W // 2 + 4                 # tower: 9 wide, centred on the facade
        TH = 36                                           # tower body height
        band = lambda x, y, z: mix(FORT_BODY, x, y, z, 23)
        for u in range(0, tower_len + 1):
            for v in range(0, W + 1):
                x, z = P(u, v)
                twr = tw0 <= v <= tw1
                hgt = TH if twr else 18
                per = u in (0, tower_len) or v in (0, W) or (twr and v in (tw0, tw1))
                for y in range(gy + 1, gy + hgt + 1):
                    if per or y in (gy + 18, gy + TH - 9):
                        corner = (u in (0, tower_len) and v in (0, W, tw0, tw1))
                        if corner or (y - gy) % 6 == 0:
                            b_ = band(x, y, z)                              # red quoins + string courses
                        else:
                            b_ = wall(x, y, z)
                        w.set(x, y, z, b_)
                    else:
                        w.set(x, y, z, "air")
        # stepped corner buttresses on the tower and the facade ends
        for v, sd in ((tw0, LEFT[front]), (tw1, RIGHT[front]), (0, LEFT[front]), (W, RIGHT[front])):
            x, z = P(0, v)
            top_b = TH - 8 if v in (tw0, tw1) else 16
            for step, (d, yt) in enumerate(((2, top_b // 2), (1, top_b))):
                for k in range(1, d + 1):
                    for y in range(gy + 1, gy + yt + 1):
                        w.set(x + fdx * k, y, z + fdz * k, band(x, y, z) if (y - gy) % 6 == 0 else wall(x + fdx * k, y, z + fdz * k))
                    w.set(x + fdx * k, gy + yt + 1, z + fdz * k, stairs("sandstone", OPP[front], "bottom"))
        # tall lancet windows on the tower front, belfry openings on all four faces
        for dv in (-1, 0, 1):
            x, z = P(0, W // 2 + dv)
            for y in range(gy + 21, gy + 26):
                if dv == 0 or y < gy + 25:
                    w.set(x, y, z, GL[(y + dv) % 4] + "[east=false,north=false,south=false,west=false,waterlogged=false]")
        a_, b_ = P(0, tw0), P(tower_len, tw1)
        tr = (min(a_[0], b_[0]), min(a_[1], b_[1]), max(a_[0], b_[0]), max(a_[1], b_[1]))
        for d in ("north", "south", "east", "west"):
            cells = edge(tr, d)
            for i, (x, z) in enumerate(cells):
                if i in (2, 3, 5, 6) and 0 < i < len(cells) - 1:
                    for y in range(gy + TH - 7, gy + TH - 2):
                        w.set(x, y, z, "air")
                    w.set(x, gy + TH - 2, z, "chiseled_sandstone")
                if i == len(cells) // 2:                                    # clock face below the belfry
                    ox, oz = FACES[d][0], FACES[d][2]
                    w.set(x, gy + TH - 11, z, "gold_block" if d == front else "chiseled_red_sandstone")
        cx, cz = (tr[0] + tr[2]) // 2, (tr[1] + tr[3]) // 2
        for x in range(tr[0] + 1, tr[2]):
            for z in range(tr[1] + 1, tr[3]):
                w.set(x, gy + TH, z, "smooth_sandstone")
        w.set(cx, gy + TH - 1, cz, "bell[attachment=ceiling,facing=north,powered=false]")
        # machicolated parapet with corner pinnacles
        for (x, z) in edge(_ins(tr, -1), "north") + edge(_ins(tr, -1), "south") + edge(_ins(tr, -1), "east") + edge(_ins(tr, -1), "west"):
            w.set(x, gy + TH, z, "cut_red_sandstone")
            w.set(x, gy + TH + 1, z, WALLB.format("sandstone_wall") if (x + z) % 2 else "cut_sandstone")
        for x in (tr[0] - 1, tr[2] + 1):
            for z in (tr[1] - 1, tr[3] + 1):
                for y in range(gy + TH + 1, gy + TH + 5):
                    w.set(x, y, z, "chiseled_sandstone" if y == gy + TH + 1 else WALLB.format("red_sandstone_wall"))
                w.set(x, gy + TH + 5, z, "lightning_rod[facing=up,powered=false,waterlogged=false]")
        # tall octagonal-ish spire: inset 1 every 3 rows, tile gradient + pale bands
        sp = _ins(tr, 1); k = 0; yy = gy + TH + 1
        while sp[0] <= sp[2] and sp[1] <= sp[3]:
            for r_ in range(3):
                y = yy + k * 3 + r_
                mat = "smooth_sandstone" if (k % 3 == 2 and r_ == 0) else GRAD_TILE[min(len(GRAD_TILE) - 1, k * len(GRAD_TILE) // 5)]
                for x in range(sp[0], sp[2] + 1):
                    for z in range(sp[1], sp[3] + 1):
                        edge_ = x in (sp[0], sp[2]) or z in (sp[1], sp[3])
                        cut = (x in (sp[0], sp[2]) and z in (sp[1], sp[3])) and sp[2] - sp[0] >= 3
                        if edge_ and not cut:
                            w.set(x, y, z, mat)
            sp = _ins(sp, 1); k += 1
        top = yy + k * 3
        w.set(cx, top, cz, "gold_block"); w.set(cx, top + 1, cz, "lightning_rod[facing=up,powered=false,waterlogged=false]")
        # flanking stair turrets at the facade ends with little cones
        for v in (0, W):
            x, z = P(1, v)
            round_tower(w, x, z, 2, gy, 22, roof="cone", flag=None, flare=False)
        # stepped gable over the nave behind the facade
        for v in range(aisle, W - aisle + 1):
            hv = min(v - aisle, W - aisle - v)
            x, z = P(tower_len, v)
            for y in range(gy + wallH + 1, gy + wallH + 1 + hv):
                w.set(x, y, z, wall(x, y, z))
            w.set(x, gy + wallH + 1 + hv, z, "cut_red_sandstone")
        # rose window over the portal
        for dv in range(-2, 3):
            for dy in range(-2, 3):
                if dv * dv + dy * dy <= 5:
                    x, z = P(0, W // 2 + dv)
                    w.set(x, gy + 13 + dy, z, GL[(dv + dy) % 4] + "[east=false,north=false,south=false,west=false,waterlogged=false]")
        # portal: deep pointed arch with jambs, tympanum and banners
        for dv in (-1, 0, 1):
            x, z = P(0, W // 2 + dv)
            for y in range(gy + 1, gy + 6):
                w.set(x, y, z, "air")
            w.set(x, gy + 6, z, "chiseled_sandstone")
        x, z = P(0, W // 2); door(w, x, gy + 1, z, "dark_oak", front)
        for dv in (-2, 2):
            x, z = P(0, W // 2 + dv)
            for y in range(gy + 1, gy + 8):
                w.set(x + fdx, y, z + fdz, "cut_red_sandstone" if y in (gy + 1, gy + 7) else "cut_sandstone")
            w.set(x + fdx, gy + 8, z + fdz, "lantern[hanging=false,waterlogged=false]")
        for dv in (-1, 0, 1):
            x, z = P(0, W // 2 + dv)
            w.set(x + fdx, gy + 7, z + fdz, stairs("red_sandstone", OPP[front], "top") if dv else "chiseled_red_sandstone")
        for dv in (-3, 3):
            x, z = P(0, W // 2 + dv)
            w.set(x + fdx, gy + 9, z + fdz, f"{'red' if dv < 0 else 'yellow'}_wall_banner[facing={front}]")
    else:
        # small chapel: gable front with a little bell cote
        x, z = P(tower_len, W // 2); door(w, x, gy + 1, z, "spruce", front)
        w.set(x, gy + wallH + 5, z, "spruce_planks"); w.set(x, gy + wallH + 4, z, "bell[attachment=ceiling,facing=north,powered=false]")
        for y in range(gy + wallH + 2, gy + wallH + 4):
            w.set(x, y, z, "air")
        w.set(x, gy + wallH + 6, z, FENCE.format("dark_oak_fence")); w.set(x, gy + wallH + 7, z, FENCE.format("dark_oak_fence"))
        w.set(x + 1, gy + wallH + 7, z, FENCE.format("dark_oak_fence")); w.set(x - 1, gy + wallH + 7, z, FENCE.format("dark_oak_fence"))

# ------------------------------------------------------------------ the keep
def keep(w, cx, cz, half, gy, floors=4, fh=7):
    x0, x1, z0, z1 = cx - half, cx + half, cz - half, cz + half
    H = floors * fh; top = gy + H
    for x in range(x0, x1 + 1):
        for z in range(z0, z1 + 1):
            per = x in (x0, x1) or z in (z0, z1)
            for y in range(gy - 2, top + 1):
                if per:
                    corner = abs(x - cx) >= half - 1 and abs(z - cz) >= half - 1
                    if corner:
                        b = mix(PALE, x, y, z) if (y // 2) % 2 else "cut_red_sandstone"
                    elif (y - gy) % fh == 0 and y > gy:
                        b = mix(PALE, x, y, z)
                    else:
                        b = fort_tex(x, y, z, gy, top)
                    w.set(x, y, z, b)
                else:
                    w.set(x, y, z, "smooth_red_sandstone" if (y - gy) % fh == 0 else "air")
    # pilaster buttresses + arched windows between them
    for d in ("north", "south", "east", "west"):
        dx, _, dz = FACES[d]; cells = edge((x0, z0, x1, z1), d)
        for i, (x, z) in enumerate(cells):
            if i in (0, len(cells) - 1):
                continue
            ox, oz = x + dx, z + dz
            if i % 6 == 0:
                for y in range(gy + 1, top - 3):
                    w.set(ox, y, oz, fort_tex(ox, y, oz, gy, top))
                w.set(ox, top - 3, oz, stairs("red_sandstone", OPP[d]))
                for y in range(gy + 1, gy + 8):
                    w.set(ox + dx, y, oz + dz, mix(FORT_BASE, ox, y, oz))
                w.set(ox + dx, gy + 8, oz + dz, stairs("red_sandstone", OPP[d]))
            elif i % 6 in (2, 3, 4):
                for f in range(1, floors):
                    y0 = gy + f * fh + 2
                    if i % 6 == 3 and f >= 1:
                        for y in range(y0, y0 + 3):
                            w.set(x, y, z, "glass_pane[east=false,north=false,south=false,west=false,waterlogged=false]")
                    if i % 6 in (2, 4):
                        lr = LEFT[d] if i % 6 == 2 else RIGHT[d]
                        for y in range(y0, y0 + 3):
                            w.set(x, y, z, "glass_pane[east=false,north=false,south=false,west=false,waterlogged=false]")
                        w.set(x, y0 + 3, z, stairs("sandstone", OPP[lr] if False else lr, "top"))
                    if i % 6 == 3:
                        w.set(x, y0 + 3, z, "glass_pane[east=false,north=false,south=false,west=false,waterlogged=false]")
                        w.set(x, y0 + 4, z, "chiseled_sandstone")
                    w.set(ox, y0 - 1, oz, slab("smooth_sandstone", "top"))
                # ground floor: arrow slits only
                if i % 6 == 3:
                    for y in (gy + 3, gy + 4, gy + 5):
                        w.set(x, y, z, "air")
    # machicolated crown
    for d in ("north", "south", "east", "west"):
        dx, _, dz = FACES[d]
        for i, (x, z) in enumerate(edge((x0, z0, x1, z1), d)):
            ox, oz = x + dx, z + dz
            w.set(ox, top - 1, oz, stairs("red_sandstone", OPP[d], "top") if i % 2 == 0 else "air")
            w.set(ox, top, oz, mix(FORT_BODY, ox, top, oz)); w.set(ox, top + 1, oz, mix(PALE, ox, top + 1, oz))
            if i % 3 != 2:
                w.set(ox, top + 2, oz, mix(FORT_BODY, ox, top + 2, oz)); w.set(ox, top + 3, oz, slab("smooth_sandstone"))
            if i % 8 == 4:
                w.set(ox, top - 3, oz, f"{'red' if (i // 8) % 2 else 'yellow'}_wall_banner[facing={d}]")
    for x in range(x0, x1 + 1):
        for z in range(z0, z1 + 1):
            w.set(x, top, z, "smooth_red_sandstone")
    # corner bartizans
    for sx in (-1, 1):
        for sz in (-1, 1):
            bartizan(w, cx + sx * (half + 1), cz + sz * (half + 1), 3, top - 6, 9, sx, sz)
    # central tower + spire
    t = 5
    for x in range(cx - t, cx + t + 1):
        for z in range(cz - t, cz + t + 1):
            per = abs(x - cx) == t or abs(z - cz) == t
            for y in range(top + 1, top + 13):
                if per:
                    win = (abs(x - cx) == 2 or abs(z - cz) == 2) and y in (top + 4, top + 5, top + 9, top + 10) and not (abs(x - cx) == t and abs(z - cz) == t)
                    w.set(x, y, z, "glass_pane[east=false,north=false,south=false,west=false,waterlogged=false]" if win else fort_tex(x, y, z, top, top + 12))
                else:
                    w.set(x, y, z, "air")
    yy = top + 13; k = 0
    while True:
        a = t + 1 - k // 2
        if a < 0:
            break
        mat = GRAD_TILE[min(3, k * 4 // (2 * t + 3))]
        for x in range(cx - a, cx + a + 1):
            for z in range(cz - a, cz + a + 1):
                if abs(x - cx) == a or abs(z - cz) == a:
                    w.set(x, yy + k, z, mat)
        k += 1
    w.set(cx, yy + k, cz, "gold_block")
    for y in range(yy + k + 1, yy + k + 4):
        w.set(cx, y, cz, FENCE.format("dark_oak_fence"))
    for y in (yy + k + 2, yy + k + 3):
        w.set(cx + 1, y, cz, "red_wool"); w.set(cx + 2, y, cz, "yellow_wool"); w.set(cx + 3, y, cz, "red_wool")
    # grand portal (south)
    for x in range(cx - 2, cx + 3):
        for y in range(gy + 1, gy + 6):
            w.set(x, y, z1, "air")
        w.set(x, gy + 6, z1, "chiseled_sandstone")
    for x in (cx - 3, cx + 3):
        for y in range(gy + 1, gy + 7):
            w.set(x, y, z1 + 1, "cut_sandstone")
        w.set(x, gy + 7, z1 + 1, stairs("sandstone", "north", "top"))
    door(w, cx - 1, gy + 1, z1, "dark_oak", "south", "left"); door(w, cx + 1, gy + 1, z1, "dark_oak", "south", "right")
    w.set(cx, gy + 1, z1, "air"); w.set(cx, gy + 2, z1, "air")
    for x in (cx - 4, cx + 4):
        w.set(x, gy + 10, z1 + 1, f"{'red' if x < cx else 'yellow'}_wall_banner[facing=south]")
    return top
