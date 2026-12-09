"""Strict validation of the generated town. Usage: python3 checks.py  (reads .vol.npy / .meta.pkl)"""
import pickle, sys, collections
import numpy as np
from mc import name, is_full, props, FACES, OPP

D = "/home/user/mesa-town/"
v = np.load(D + ".vol.npy")
meta = pickle.load(open(D + ".meta.pkl", "rb"))
pal, B, ymin = meta["pal"], meta["buildings"], meta["ymin"]
W, H, L = v.shape
VALID = set(open("/home/user/mesa-town/blocknames.txt").read().split())
VALID |= {"air", "water", "lava", "cave_air", "void_air"}
ALIAS = {"chain": "iron_chain"}            # 1.21 name -> 26.x name (WorldEdit/DFU upgrades it)

fails = collections.defaultdict(list)
def F(cat, msg):
    fails[cat].append(msg)

def get(x, y, z):
    if not (0 <= x < W and 0 <= z < L and ymin <= y < ymin + H):
        return "air"
    return pal[v[x, y - ymin, z]]

nm = [name(b) for b in pal]
used = set(np.unique(v).tolist())

# ---------------------------------------------------------------- 1. block names
for i in used:
    n = nm[i]
    if n not in VALID and ALIAS.get(n) not in VALID:
        F("invalid block name", pal[i])

def ids_where(pred):
    return [i for i in used if pred(nm[i], pal[i])]

def cells(pred):
    ids = ids_where(pred)
    if not ids:
        return []
    xs, ys, zs = np.nonzero(np.isin(v, ids))
    return [(int(x), int(y) + ymin, int(z)) for x, y, z in zip(xs, ys, zs)]

REPLACEABLE = ("air", "short_grass", "fern", "dead_bush", "tall_grass", "water", "snow")
PLANT_SOIL = ("grass_block", "dirt", "coarse_dirt", "podzol", "rooted_dirt", "moss_block", "mud", "farmland")
FLOWERS = ("poppy", "dandelion", "allium", "cornflower", "short_grass", "fern", "azure_bluet", "oxeye_daisy",
           "lily_of_the_valley", "red_tulip", "orange_tulip", "white_tulip", "pink_tulip", "blue_orchid")

# ---------------------------------------------------------------- 2. gravity blocks
for (x, y, z) in cells(lambda n, b: n in ("sand", "red_sand", "gravel") or n.endswith("concrete_powder")):
    if y > ymin and name(get(x, y - 1, z)) in REPLACEABLE:
        F("gravity block unsupported", (x, y, z))

# ---------------------------------------------------------------- 3. water containment
for (x, y, z) in cells(lambda n, b: n == "water"):
    for dx, dy, dz in ((1, 0, 0), (-1, 0, 0), (0, 0, 1), (0, 0, -1), (0, -1, 0)):
        n2 = name(get(x + dx, y + dy, z + dz))
        if n2 in ("air", "short_grass", "fern", "dead_bush") or (n2.endswith(("_carpet", "_pressure_plate", "torch"))) \
                or n2 in FLOWERS or n2.endswith(("wheat", "carrots", "potatoes", "beetroots")):
            if 0 <= x + dx < W and 0 <= z + dz < L:
                F("water can flow", ((x, y, z), (dx, dy, dz), n2))

# ---------------------------------------------------------------- 4. ladders
for (x, y, z) in cells(lambda n, b: n == "ladder"):
    f = props(get(x, y, z))["facing"]
    dx, _, dz = FACES[f]
    if not is_full(get(x - dx, y, z - dz)):
        F("ladder without solid backing", ((x, y, z), get(x - dx, y, z - dz)))

# ---------------------------------------------------------------- 5. doors
for (x, y, z) in cells(lambda n, b: n.endswith("_door")):
    p = props(get(x, y, z))
    if p["half"] == "lower":
        up = get(x, y + 1, z)
        if not up.endswith("]") or name(up) != name(get(x, y, z)) or props(up).get("half") != "upper":
            F("door missing upper half", (x, y, z))
        if not is_full(get(x, y - 1, z)) and "top" not in get(x, y - 1, z):
            F("door without floor", ((x, y, z), get(x, y - 1, z)))
    else:
        if props(get(x, y - 1, z)).get("half") != "lower":
            F("door upper without lower", (x, y, z))

# ---------------------------------------------------------------- 6. beds
for (x, y, z) in cells(lambda n, b: n.endswith("_bed")):
    p = props(get(x, y, z))
    dx, _, dz = FACES[p["facing"]]
    s = 1 if p["part"] == "foot" else -1
    o = get(x + dx * s, y, z + dz * s)
    op = props(o) if name(o) == name(get(x, y, z)) else {}
    if op.get("part") != ("head" if s == 1 else "foot") or op.get("facing") != p["facing"]:
        F("bed half missing", (x, y, z))

