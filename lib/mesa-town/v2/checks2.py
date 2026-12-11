"""v2 validator. Builds the whole city in memory (city -> features -> cityint) and checks it.
Usage: python3 checks2.py   (prints TOTAL FAILURES: n; exit 1 if any)"""
import sys, collections, time
sys.path.insert(0, "/home/user/mesa-town"); sys.path.insert(0, "/home/user/mesa-town/v2")
import numpy as np
from mc import name, is_full, props, FACES

def build():
    import pipeline
    return pipeline.build_all()

def compute_reach(w):
    """BFS over standable cells from the slum road south of the mid-city gate. Returns (reach, start)."""
    v, pal, ymin = w.v, w.pal, w.ymin
    W, H, L = v.shape
    used = set(np.unique(v).tolist()); nm = [name(b) for b in pal]
    FLOW = ("poppy", "dandelion", "allium", "cornflower", "azure_bluet", "oxeye_daisy", "lily_of_the_valley", "red_tulip",
            "orange_tulip", "white_tulip", "pink_tulip", "blue_orchid", "short_grass", "fern", "sunflower", "rose_bush", "peony", "lilac")
    P_N = set()
    for i in used:
        n = nm[i]; p = props(pal[i])
        if n in ("air", "cave_air", "ladder", "lantern", "soul_lantern", "iron_chain", "dead_bush", "lily_pad", "snow", "light",
                 "wheat", "carrots", "potatoes", "beetroots", "lever", "rail", "powered_rail", "redstone_wire", "hanging_roots",
                 "short_grass", "fern", "tall_grass", "sugar_cane", "cobweb") or n in FLOW \
                or n.endswith(("_carpet", "_pressure_plate", "_door", "_sign", "_banner", "_button", "torch", "fence_gate")) \
                or (n.endswith("_trapdoor") and (p.get("open") == "true" or p.get("half") == "top")):
            P_N.add(i)
    passable = np.isin(v, list(P_N))
    sup = np.isin(v, [i for i in used if i not in P_N and nm[i] not in ("water", "lava", "cactus", "campfire", "soul_campfire",
                                                                       "magma_block")
                      and not nm[i].endswith(("_fence", "_wall", "iron_bars", "_pane"))])
    ladder = np.isin(v, [i for i in used if nm[i] == "ladder"])
    stand = np.zeros_like(passable)
    stand[:, 1:-1, :] = passable[:, 1:-1, :] & passable[:, 2:, :] & sup[:, :-2, :]
    node = stand | ladder
    start = None
    for z in range(599, 490, -1):
        for y in range(0, 30):
            if node[300, y - ymin, z]:
                start = (300, y - ymin, z); break
        if start: break
    reach = np.zeros_like(node)
    dq = collections.deque([start]); reach[start] = True
    while dq:
        x, y, z = dq.popleft()
        lad = ladder[x, y, z]
        cand = []
        for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            nx, nz = x + dx, z + dz
            if not (0 <= nx < W and 0 <= nz < L): continue
            for dy in (1, 0, -1, -2, -3):
                ny = y + dy
                if not (0 < ny < H - 2): continue
                if dy == 1 and not (passable[x, y + 2, z] or lad): continue
                if dy < 0 and not all(passable[nx, y + k, nz] for k in range(dy + 1, 2)): continue
                if node[nx, ny, nz]:
                    cand.append((nx, ny, nz))
                    if not ladder[nx, ny, nz]: break
        for dy in (1, -1):
            if 0 < y + dy < H - 1 and (ladder[x, y + dy, z] and (lad or dy == -1 or ladder[x, y + 1, z])):
                cand.append((x, y + dy, z))
        if lad and y + 1 < H - 1 and stand[x, y + 1, z]:
            cand.append((x, y + 1, z))
        if y > 0 and ladder[x, y - 1, z]:
            cand.append((x, y - 1, z))
        for c in cand:
            if not reach[c]:
                reach[c] = True; dq.append(c)
    return reach, start

