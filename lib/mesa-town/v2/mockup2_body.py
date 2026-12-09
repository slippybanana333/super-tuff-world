
# ======================================================================== v2 detailed mock-up body
ROADS = np.load(D0 + "roads.npy")
for x, z in zip(*np.nonzero(ROADS)):
    x, z = int(x), int(z)
    if max(abs(x - C), abs(z - C)) <= P["MOAT"][1] + 1:
        continue
    gy = g(x, z)
    w.set(x, gy, z, A.mix([("smooth_red_sandstone", 4), ("cut_red_sandstone", 2), ("smooth_sandstone", 1)], x, 0, z) if R[x, z] < RU
          else A.mix([("packed_mud", 3), ("mud_bricks", 2), ("dirt_path", 2), ("coarse_dirt", 1)], x, 0, z) if R[x, z] < RM
          else A.mix([("dirt_path", 3), ("coarse_dirt", 2)], x, 0, z))
ground = lambda x, z: g(x, z) if 0 <= x < N and 0 <= z < N else 0

# ---- city walls (textured, buttressed, machicolated, banners) + towers
inner = A.ring_cells(C, C, RU - 2, 4, skip=lambda x, z, a: abs(x - C) <= 5 and z > C)
A.fort_wall(w, inner, ground, 9, banners=("white", "yellow"), s=1)
outer = A.ring_cells(C, C, RM - 2, 4, skip=lambda x, z, a: abs(x - C) <= 6 and z > C)
A.fort_wall(w, outer, ground, 12, s=2)
for f in P["features"]:
    if f["kind"] == "tower":
        x0, z0, x1, z1 = f["rect"]; cx, cz = (x0 + x1) // 2, (z0 + z1) // 2
        if "Inner" in f["label"]:
            A.round_tower(w, cx, cz, 3, YU, 15, roof="cone", flag=("white", "yellow"), s=3, ground=ground)
        else:
            A.round_tower(w, cx, cz, 4, YM, 19, roof="crenel" if (cx + cz) % 3 else "cone", s=4, ground=ground)