# ---------------------------------------------------------------- 7. lanterns / bells / supports
def sturdy_top(b):        # can hold a standing lantern / carpet etc. on its top centre
    n = name(b); p = props(b)
    if is_full(b): return True
    if n.endswith("_slab") and p.get("type") in ("top", "double"): return True
    if n.endswith("_stairs") and p.get("half") == "top": return True
    if n.endswith(("_wall", "_fence")) or n in ("chain", "iron_bars", "lantern", "hopper"): return n != "lantern"
    if n in ("farmland", "dirt_path"): return True
    return False

for (x, y, z) in cells(lambda n, b: n in ("lantern", "soul_lantern")):
    p = props(get(x, y, z))
    if p["hanging"] == "true":
        a = get(x, y + 1, z)
        if not (is_full(a) or name(a) == "chain"):
            F("hanging lantern unsupported", ((x, y, z), a))
    else:
        if not sturdy_top(get(x, y - 1, z)):
            F("standing lantern unsupported", ((x, y, z), get(x, y - 1, z)))
for (x, y, z) in cells(lambda n, b: n == "bell"):
    p = props(get(x, y, z))
    if p["attachment"] == "ceiling" and not is_full(get(x, y + 1, z)):
        F("bell unsupported", (x, y, z))
    if p["attachment"] == "floor" and not sturdy_top(get(x, y - 1, z)):
        F("bell unsupported", (x, y, z))
for (x, y, z) in cells(lambda n, b: n.endswith(("_carpet", "_pressure_plate")) or n in ("rail", "redstone_wire")):
    if not sturdy_top(get(x, y - 1, z)) and not name(get(x, y - 1, z)).endswith(("_slab", "_stairs")):
        F("needs block below", ((x, y, z), get(x, y - 1, z)))
for (x, y, z) in cells(lambda n, b: n.endswith(("_torch",)) and "wall" not in n):
    if not sturdy_top(get(x, y - 1, z)):
        F("torch unsupported", (x, y, z))

# ---------------------------------------------------------------- 8. plants
for (x, y, z) in cells(lambda n, b: n in FLOWERS):
    if name(get(x, y - 1, z)) not in PLANT_SOIL:
        F("plant on wrong soil", ((x, y, z), get(x, y, z), get(x, y - 1, z)))
for (x, y, z) in cells(lambda n, b: n == "dead_bush"):
    s = name(get(x, y - 1, z))
    if not (s in PLANT_SOIL or s in ("sand", "red_sand") or s.endswith("terracotta")):
        F("dead bush on wrong soil", ((x, y, z), s))
for (x, y, z) in cells(lambda n, b: n in ("wheat", "carrots", "potatoes", "beetroots")):
    if name(get(x, y - 1, z)) != "farmland":
        F("crop not on farmland", (x, y, z))
for (x, y, z) in cells(lambda n, b: n == "cactus"):
    s = name(get(x, y - 1, z))
    if s not in ("sand", "red_sand", "cactus"):
        F("cactus on wrong soil", (x, y, z))
    for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        if get(x + dx, y, z + dz) != "air":
            F("cactus touching block", ((x, y, z), get(x + dx, y, z + dz)))
for (x, y, z) in cells(lambda n, b: n == "lily_pad"):
    if name(get(x, y - 1, z)) != "water":
        F("lily pad not on water", (x, y, z))
for (x, y, z) in cells(lambda n, b: n.endswith("_sapling") and not n.startswith("potted")):
    if name(get(x, y - 1, z)) not in PLANT_SOIL:
        F("sapling soil", (x, y, z))
# farmland hydration (water within 4, same level or one above)
wcells = set(cells(lambda n, b: n == "water"))
for (x, y, z) in cells(lambda n, b: n == "farmland"):
    if not any((x + dx, y + dy, z + dz) in wcells for dx in range(-4, 5) for dz in range(-4, 5) for dy in (0, 1)):
        F("farmland dry", (x, y, z))
    if get(x, y + 1, z) not in ("air",) and not name(get(x, y + 1, z)) in ("wheat", "carrots", "potatoes", "beetroots"):
        if is_full(get(x, y + 1, z)):
            F("farmland covered (turns to dirt)", (x, y, z))
for i in used:
    if "leaves" in nm[i] and props(pal[i]).get("persistent") != "true":
        F("leaves will decay", pal[i])

# ---------------------------------------------------------------- 9. per-building leak test + lighting
PASS_N = ("air", "lantern", "chain")
def passable_leak(b):
    n = name(b)
    return n in PASS_N or n in FLOWERS