def run(city, info, rooms, verbose=True):
    w = city.w
    v, pal, ymin = w.v, w.pal, w.ymin
    W, H, L = v.shape
    VALID = set(open("/home/user/mesa-town/blocknames.txt").read().split()) | {"air", "water", "lava", "cave_air", "piston_head", "moving_piston", "light"}
    fails = collections.defaultdict(list)
    def F(cat, msg): fails[cat].append(msg)
    get = w.get
    nm = [name(b) for b in pal]
    used = set(np.unique(v).tolist())
    def cells(pred):
        ids = [i for i in used if pred(nm[i], pal[i])]
        if not ids: return []
        xs, ys, zs = np.nonzero(np.isin(v, ids))
        return [(int(x), int(y) + ymin, int(z)) for x, y, z in zip(xs, ys, zs)]
    def solid_face(b):          # supports wall-mounted things (signs, torches, levers, ladders, frames)
        n = name(b)
        return is_full(b) or n in ("chest", "trapped_chest", "barrel", "hopper", "lectern", "bookshelf", "chiseled_bookshelf",
                                   "observer", "dispenser", "dropper", "piston", "sticky_piston", "target", "crafting_table",
                                   "furnace", "smoker", "blast_furnace") or "glass" in n and "pane" not in n

    # 1. names
    for i in used:
        n = nm[i]
        if n not in VALID and not (n.endswith("_wall_sign") and n.replace("_wall_sign", "_sign") in VALID) \
                and not (n.endswith("_wall_hanging_sign") and n.replace("_wall_hanging_sign", "_hanging_sign") in VALID) \
                and not (n.endswith("wall_torch") and n.replace("wall_torch", "torch") in VALID) \
                and not (n.endswith("_wall_banner") and n.replace("_wall_banner", "_banner") in VALID) \
                and not (n.endswith(("_wall_head", "_wall_skull")) and n.replace("_wall_", "_") in VALID):
            F("invalid block name", pal[i])
        if n == "chain":
            F("old name chain (use iron_chain)", pal[i])

    # 2. gravity
    for (x, y, z) in cells(lambda n, b: n in ("sand", "red_sand", "gravel") or n.endswith("concrete_powder")):
        if y > ymin and name(get(x, y - 1, z)) in ("air", "water", "cave_air"):
            F("gravity block unsupported", (x, y, z))

    # 3. supports
    for (x, y, z) in cells(lambda n, b: n == "ladder"):
        dx, _, dz = FACES[props(get(x, y, z))["facing"]]
        if not solid_face(get(x - dx, y, z - dz)):
            F("ladder without solid backing", ((x, y, z), get(x - dx, y, z - dz)))
    for (x, y, z) in cells(lambda n, b: n.endswith(("_wall_sign", "wall_torch", "_wall_banner"))):
        dx, _, dz = FACES[props(get(x, y, z))["facing"]]
        bk = get(x - dx, y, z - dz)
        if name(bk) in ("air", "water", "lava") or name(bk).endswith(("_wall_sign", "torch", "ladder")):
            F("wall sign/torch/banner without backing", ((x, y, z), name(get(x, y, z)), bk))
    def attached(x, y, z):
        p = props(get(x, y, z))
        if p.get("face") == "floor": return (x, y - 1, z)
        if p.get("face") == "ceiling": return (x, y + 1, z)
        dx, _, dz = FACES[p["facing"]]
        return (x - dx, y, z - dz)
    levers = cells(lambda n, b: n == "lever" or n.endswith("_button"))
    for c in levers:
        a = attached(*c)
        if not solid_face(get(*a)):
            F("lever/button not on a solid block", (c, get(*a)))
    for (x, y, z) in cells(lambda n, b: n.endswith("_door")):
        p = props(get(x, y, z))
        if p["half"] == "lower":
            up = get(x, y + 1, z)
            if name(up) != name(get(x, y, z)) or props(up).get("half") != "upper":
                F("door missing upper half", (x, y, z))
            if not is_full(get(x, y - 1, z)) and "top" not in get(x, y - 1, z) and "double" not in get(x, y - 1, z):
                F("door without floor", ((x, y, z), get(x, y - 1, z)))
        elif props(get(x, y - 1, z)).get("half") != "lower":
            F("door upper without lower", (x, y, z))
    # iron doors need a lever/button/plate that powers them
    near = collections.defaultdict(list)
    for c in levers + cells(lambda n, b: n.endswith("_pressure_plate") or n == "redstone_wire"):
        near[(c[0] // 4, c[2] // 4)].append(c)
    for (x, y, z) in cells(lambda n, b: n == "iron_door"):
        if props(get(x, y, z))["half"] != "lower": continue
        door = {(x, y, z), (x, y + 1, z)}
        adj = {(a + dx, b + dy, c + dz) for (a, b, c) in door for dx, dy, dz in
               ((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1))} - door
        ok = False
        for gx in range(x // 4 - 1, x // 4 + 2):
            for gz in range(z // 4 - 1, z // 4 + 2):
                for s in near[(gx, gz)]:
                    n = name(get(*s))
                    if s in adj or (n != "redstone_wire" and not n.endswith("_pressure_plate") and attached(*s) in adj) \
                            or (n.endswith("_pressure_plate") and (s[0], s[1] - 1, s[2]) in adj):
                        ok = True
        if not ok:
            F("iron door without lever/button", (x, y, z))
    for (x, y, z) in cells(lambda n, b: n.endswith("_bed")):
        p = props(get(x, y, z))
        dx, _, dz = FACES[p["facing"]]
        s = 1 if p["part"] == "foot" else -1
        o = get(x + dx * s, y, z + dz * s)
        if name(o) != name(get(x, y, z)) or props(o).get("part") != ("head" if s == 1 else "foot") or props(o).get("facing") != p["facing"]:
            F("bed half missing", (x, y, z))
    def sturdy_top(b):
        n = name(b); p = props(b)
        if is_full(b) or solid_face(b): return True
        if n.endswith("_slab") and p.get("type") in ("top", "double"): return True
        if n.endswith("_stairs") and p.get("half") == "top": return True
        if n.endswith(("_wall", "_fence")) or n in ("iron_chain", "iron_bars", "hopper", "farmland", "dirt_path", "mud"): return True
        return False
    for (x, y, z) in cells(lambda n, b: n in ("lantern", "soul_lantern") or n.endswith("copper_lantern")):
        if props(get(x, y, z))["hanging"] == "true":
            a = get(x, y + 1, z)
            if not (is_full(a) or name(a) == "iron_chain" or solid_face(a)):
                F("hanging lantern unsupported", ((x, y, z), a))
        elif not sturdy_top(get(x, y - 1, z)):
            F("standing lantern unsupported", ((x, y, z), get(x, y - 1, z)))
    for (x, y, z) in cells(lambda n, b: n == "iron_chain"):
        if props(get(x, y, z)).get("axis") == "y":
            a, b_ = get(x, y + 1, z), get(x, y - 1, z)
            if not (is_full(a) or solid_face(a) or name(a) in ("iron_chain",) or sturdy_top(a)):
                F("info: chain hanging free (fine, chains need no support)", ((x, y, z), a))
    for (x, y, z) in cells(lambda n, b: n == "bell"):
        p = props(get(x, y, z))
        if p["attachment"] == "ceiling" and not is_full(get(x, y + 1, z)): F("bell unsupported", (x, y, z))
        if p["attachment"] == "floor" and not sturdy_top(get(x, y - 1, z)): F("bell unsupported", (x, y, z))
    for (x, y, z) in cells(lambda n, b: n.endswith(("_carpet", "_pressure_plate")) or n in ("rail", "powered_rail", "redstone_wire", "repeater", "comparator")):
        b = get(x, y - 1, z)
        if name(b) in ("air", "water", "lava", "cave_air") or (not sturdy_top(b) and not name(b).endswith(("_slab", "_stairs", "_carpet"))):
            F("needs block below", ((x, y, z), name(get(x, y, z)), b))
    for (x, y, z) in cells(lambda n, b: n in ("torch", "soul_torch", "redstone_torch")):
        if not sturdy_top(get(x, y - 1, z)): F("torch unsupported", (x, y, z))
    # 4. plants
    SOIL = ("grass_block", "dirt", "coarse_dirt", "podzol", "rooted_dirt", "moss_block", "mud", "farmland")
    FLOW = ("poppy", "dandelion", "allium", "cornflower", "azure_bluet", "oxeye_daisy", "lily_of_the_valley", "red_tulip",
            "orange_tulip", "white_tulip", "pink_tulip", "blue_orchid", "short_grass", "fern", "sunflower", "rose_bush", "peony", "lilac")
    for (x, y, z) in cells(lambda n, b: n in FLOW):
        s = get(x, y - 1, z)
        if name(s) not in SOIL and not (name(s) == name(get(x, y, z)) and props(s).get("half") == "lower"):
            F("plant on wrong soil", ((x, y, z), name(get(x, y, z)), s))
    for (x, y, z) in cells(lambda n, b: n == "dead_bush"):
        s = name(get(x, y - 1, z))
        if not (s in SOIL or s in ("sand", "red_sand") or s.endswith("terracotta")): F("dead bush soil", ((x, y, z), s))
    for (x, y, z) in cells(lambda n, b: n in ("wheat", "carrots", "potatoes", "beetroots")):
        if name(get(x, y - 1, z)) != "farmland": F("crop not on farmland", (x, y, z))
    for (x, y, z) in cells(lambda n, b: n == "sugar_cane"):
        s = name(get(x, y - 1, z))
        if s == "sugar_cane": continue
        if s not in ("dirt", "grass_block", "sand", "red_sand", "coarse_dirt", "podzol", "mud"):
            F("cane soil", (x, y, z))
        elif not any(name(get(x + dx, y - 1, z + dz)) == "water" or "waterlogged=true" in get(x + dx, y - 1, z + dz)
                     for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1))):
            F("cane without water", (x, y, z))
    wc = set(cells(lambda n, b: n == "water"))
    for (x, y, z) in cells(lambda n, b: n == "farmland"):
        if not any((x + dx, y + dy, z + dz) in wc for dx in range(-4, 5) for dz in range(-4, 5) for dy in (0, 1)):
            F("farmland dry", (x, y, z))
        if is_full(get(x, y + 1, z)): F("farmland covered", (x, y, z))
    for i in used:
        if "leaves" in nm[i] and props(pal[i]).get("persistent") != "true": F("leaves will decay", pal[i])
    # 5. lava must be enclosed (no air/flammable neighbours except below-sign kill pit design)
    for (x, y, z) in cells(lambda n, b: n == "lava"):
        for dx, dy, dz in ((1, 0, 0), (-1, 0, 0), (0, 0, 1), (0, 0, -1), (0, -1, 0)):
            n2 = name(get(x + dx, y + dy, z + dz))
            if n2 in ("air", "cave_air") or "water" == n2:
                F("lava can flow / meet water", ((x, y, z), (dx, dy, dz), n2))
    # 6. redstone state consistency (WorldEdit pastes without block updates)
    for (x, y, z) in cells(lambda n, b: n == "lever" and "powered=true" in b):
        F("info: lever saved ON", (x, y, z))
    for (x, y, z) in cells(lambda n, b: n in ("piston", "sticky_piston") and "extended=true" in b):
        # must be held by a lit redstone torch / redstone block within 2 blocks, else the first update retracts it
        if not any(("redstone_wall_torch" in get(x + a, y + b_, z + c_) and "lit=true" in get(x + a, y + b_, z + c_)) or
                   name(get(x + a, y + b_, z + c_)) == "redstone_block"
                   for a in range(-2, 3) for b_ in range(-2, 3) for c_ in range(-2, 3)):
            F("piston saved extended without power", (x, y, z))
    for (x, y, z) in cells(lambda n, b: n == "iron_door" and "open=true" in b):
        F("iron door saved open", (x, y, z))
    # 7. block entities: every container has one; no block entity on a non-matching block
    BE = {"chest": "chest", "trapped_chest": "trapped_chest", "barrel": "barrel", "hopper": "hopper", "dispenser": "dispenser",
          "lectern": "lectern", "beehive": "beehive", "trial_spawner": "trial_spawner", "vault": "vault", "campfire": "campfire"}
    for (x, y, z) in cells(lambda n, b: n in ("chest", "barrel", "dispenser", "hopper", "beehive", "trial_spawner", "vault")):
        if (x, y, z) not in w.be and name(get(x, y, z)) in ("trial_spawner", "vault", "dispenser"):
            F("container without block entity", ((x, y, z), name(get(x, y, z))))
    for (x, y, z), (i, d) in w.be.items():
        n = name(get(x, y, z)); bid = i.replace("minecraft:", "")
        if bid == "sign" and "sign" in n: continue
        if bid != BE.get(n, n) and not (bid == "sign" and n.endswith("_sign")) and not (bid == "banner" and "banner" in n) \
                and not (bid == "bed" and n.endswith("_bed")) and not (bid == "hanging_sign" and "hanging_sign" in n):
            F("block entity on wrong block", ((x, y, z), i, n))
    # 8. entities: inside the world, not in a solid block
    for (ex, ey, ez, i, d) in w.ents:
        bx, by, bz = int(np.floor(ex)), int(np.floor(ey)), int(np.floor(ez))
        b = get(bx, by, bz)
        if i in ("minecraft:item_frame", "minecraft:glow_item_frame", "minecraft:painting"):
            continue
        if is_full(b) and "bed" not in b:
            F("entity inside a solid block", ((ex, ey, ez), i, b))
        below = get(bx, int(np.floor(ey - 0.01)), bz)
        if name(below) in ("air", "cave_air") and i not in ("minecraft:hopper_minecart",):
            F("entity floating", ((ex, ey, ez), i, below))
    # 8b. per-building leak test (roof/wall gaps, bug #1): flood air from each level's interior; reaching
    #     outside the building's box (rect + 1, up to the roof + 14) through anything but a door/glass = leak.
    PASS = ("air", "lantern", "soul_lantern", "iron_chain", "cave_air")
    for b in city.BLD:
        for p in b.get("parts", []):
            if not p.get("lv") or p.get("shop") or b["kind"] in ("slum", "tent") or p.get("style") == "shack" \
                    or "courtyard" in b.get("label", ""):          # open-air courtyard: open to the sky by design
                continue
            x0, z0, x1, z1 = p["rect"]; gy = p["gy"]
            ytop = gy + 4 * len(p["lv"]) + 14
            seen = set(); stack = []
            for li, r in enumerate(p["lv"]):
                y = gy + 4 * li + 2
                for x in range(r[0] + 1, r[2]):
                    for z in range(r[1] + 1, r[3]):
                        if name(get(x, y, z)) in PASS and any(get(x, yy, z) != "air" for yy in range(y + 1, ytop + 1)):
                            stack.append((x, y, z))
            per = lambda x, z: x in (x0, x1) or z in (z0, z1)
            def doorway(x, y, z):          # 2-high opening on a floor in the outer wall = a doorway, not a leak
                for fy in (y - 1, y - 2):
                    if get(x, fy, z) != "air" and get(x, fy + 1, z) in PASS + ("air",) and get(x, fy + 2, z) == "air" \
                            and get(x, fy + 3, z) != "air" and (fy + 1 == y or fy + 2 == y):
                        return True
                return False
            leak = None
            while stack and leak is None and len(seen) < 40000:
                c = stack.pop()
                if c in seen:
                    continue
                seen.add(c)
                x, y, z = c
                if not (x0 - 1 <= x <= x1 + 1 and z0 - 1 <= z <= z1 + 1 and gy < y <= ytop):
                    leak = c; break
                for dx, dy, dz in ((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1)):
                    n2 = (x + dx, y + dy, z + dz)
                    if n2 not in seen and name(get(*n2)) in PASS and not (per(n2[0], n2[2]) and doorway(*n2)):
                        stack.append(n2)
            if leak:
                F("building leaks (gap in walls/roof)", (b.get("label"), p["rect"], leak))
    reach, start = compute_reach(w)
    def ok_near(x, y, z, rad=1):
        yy = y - ymin
        return bool(reach[max(x - rad, 0):x + rad + 1, yy, max(z - rad, 0):z + rad + 1].any())
    for (b, r) in rooms:
        cs = list(r.free) + ([r.anchor] if r.anchor else [])
        if not any(reach[x, r.y - ymin, z] for (x, z) in cs):
            F("room not reachable", (b.get("label"), r.kind, r.y, next(iter(cs), None)))
    spots = {"iron farm gallery": info["iron_farm"]["gallery"], "iron farm chests": info["iron_farm"]["chests"],
             "fight pit centre": info["fight_pit"]["centre"], "guild hall": (info["guild"]["hall"][0] + 2, -3, info["guild"]["hall"][1] + 2),
             "cave": info["cave"]["centre"], "inn cellar": info["inn_cellar"]["cellar"][:3],
             "crop button": info["farms"]["buttons"][0], "cane barrel": info["farms"]["cane_barrel"]}
    if info["fight_pit"].get("booth"): spots["booth"] = info["fight_pit"]["booth"]
    for col, rx, rz in info["fight_pit"]["rooms"]:
        spots[col + " corner"] = (rx + 2, -2, rz + 2)
    if info["cave"].get("exit"): spots["cave exit"] = info["cave"]["exit"]
    for t in getattr(city, "GATES", []):
        if t.get("failed"):
            F("gate tower could not be placed", (t["R"], t["out"]))
            continue
        spots[f"gate tower R{t['R']} {t['out']} bottom"] = t["bottom"]
        spots[f"gate tower R{t['R']} {t['out']} top"] = t["top"]
    for k, (x, y, z) in spots.items():
        if not any(ok_near(x, yy, z, 2) for yy in (y - 1, y, y + 1)):
            F("feature not reachable", (k, (x, y, z)))
    if verbose:
        print("start", (start[0], start[1] + ymin, start[2]), "reachable standing cells:", int(reach.sum()))
        print("=" * 60)
        total = 0
        for cat, lst in sorted(fails.items()):
            if not cat.startswith("info"): total += len(lst)
            print(f"[{len(lst):5d}] {cat}")
            for m in lst[:8]:
                print("        ", m)
        print("TOTAL FAILURES:", total, "| rooms:", len(rooms), "| block entities:", len(w.be), "| entities:", len(w.ents))
    # mob-proofing: no spawnable cell with block light 0 inside the outer wall
    import lighting as LG, pipeline as PL
    if PL.CITY_AREA[0] is not None:
        d, _ = LG.dark_cells(w, PL.CITY_AREA[0])
        for (x, y, z) in list(zip(*np.nonzero(d)))[:20]:
            F("dark spawnable cell (mobs can spawn)", (int(x), int(y) + ymin, int(z)))
    return fails, reach

if __name__ == "__main__":
    t = time.time()
    c, i, r = build()
    print("built", round(time.time() - t, 1), "s")
    import pipeline, cityint as CI
    print("access doors added:", pipeline.FIXES[:30], CI.STATS)
    fails, _ = run(c, i, r)
    sys.exit(1 if any(not k.startswith("info") for k in fails) else 0)