def gatehouse(cz_face, gy, r, h_, width, flag):
    for sx in (-1, 1):
        A.round_tower(w, C + sx * (width // 2 + r - 1), cz_face, r, gy, h_, roof="cone", flag=flag, ground=ground)
    for x in range(C - width // 2, C + width // 2 + 1):
        for z in range(cz_face - 4, cz_face + 3):
            for y in range(gy - 1, gy + h_ - 3):
                w.set(x, y, z, A.fort_tex(x, y, z, gy, gy + h_ - 3))
            w.set(x, gy + h_ - 3, z, A.mix(A.PALE, x, 0, z))
            if z == cz_face + 2 and (x % 3) != 0:
                w.set(x, gy + h_ - 2, z, A.mix(A.FORT_BODY, x, 1, z)); w.set(x, gy + h_ - 1, z, slab("smooth_sandstone"))
        w.set(x, gy + h_ - 5, cz_face + 3, stairs("red_sandstone", "north", "top") if x % 2 else "air")
    for x in range(C - 3, C + 4):
        for z in range(cz_face - 4, cz_face + 4):
            for y in range(gy + 1, gy + 7):
                w.set(x, y, z, "air")
        w.set(x, gy + 7, cz_face + 2, "chiseled_red_sandstone")
        w.set(x, gy + 6, cz_face + 2, "iron_bars[east=true,north=false,south=false,west=true,waterlogged=false]")
    for x in (C - 4, C + 4):
        w.set(x, gy + 9, cz_face + 3, f"{flag[0]}_wall_banner[facing=south]")
    w.set(C, gy + 10, cz_face + 3, "chiseled_sandstone")
gatehouse(C + RM - 4, YM, 5, 22, 10, ("red", "yellow"))
gatehouse(C + RU - 4, YU, 4, 17, 8, ("white", "yellow"))

# ---- castle: moat, curtain wall, corner towers, gatehouse, keep, courtyard
gy = YU; K = P["CASTLE"]; m0, m1 = P["MOAT"]
for x in range(C - m1 - 1, C + m1 + 2):
    for z in range(C - m1 - 1, C + m1 + 2):
        d = max(abs(x - C), abs(z - C))
        if m0 <= d <= m1:
            for y in range(gy - 3, gy + 1):
                w.set(x, y, z, "water[level=0]")
            w.set(x, gy - 4, z, "red_sandstone")
        elif d in (m0 - 1, m1 + 1):
            for y in range(gy - 3, gy + 1):
                w.set(x, y, z, A.mix(A.FORT_BASE, x, y, z))
        elif d <= K:
            w.set(x, gy, z, A.mix([("smooth_red_sandstone", 3), ("packed_mud", 1), ("coarse_dirt", 1)], x, 0, z))
cw = A.square_cells(C, C, K, 4, skip=lambda x, z: abs(x - C) <= 3 and z > C)
A.fort_wall(w, cw, lambda x, z: gy, 13, banners=("red", "yellow"), buttress=9, slit=6, s=5)
for sx in (-1, 1):
    for sz in (-1, 1):
        A.round_tower(w, C + sx * K, C + sz * K, 6, gy, 24, roof="cone", flag=("red", "yellow"), s=6)
# castle gatehouse: twin D towers, deep arch, portcullis, drawbridge
for sx in (-1, 1):
    A.round_tower(w, C + sx * 6, C + K + 1, 4, gy, 20, roof="cone", flag=("yellow", "red"), s=7)
for x in range(C - 3, C + 4):
    for z in range(C + K - 4, C + K + 3):
        for y in range(gy + 1, gy + 17):
            w.set(x, y, z, A.fort_tex(x, y, z, gy, gy + 17, 7) if not (abs(x - C) <= 2 and y <= gy + 6) else "air")
    w.set(x, gy + 7, C + K + 2, "chiseled_red_sandstone" if abs(x - C) <= 2 else "cut_red_sandstone")
    w.set(x, gy + 6, C + K + 2, "iron_bars[east=true,north=false,south=false,west=true,waterlogged=false]" if abs(x - C) <= 2 else w.get(x, gy + 6, C + K + 2))
    if x % 2 == 0:
        w.set(x, gy + 17, C + K + 2, A.mix(A.FORT_BODY, x, 0, 0)); w.set(x, gy + 18, C + K + 2, slab("smooth_sandstone"))
w.set(C, gy + 10, C + K + 3, "red_wall_banner[facing=south]")
for z in range(C + m0 - 1, C + m1 + 2):
    for x in range(C - 2, C + 3):
        w.set(x, gy, z, "spruce_planks" if abs(x - C) < 2 else "stripped_dark_oak_log[axis=z]")
    for x in (C - 3, C + 3):
        w.set(x, gy + 1, z, A.FENCE.format("dark_oak_fence"))
for x in (C - 3, C + 3):
    for y in range(gy + 2, gy + 7):
        w.set(x, y, C + m1 + 1, "chain[axis=y,waterlogged=false]")
A.keep(w, C, C, 13, gy, floors=4, fh=7)
# courtyard
A.church(w, (C - 26, C - 26, C - 17, C - 9), gy, "east", big=False)
A.house(w, (C - 26, C + 6, C - 17, C + 26), gy, "townhouse", 2, "gable", "east", grad=A.GRAD_TILE)        # barracks + armoury
A.house(w, (C + 17, C - 26, C + 26, C - 9), gy, "timber", 1, "gable", "west")                            # stables
A.house(w, (C + 17, C + 6, C + 26, C + 18), gy, "timber", 1, "hip", "west", shop="smithy")               # smithy
A.house(w, (C + 17, C - 5, C + 26, C + 3), gy, "townhouse", 2, "hip", "west", grad=A.GRAD_DARK)         # granary
for x in range(C - 8, C + 9):
    for z in range(C + 18, C + 27):
        w.set(x, gy, z, "grass_block[snowy=false]" if (x + z) % 5 else "smooth_sandstone")
for x in range(C - 2, C + 3):
    for z in range(C + 20, C + 25):
        w.set(x, gy, z, "water[level=0]" if abs(x - C) < 2 and abs(z - C - 22) < 2 else "chiseled_sandstone")
w.set(C, gy + 1, C + 22, "chiseled_sandstone"); w.set(C, gy + 2, C + 22, A.WALLB.format("sandstone_wall")); w.set(C, gy + 3, C + 22, "lantern[hanging=false,waterlogged=false]")
for (x, z) in ((C - 7, C + 19), (C + 7, C + 19), (C - 7, C + 25), (C + 7, C + 25)):
    w.set(x, gy + 1, z, "dark_oak_log[axis=y]")
    for y in range(gy + 2, gy + 6):
        w.set(x, y, z, "dark_oak_leaves[distance=1,persistent=true,waterlogged=false]")

# ---- trees helpers
def cypress(x, gy, z):
    w.set(x, gy + 1, z, "spruce_log[axis=y]")
    for y in range(gy + 2, gy + 7):
        w.set(x, y, z, "spruce_leaves[distance=1,persistent=true,waterlogged=false]")
    w.set(x, gy + 7, z, "spruce_leaves[distance=1,persistent=true,waterlogged=false]")
def acacia(x, gy, z):
    for y in range(gy + 1, gy + 5):
        w.set(x, y, z, "acacia_log[axis=y]")
    for dx in range(-2, 3):
        for dz in range(-2, 3):
            if abs(dx) + abs(dz) <= 3 and w.get(x + dx, gy + 5, z + dz) == "air":
                w.set(x + dx, gy + 5, z + dz, "acacia_leaves[distance=1,persistent=true,waterlogged=false]")

# ---- buildings
STALL = ["red", "orange", "yellow", "cyan", "lime", "blue", "white", "purple"]
for f in P["features"]:
    k = f["kind"]; x0, z0, x1, z1 = f["rect"]; lab = f["label"]; fr = f.get("front") or "south"
    gy = g((x0 + x1) // 2, (z0 + z1) // 2)
    if k == "villa":
        rect = (x0, z0, x1, z1)
        if "terraced" in lab:
            A.house(w, rect, gy, "rich", 3, "flat", fr, rich=True, steps=True)
        elif "courtyard" in lab:
            A.house(w, rect, gy, "rich", 2, "hip", fr, rich=True, grad=A.GRAD_TILE)
            for x in range(x0 + 4, x1 - 3):
                for z in range(z0 + 4, z1 - 3):
                    for y in range(gy + 1, gy + 14):
                        w.set(x, y, z, "air")
                    w.set(x, gy, z, "grass_block[snowy=false]")
            w.set((x0 + x1) // 2, gy, (z0 + z1) // 2, "water[level=0]")
            for (x, z) in ((x0 + 4, z0 + 4), (x1 - 4, z1 - 4)):
                cypress(x, gy, z)
        elif "tower" in lab:
            A.house(w, rect, gy, "rich", 2, "hip", fr, rich=True, grad=A.GRAD_TILE)
            tx0 = x0 + 1 if (x0 + z0) % 2 else x1 - 5; tz0 = z0 + 1 if (x0 * 7 + z0) % 3 else z1 - 5
            A.house(w, (tx0, tz0, tx0 + 4, tz0 + 4), gy, "rich", 5, "hip", fr, rich=True, grad=["bricks", "granite", "polished_granite", "gold_block"])
        elif "palazzo" in lab:
            A.house(w, rect, gy, "rich", 3, "flat", fr, rich=True)
            dx, _, dz = A.FACES[fr]
            cells = A.edge(rect, fr)
            for i, (x, z) in enumerate(cells[1:-1]):
                if i % 2 == 1:
                    for y in (gy + 1, gy + 2):
                        w.set(x, y, z, "air")
                    w.set(x, gy + 3, z, stairs("sandstone", A.OPP[fr] if False else fr, "top"))
                else:
                    for y in (gy + 1, gy + 2, gy + 3):
                        w.set(x, y, z, "cut_sandstone" if y < gy + 3 else "chiseled_sandstone")
                w.set(x + dx, gy + 4, z + dz, slab("smooth_sandstone", "top"))
                w.set(x + dx, gy + 5, z + dz, A.WALLB.format("sandstone_wall"))
        elif "gable" in lab:
            A.house(w, rect, gy, "rich", 2, "gable", fr, rich=True, grad=A.GRAD_TILE)
        else:
            A.house(w, rect, gy, "rich", 2 + (x0 + z0) % 2, "hip" if (x0 + z0) % 3 else "flat", fr, rich=True,
                    grad=[A.GRAD_TILE, A.GRAD_TEAL, A.GRAD_DARK][(x0 * 3 + z0) % 3])
        # garden: hedge ring with a gate gap, cypresses at the corners
        for x in range(x0 - 2, x1 + 3):
            for z in range(z0 - 2, z1 + 3):
                if (x in (x0 - 2, x1 + 2) or z in (z0 - 2, z1 + 2)) and w.get(x, gy + 1, z) == "air" and (x + z) % 7:
                    w.set(x, gy + 1, z, "jungle_leaves[distance=1,persistent=true,waterlogged=false]")
        for (x, z) in ((x0 - 2, z0 - 2), (x1 + 2, z1 + 2), (x0 - 2, z1 + 2), (x1 + 2, z0 - 2)):
            cypress(x, gy, z)
    elif k == "mid":
        A.house(w, (x0, z0, x1, z1), gy, f.get("style", "townhouse"), f.get("floors", 2), f.get("roof", "gable"), fr,
                shop=lab if f.get("shop") else None)
    elif k == "slum":
        A.shack(w, (x0, z0, x1, z1), gy, lab, fr, s=x0 * 31 + z0)
    elif k == "church":
        A.church(w, (x0, z0, x1, z1), gy, fr, big="Cathedral" in lab)
    elif k == "hall":
        A.house(w, (x0, z0, x1, z1), gy, "townhouse" if gy > 0 else "slum" if False else "townhouse", 2 if gy > 0 else 1, "hip", fr,
                grad=A.GRAD_TEAL if "Bath" in lab else A.GRAD_TILE)
        dx, _, dz = A.FACES[fr]
        for i, (x, z) in enumerate(A.edge((x0, z0, x1, z1), fr)):
            if i % 3 == 0:
                for y in range(gy + 1, gy + 4):
                    w.set(x + 2 * dx, y, z + 2 * dz, "cut_sandstone" if y < gy + 3 else "chiseled_sandstone")
            w.set(x + dx, gy + 4, z + dz, slab("smooth_sandstone")); w.set(x + 2 * dx, gy + 4, z + 2 * dz, slab("smooth_sandstone"))
    elif k == "plaza" and "Fountain" not in lab:
        A.house(w, (x0, z0, x1 - 7, z1), gy, "timber", 3 if "Inn" in lab else 2, "gable", fr)
        for z in range(z0, z1 + 1):
            for x in (x1 - 6, x1):
                w.set(x, gy + 1, z, A.FENCE.format("acacia_fence"))
        for x in range(x1 - 6, x1 + 1):
            for z in (z0, z1):
                w.set(x, gy + 1, z, A.FENCE.format("acacia_fence"))
            w.set(x, gy, (z0 + z1) // 2, "hay_block[axis=x]")
    elif k == "plaza":
        for x in range(x0, x1 + 1):
            for z in range(z0, z1 + 1):
                w.set(x, gy, z, "chiseled_sandstone" if (x + z) % 2 else "smooth_sandstone")
        for x in range(x0 + 1, x1):
            for z in range(z0 + 1, z1):
                w.set(x, gy, z, "water[level=0]")
        w.set((x0 + x1) // 2, gy, (z0 + z1) // 2, "chiseled_sandstone")
        for y in range(gy + 1, gy + 4):
            w.set((x0 + x1) // 2, y, (z0 + z1) // 2, "chiseled_sandstone" if y < gy + 3 else "gold_block")
    elif k == "market":
        for x in range(x0, x1 + 1):
            for z in range(z0, z1 + 1):
                w.set(x, gy, z, A.mix([("smooth_red_sandstone", 2), ("cut_red_sandstone", 1), ("packed_mud", 1)], x, 0, z))
        for i, (sx, sz) in enumerate([(sx, sz) for sx in range(x0 + 1, x1 - 2, 4) for sz in (z0 + 1, z1 - 3)]):
            col = STALL[i % 8]
            for x, z in ((sx, sz), (sx + 2, sz), (sx, sz + 2), (sx + 2, sz + 2)):
                for y in (gy + 1, gy + 2):
                    w.set(x, y, z, A.FENCE.format("acacia_fence"))
            for x in range(sx, sx + 3):
                for z in range(sz, sz + 3):
                    w.set(x, gy + 3, z, f"{col}_wool" if (x + z) % 2 else "white_wool")
            w.set(sx + 1, gy + 1, sz + 1, ["melon", "pumpkin", "hay_block[axis=y]", "barrel[facing=up,open=false]"][i % 4])
        cx, cz = (x0 + x1) // 2, (z0 + z1) // 2
        w.set(cx, gy, cz, "water[level=0]")
        for dx in (-1, 0, 1):
            for dz in (-1, 0, 1):
                if dx or dz:
                    w.set(cx + dx, gy + 1, cz + dz, A.WALLB.format("cobblestone_wall"))
    elif k == "farm":
        for x in range(x0, x1 + 1):
            for z in range(z0, z1 + 1):
                edge = x in (x0, x1) or z in (z0, z1)
                w.set(x, gy, z, "stripped_acacia_log[axis=x]" if edge else ("water[level=0]" if (z - z0) % 5 == 0 else "farmland[moisture=7]"))
                if not edge and (z - z0) % 5:
                    if "Orchard" in lab and (x - x0) % 4 == 2 and (z - z0) % 5 == 2:
                        w.set(x, gy, z, "grass_block[snowy=false]"); acacia(x, gy, z)
                    elif "Orchard" not in lab:
                        w.set(x, gy + 1, z, ["wheat[age=7]", "carrots[age=7]", "potatoes[age=7]"][(z - z0) // 5 % 3])
                    else:
                        w.set(x, gy, z, "grass_block[snowy=false]")
        if "Orchard" in lab:
            for i in range(3):
                w.set(x0 + 2 + 5 * i, gy + 1, z0 + 1, "beehive[facing=south,honey_level=0]")
    elif k == "tent":
        col = ["white", "light_gray", "brown", "orange"][(x0 + z0) % 4]
        for z in range(z0, z1 + 1):
            w.set(x0, gy + 1, z, f"{col}_wool"); w.set(x1, gy + 1, z, f"{col}_wool"); w.set(x0 + 1, gy + 2, z, f"{col}_wool")
        w.set(x0 + 1, gy + 1, z1 + 2, "campfire[facing=north,lit=true,signal_fire=false,waterlogged=false]")
    elif k == "well":
        for x in range(x0, x1 + 1):
            for z in range(z0, z1 + 1):
                w.set(x, gy + 1, z, A.WALLB.format("cobblestone_wall"))
        w.set(x0 + 1, gy + 1, z0 + 1, "water[level=0]")

# ---- upper city trees + street lamps
for k_ in range(600):
    a = rnd.uniform(0, 360); r = rnd.uniform(42, RU - 9)
    x, z = round(C + r * math.cos(math.radians(a))), round(C + r * math.sin(math.radians(a)))
    if max(abs(x - C), abs(z - C)) > P["MOAT"][1] + 2 and w.get(x, YU, z).startswith("grass") and \
            all(w.get(x + dx, YU + 1, z + dz) == "air" for dx in (-2, 0, 2) for dz in (-2, 0, 2)):
        (cypress if rnd.random() < 0.4 else acacia)(x, YU, z)
for x, z in zip(*np.nonzero(ROADS)):
    x, z = int(x), int(z)
    if (x * 7 + z * 13) % 41:
        continue
    for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        lx, lz = x + dx, z + dz
        gy = g(x, z)
        if 0 < lx < N - 1 and 0 < lz < N - 1 and not ROADS[lx, lz] and g(lx, lz) == gy and w.get(lx, gy + 1, lz) == "air" \
                and w.get(lx, gy + 4, lz) == "air" and R[lx, lz] < RM - 6:
            for y in range(gy + 1, gy + 4):
                w.set(lx, y, lz, A.WALLB.format("red_sandstone_wall"))
            w.set(lx, gy + 4, lz, "lantern[hanging=false,waterlogged=false]")
            break