for bi, info in enumerate(B):
    for r in info["rooms"]:
        if not r.get("lit"):
            F("room without light", (info["name"], r["kind"], r["y"]))
    if not info.get("leakcheck"):
        continue
    bx0, by0, bz0, bx1, by1, bz1 = info["bbox"]
    seen = set(); stack = []
    for lv in info["levels"]:
        x0, z0, x1, z1 = lv["rect"]; y = lv["y"] + 1
        hole = info.get("hole")
        for x in range(x0 + 1, x1):
            for z in range(z0 + 1, z1):
                if hole and hole[0] - 1 <= x <= hole[2] + 1 and hole[1] - 1 <= z <= hole[3] + 1:
                    continue
                if passable_leak(get(x, y + 1, z)):
                    stack.append((x, y + 1, z))
    leak = None
    while stack and leak is None:
        c = stack.pop()
        if c in seen:
            continue
        seen.add(c)
        x, y, z = c
        if not (bx0 <= x <= bx1 and bz0 <= z <= bz1 and by0 <= y <= by1) or len(seen) > 60000:
            leak = c; break
        for dx, dy, dz in ((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1)):
            n2 = (x + dx, y + dy, z + dz)
            if n2 not in seen and passable_leak(get(*n2)):
                stack.append(n2)
    if leak:
        F("building leaks (hole in walls/roof)", (info["name"], leak))

# ---------------------------------------------------------------- 10. walkability (path from main gate)
P_N = set()
for i in used:
    n = nm[i]; p = props(pal[i])
    if n in ("air", "cave_air", "ladder", "lantern", "chain", "dead_bush", "lily_pad", "snow") or n in FLOWERS \
            or n.endswith(("_carpet", "_pressure_plate", "_door", "_sign", "_banner", "_button", "torch")) \
            or n in ("wheat", "carrots", "potatoes", "beetroots", "lever", "rail") or n.endswith("fence_gate") \
            or (n.endswith("_trapdoor") and p.get("open") == "true"):
        P_N.add(i)
passable = np.isin(v, list(P_N))
support_ids = [i for i in used if i not in P_N and nm[i] not in ("water", "lava", "cactus", "campfire")
               and not nm[i].endswith(("_fence", "_wall", "iron_bars", "_pane")) and nm[i] != "iron_bars"]
support = np.isin(v, support_ids)
ladder = np.isin(v, [i for i in used if nm[i] == "ladder"])
stand = np.zeros_like(passable)
stand[:, 1:-1, :] = passable[:, 1:-1, :] & passable[:, 2:, :] & support[:, :-2, :]
node = stand | ladder
start = (300, 1, 597)
assert node[start[0], start[1] - ymin, start[2]], ("start not standable", get(*start), get(300, 0, 597))
reach = np.zeros_like(node)
dq = collections.deque([(start[0], start[1] - ymin, start[2])]); reach[start[0], start[1] - ymin, start[2]] = True
while dq:
    x, y, z = dq.popleft()
    cand = []
    lad = ladder[x, y, z]
    for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        nx, nz = x + dx, z + dz
        if not (0 <= nx < W and 0 <= nz < L):
            continue
        for dy in (1, 0, -1, -2, -3):
            ny = y + dy
            if not (0 < ny < H - 2):
                continue
            if dy == 1 and not (passable[x, y + 2, z] or lad):
                continue
            if dy < 0 and not all(passable[nx, y + k, nz] for k in range(dy + 1, 2)):
                continue        # need clear drop column
            if node[nx, ny, nz]:
                cand.append((nx, ny, nz))
                if not ladder[nx, ny, nz]:
                    break
    if lad or (y + 1 < H and ladder[x, y + 1, z]):
        for dy in (1, -1):
            if 0 < y + dy < H - 1 and (ladder[x, y + dy, z] or (stand[x, y + dy, z] and dy == 1) or stand[x, y + dy, z]):
                cand.append((x, y + dy, z))
    if y > 0 and ladder[x, y - 1, z]:
        cand.append((x, y - 1, z))
    for c in cand:
        if not reach[c]:
            reach[c] = True; dq.append(c)
print("reachable standing cells:", int(reach.sum()))

def reachable_near(x, y, z, rad=0):
    yy = y - ymin
    return bool(reach[x - rad:x + rad + 1, yy, z - rad:z + rad + 1].any())

for info in B:
    for (x, y, z, f) in info["doors"][:1]:
        dx, _, dz = FACES[f]
        if not reachable_near(x + dx, y, z + dz):
            F("front door not reachable from the main gate", (info["name"], (x, y, z, f)))
    for r in info["rooms"]:
        x0, z0, x1, z1 = r["rect"]; yy = r["y"] + 1 - ymin
        if not reach[x0 + 1:x1, yy, z0 + 1:z1].any():
            F("room not reachable", (info["name"], r["kind"], r["y"]))

np.save(D + ".reach.npy", np.packbits(reach))
# ---------------------------------------------------------------- report
print("=" * 60)
total = 0
for cat, lst in sorted(fails.items()):
    total += len(lst)
    print(f"[{len(lst):5d}] {cat}")
    for m in lst[:6]:
        print("        ", m)
print("TOTAL FAILURES:", total, "| buildings:", len(B), "| rooms:", sum(len(b["rooms"]) for b in B))
sys.exit(1 if total else 0)
