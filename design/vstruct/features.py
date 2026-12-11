"""Small vanilla features used inside structures (village trees, hay/melon/pumpkin/snow/ice piles, plant patches).
Shapes follow the vanilla feature configs closely enough; exact random sequences are not needed here."""
from core import is_air, PLANTISH

def _free(cv, x, y, z):
    s = cv.get(x, y, z)
    return is_air(s) or PLANTISH(s.split("[")[0]) and "log" not in s

def _ground(cv, x, z, y0):
    """first free y at/near y0 with a solid block under it"""
    for y in range(y0 + 3, y0 - 6, -1):
        if not _free(cv, x, y - 1, z) and _free(cv, x, y, z):
            return y
    return None

def pile(cv, pos, rnd, pick):
    """BlockPileFeature: 2..3 radius blob, 1..2 high, placed on the ground"""
    x0, y0, z0 = pos
    rx, rz = 2 + rnd.next_int(2), 2 + rnd.next_int(2)
    for dx in range(-rx, rx + 1):
        for dz in range(-rz, rz + 1):
            h = 1 + rnd.next_int(2) if abs(dx) + abs(dz) <= (rx + rz) // 2 else (1 if rnd.next_float() < .5 else 0)
            if dx * dx + dz * dz > rx * rz + 1:
                continue
            y = _ground(cv, x0 + dx, z0 + dz, y0)
            if y is None:
                continue
            for k in range(h):
                if _free(cv, x0 + dx, y + k, z0 + dz):
                    cv.set(x0 + dx, y + k, z0 + dz, pick(rnd))

def patch(cv, pos, rnd, pick, tries=48, spread=5, on=None):
    x0, y0, z0 = pos
    for _ in range(tries):
        x = x0 + rnd.next_int(spread * 2 + 1) - spread; z = z0 + rnd.next_int(spread * 2 + 1) - spread
        y = _ground(cv, x, z, y0)
        if y is None or not is_air(cv.get(x, y, z)):
            continue
        if on and cv.get(x, y - 1, z).split("[")[0] not in on:
            continue
        b = pick(rnd)
        if isinstance(b, tuple):
            for k, s in enumerate(b):
                cv.set(x, y + k, z, s)
        else:
            cv.set(x, y, z, b)

def tree(cv, pos, rnd, kind):
    x, y, z = pos
    y = _ground(cv, x, z, y)
    if y is None:
        return
    soil = cv.get(x, y - 1, z).split("[")[0]
    if soil not in ("grass_block", "dirt", "podzol", "coarse_dirt", "snow_block", "mud", "rooted_dirt", "moss_block"):
        return
    def leaf(px, py, pz, lv):
        if is_air(cv.get(px, py, pz)) or PLANTISH(cv.get(px, py, pz).split("[")[0]) and "log" not in cv.get(px, py, pz):
            cv.set(px, py, pz, f"{lv}_leaves[distance=1,persistent=false,waterlogged=false]")
    if kind == "oak":
        h = 4 + rnd.next_int(3)
        for k in range(h):
            cv.set(x, y + k, z, "oak_log[axis=y]")
        for dy in range(-3, 1):
            r = 2 if dy < -1 else 1
            for dx in range(-r, r + 1):
                for dz in range(-r, r + 1):
                    if abs(dx) == r and abs(dz) == r and (dy == 0 or rnd.next_int(2) == 0):
                        continue
                    leaf(x + dx, y + h + dy, z + dz, "oak")
    elif kind in ("spruce", "pine"):
        h = 6 + rnd.next_int(4) if kind == "spruce" else 7 + rnd.next_int(5)
        for k in range(h):
            cv.set(x, y + k, z, "spruce_log[axis=y]")
        top = y + h
        leaf(x, top, z, "spruce")
        rings = range(1, h - 1) if kind == "spruce" else range(1, 5)
        r = 0
        for i in rings:
            yy = top - i
            r = (1 if i % 2 else 2) if kind == "spruce" else min(1 + i // 3, 2)
            if kind == "spruce" and i < 2: r = 1
            for dx in range(-r, r + 1):
                for dz in range(-r, r + 1):
                    if abs(dx) == r and abs(dz) == r and r > 0:
                        continue
                    leaf(x + dx, yy, z + dz, "spruce")
    elif kind == "acacia":
        h = 5 + rnd.next_int(3)
        dx, dz = ((1, 0), (-1, 0), (0, 1), (0, -1))[rnd.next_int(4)]
        bend = h - 2 - rnd.next_int(2)
        cx, cz = x, z
        for k in range(h):
            if k >= bend:
                cx += dx; cz += dz
            cv.set(cx, y + k, cz, "acacia_log[axis=y]")
        ty = y + h
        for ox in range(-3, 4):
            for oz in range(-3, 4):
                if abs(ox) + abs(oz) <= 4:
                    leaf(cx + ox, ty - 1, cz + oz, "acacia")
                if abs(ox) + abs(oz) <= 2:
                    leaf(cx + ox, ty, cz + oz, "acacia")

FLOWERS = ("dandelion", "poppy", "oxeye_daisy", "cornflower", "azure_bluet", "red_tulip", "orange_tulip", "white_tulip", "pink_tulip")

def place_feature(cv, name, pos, rnd):
    if name in ("oak", "spruce", "pine", "acacia"):
        tree(cv, pos, rnd, name)
    elif name == "pile_hay":
        pile(cv, pos, rnd, lambda r: "hay_block[axis=%s]" % "xyz"[r.next_int(3)])
    elif name == "pile_melon":
        pile(cv, pos, rnd, lambda r: "melon" if r.next_int(10) else "pumpkin")
    elif name == "pile_pumpkin":
        pile(cv, pos, rnd, lambda r: "pumpkin" if r.next_int(20) else "jack_o_lantern[facing=%s]" % ("north", "south", "east", "west")[r.next_int(4)])
    elif name == "pile_snow":
        pile(cv, pos, rnd, lambda r: "snow_block")
    elif name == "pile_ice":
        pile(cv, pos, rnd, lambda r: "blue_ice" if r.next_int(6) == 0 else "packed_ice")
    elif name == "patch_cactus":
        patch(cv, pos, rnd, lambda r: tuple(["cactus[age=0]"] * (1 + r.next_int(3))), tries=10, spread=3, on=("sand", "red_sand"))
    elif name == "flower_plain":
        patch(cv, pos, rnd, lambda r: FLOWERS[r.next_int(len(FLOWERS))], tries=40, spread=4, on=("grass_block", "dirt", "podzol"))
    elif name == "patch_taiga_grass":
        patch(cv, pos, rnd, lambda r: "fern" if r.next_int(5) else "short_grass", tries=32, spread=4, on=("grass_block", "dirt", "podzol"))
    elif name == "patch_berry_bush":
        patch(cv, pos, rnd, lambda r: "sweet_berry_bush[age=3]", tries=24, spread=3, on=("grass_block", "dirt", "podzol"))
    # sculk_patch_ancient_city: not used (no ancient cities are generated by this tool)
