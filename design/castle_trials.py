"""The trial chamber under Canyon City's keep: a REAL vanilla trial chamber with a quiet farm in it.

User: "the trial farm is not vanilla looking, trials dont just spawn like that" -> chose "vanilla look + hidden farm".

 - The chamber is laid out and placed by design/vstruct/jigsaw.py (our port of the game's JigsawPlacement) from the game's
   own trial_chambers pools and templates, read from the 1.21.11 jar. Spawners stand on floors in real rooms, with the
   vanilla configs, vaults, pots, dispensers, beds, chests, as the game makes them. Its structure start is written too,
   so /locate and the game treat it as a trial chamber.
 - It sits deep under the keep (start height -20, the top of the vanilla range) and the keep's secret spiral stair
   (lib/mesa-town/v2/trial.py, behind the fireplace) is continued down to it, with a short tuff corridor into the chamber.
 - The farm (1-2 spawner rooms): the floor around the spawner is swapped for matching bottom slabs (half a block lower)
   with hoppers right under them; anything dropped on the floor is pulled down and carried to a double chest in a
   small hidden cellar below, reached by a side tunnel off the same spiral stair. Nothing else in the room changes.
 - Layout is chosen by trying seeds until it fits under the keep, clear of the stair, with rooms that can be rigged
   and everything reachable on foot (walk check). Everything is computed in a virtual stone block first, so the two
   GitHub Actions stripes that share the chamber build exactly the same thing; each then writes the chunks it owns.
"""
import os, sys, collections
HERE = os.path.dirname(os.path.realpath(__file__))
sys.path[:0] = [os.path.join(HERE, "vstruct"), os.path.join(HERE, "..", "lib")]
import anvil as A
import core, jigsaw
from core import BB

CITY_X0, CITY_Z0, CITY_DY = 4900, 4500, 70        # city local (0,0,0) -> world
C = 300; GY = 42                                    # keep centre and keep floor (city local)
SX, SZ = CITY_X0 + C - 3, CITY_Z0 + C - 3           # spiral 5x5 min corner (world)
GYW = GY + CITY_DY                                  # keep floor, world y (112)
BOX_BOTTOM = -4 + CITY_DY                           # lowest city-box layer (world 66)
RING = [(4, 4), (3, 4), (2, 4), (1, 4), (0, 4), (0, 3), (0, 2), (0, 1), (0, 0), (1, 0), (2, 0), (3, 0), (4, 0),
        (4, 1), (4, 2), (4, 3)]
BULB = "waxed_copper_bulb[lit=true,powered=false]"
STAIR_COL = (SX - 2, SZ - 2, SX + 6, SZ + 6)        # the spiral and its walls, +1 margin
OPP = {"north": "south", "south": "north", "east": "west", "west": "east"}

PASS = ("air", "cave_air", "void_air", "water", "light", "cobweb", "ladder", "vine", "redstone_wire", "lever", "tripwire")
def name(s): return s.split("[")[0].replace("minecraft:", "")
def passable(s):
    n = name(s)
    return n in PASS or n.endswith(("_carpet", "_button", "_pressure_plate", "torch", "rail", "_sign", "_banner", "light"))

class Virtual:
    """canvas over a virtual block of untouched stone; records every block the chamber build sets"""
    def __init__(self):
        self.sets = {}; self.bes = {}; self.starts = []
    def exists(self, x, z): return True
    def get(self, x, y, z): return self.sets.get((x, y, z), "stone")
    def set(self, x, y, z, s):
        self.sets[(x, y, z)] = s; self.bes.pop((x, y, z), None)
    def set_be(self, x, y, z, bid, data): self.bes[(x, y, z)] = (bid, data)
    def first_free(self, x, z): return 400
    def height(self, x, z, *a, **k): return 400
    def add_start(self, sid, cx, cz, pieces, bb, references=0): self.starts.append((sid, cx, cz, pieces, bb))
    def touched(self, x, y, z): return (x, y, z) in self.sets

# ------------------------------------------------------------------ spiral stair (continuation of trial.spiral)
def spiral(v, bottom_feet, ytop=BOX_BOTTOM + 2):
    """the keep spiral from the city-box bottom down to feet bottom_feet; returns {feet y: ring cell (x, z)}"""
    steps = GYW + 1 - bottom_feet
    for x in range(SX - 1, SX + 6):
        for z in range(SZ - 1, SZ + 6):
            for y in range(bottom_feet - 1, BOX_BOTTOM):
                v.set(x, y, z, "tuff_bricks" if (x in (SX - 1, SX + 5) or z in (SZ - 1, SZ + 5)) else "polished_tuff")
    at = {}
    for k in range(0, steps + 1):
        rx, rz = RING[k % 16]; x, z = SX + rx, SZ + rz; ys = GYW - k
        if ys >= BOX_BOTTOM: continue
        px, pz = RING[(k - 1) % 16]
        tdir = {(1, 0): "east", (-1, 0): "west", (0, 1): "south", (0, -1): "north"}.get((rx - px, rz - pz), "west")
        v.set(x, ys, z, "polished_tuff" if k == steps else f"tuff_brick_stairs[facing={OPP[tdir]},half=bottom,shape=straight,waterlogged=false]")
        for h in range(1, 4):
            if ys + h <= ytop: v.set(x, ys + h, z, "air")
        at[ys + 1] = (x, z)
        if k % 4 == 2 and k < steps:
            ix = x + (1 if rx == 0 else -1 if rx == 4 else 0); iz = z + (1 if rz == 0 else -1 if rz == 4 else 0)
            if (ix, iz) != (x, z): v.set(ix, ys + 2, iz, "ochre_froglight[axis=y]")
    return at

def door_out(x, z):
    """the outer-wall cell next to ring cell (x, z) and the outward direction"""
    rx, rz = x - SX, z - SZ
    if rx == 0: return (x - 2, z), (-1, 0)
    if rx == 4: return (x + 2, z), (1, 0)
    if rz == 0: return (x, z - 2), (0, -1)
    return (x, z + 2), (0, 1)

def tunnel(v, path, feet, open_end=False):
    """carve a 1x2 tunnel along path (list of (x, z)) at feet y; floor tuff bricks, lining polished tuff, bulbs"""
    for i, (x, z) in enumerate(path):
        v.set(x, feet - 1, z, "tuff_bricks")
        v.set(x, feet, z, "air"); v.set(x, feet + 1, z, "air")
        v.set(x, feet + 2, z, BULB if i % 6 == 3 else "polished_tuff")
        for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            if (x + dx, z + dz) in path: continue
            for y in (feet, feet + 1):
                if not v.touched(x + dx, y, z + dz): v.set(x + dx, y, z + dz, "polished_tuff")

def lpath(a, b, xfirst):
    (x0, z0), (x1, z1) = a, b; out = [(x0, z0)]; x, z = x0, z0
    for axis in ((0, 1) if xfirst else (1, 0)):
        while (x, z)[axis] != (x1, z1)[axis]:
            if axis == 0: x += 1 if x1 > x else -1
            else: z += 1 if z1 > z else -1
            out.append((x, z))
    return out

def clear_path(v, path, feet, margin=1):
    """every cell of the tunnel (and its lining) is untouched rock and outside the stair column"""
    for (x, z) in path:
        for dx in range(-margin, margin + 1):
            for dz in range(-margin, margin + 1):
                for y in range(feet - 1, feet + 3):
                    if v.touched(x + dx, y, z + dz): return False
    return True

# ------------------------------------------------------------------ farm rigging
SLAB = {"tuff_bricks": "tuff_brick_slab", "chiseled_tuff_bricks": "tuff_brick_slab", "polished_tuff": "polished_tuff_slab",
        "chiseled_tuff": "tuff_slab", "tuff": "tuff_slab", "stone_bricks": "stone_brick_slab", "deepslate_tiles": "deepslate_tile_slab"}
def slab_for(b):
    n = name(b)
    if n in SLAB: return SLAB[n]
    if "copper" in n and "bulb" not in n and "door" not in n and "trapdoor" not in n:
        ox = next((o for o in ("exposed", "weathered", "oxidized") if o in n), "")
        return f"waxed_{ox + '_' if ox else ''}cut_copper_slab"
    return None

GROUND_MOBS = ("melee/", "ranged/", "slow_ranged/", "small_melee/baby_zombie", "small_melee/slime", "small_melee/cave_spider")

def rig(v, sp, cfg):
    """try to rig the room of spawner sp -> dict or None (nothing changed when None)"""
    sx, sy, sz = sp; yf = sy - 1
    if not any(cfg.startswith("minecraft:trial_chamber/" + g) for g in GROUND_MOBS): return None
    # floor cells: flood from around the spawner over level floor (full block at yf, 2 air above), within 7
    seen = set(); q = collections.deque([(sx + dx, sz + dz) for dx in (-1, 0, 1) for dz in (-1, 0, 1) if dx or dz]); cells = []
    while q:
        x, z = q.popleft()
        if (x, z) in seen or max(abs(x - sx), abs(z - sz)) > 7: continue
        seen.add((x, z))
        fb = v.get(x, yf, z)
        if not (v.touched(x, yf, z) and slab_for(fb) and (x, yf, z) not in v.bes and passable(v.get(x, sy, z)) and passable(v.get(x, sy + 1, z))):
            continue
        cells.append((x, z))
        q.extend([(x + 1, z), (x - 1, z), (x, z + 1), (x, z - 1)])
    if len(cells) < 25: return None
    # hopper network at yf-1: rows along x into the spine x = sx, spine along z to the end, then down to the cellar
    zs = [z for _, z in cells]; zmax = max(zs); zmin = min(zs)
    hop = {}
    for (x, z) in cells:
        for xx in range(min(x, sx), max(x, sx) + 1):
            if xx != sx: hop[(xx, z)] = "east" if xx < sx else "west"
    zend = zmax + 1
    for z in range(min(zmin, sz), zend):
        hop[(sx, z)] = "south"
    hop[(sx, zend)] = "down"
    # cellar under the spine end: air x sx-2..sx+2, z zend-2..zend+2, feet yf-5..yf-4; shell around it
    cx0, cx1, cz0, cz1 = sx - 2, sx + 2, zend - 2, zend + 2; cf = yf - 5
    need = [(x, yf - 1, z) for (x, z) in hop] + [(sx, y, zend) for y in range(cf + 1, yf - 1)]
    need += [(x, y, z) for x in range(cx0 - 1, cx1 + 2) for z in range(cz0 - 1, cz1 + 2) for y in range(cf - 1, cf + 3)]
    # the hoppers + cellar may replace the template's own solid filler (tuff etc.) but never air, a room or a block entity
    if any(v.touched(*c) and (passable(v.get(*c)) or c in v.bes) for c in need): return None
    if any(v.touched(x, yf - 2, z) and passable(v.get(x, yf - 2, z)) for (x, z) in hop): return None   # no hopper visible from below
    if any(STAIR_COL[0] <= x <= STAIR_COL[2] and STAIR_COL[1] <= z <= STAIR_COL[3] for (x, _, z) in need): return None
    # way down to the cellar: a trapdoor in the floor + ladder, at an outermost cell of the last row over the cellar
    row = [x for (x, z) in cells if z == zmax]
    shaft = None
    for x in (sx + 1, sx + 2, sx - 2):
        if x in row and (x > sx and x == max(row) or x < sx and x == min(row)):
            shaft = (x, zmax); break
    if shaft is None: return None
    return dict(cells=cells, hop=hop, zend=zend, cellar=(cx0, cx1, cz0, cz1, cf), sp=sp, yf=yf, cfg=cfg, shaft=shaft)

def apply_rig(v, r):
    sx, sy, sz = r["sp"]; yf = r["yf"]; cx0, cx1, cz0, cz1, cf = r["cellar"]; zend = r["zend"]
    for (x, z) in r["cells"]:
        v.set(x, yf, z, slab_for(v.get(x, yf, z)) + "[type=bottom,waterlogged=false]")
    for (x, z), f in r["hop"].items():
        v.set(x, yf - 1, z, f"hopper[enabled=true,facing={f}]"); v.set_be(x, yf - 1, z, "minecraft:hopper", {})
    for x in range(cx0 - 1, cx1 + 2):
        for z in range(cz0 - 1, cz1 + 2):
            for y in range(cf - 1, cf + 3):
                edge = x in (cx0 - 1, cx1 + 1) or z in (cz0 - 1, cz1 + 1) or y in (cf - 1, cf + 2)
                if (x, y, z) == (sx, cf + 2, zend): continue    # the hopper in the ceiling
                v.set(x, y, z, ("tuff_bricks" if y == cf - 1 else "polished_tuff") if edge else "air")
    for y in range(cf + 1, yf - 1):                        # vertical hopper drop through the cellar ceiling into the chest
        v.set(sx, y, zend, "hopper[enabled=true,facing=down]"); v.set_be(sx, y, zend, "minecraft:hopper", {})
    for (x, z) in ((cx0, cz0), (cx1, cz0), (cx0, cz1), (cx1, cz1)):
        v.set(x, cf + 2, z, BULB)
    v.set(sx, cf, zend, "chest[facing=south,type=left,waterlogged=false]"); v.set_be(sx, cf, zend, "minecraft:chest", {})
    v.set(sx - 1, cf, zend, "chest[facing=south,type=right,waterlogged=false]"); v.set_be(sx - 1, cf, zend, "minecraft:chest", {})
    v.set(sx + 1, cf, zend, "hopper[enabled=true,facing=down]"); v.set_be(sx + 1, cf, zend, "minecraft:hopper", {})   # spare
    v.set(sx + 1, cf, zend, "air"); v.bes.pop((sx + 1, cf, zend), None)
    lx, lz = r["shaft"]
    v.bes.pop((lx, yf - 1, lz), None)
    for y in range(cf, yf):
        v.set(lx, y, lz, "ladder[facing=north,waterlogged=false]")
        v.set(lx, y, lz + 1, "polished_tuff" if cf <= y <= cf + 2 else "tuff_bricks")     # ladder backing
    v.set(lx, yf, lz, "waxed_copper_trapdoor[facing=north,half=bottom,open=false,powered=false,waterlogged=false]")

# ------------------------------------------------------------------ walk check
def walk(v, start, box, stair_cells):
    """BFS over feet cells (passable feet + head, solid below, steps up/down 1; ladders climb)"""
    x0, y0, z0, x1, y1, z1 = box
    pas = lambda b: passable(b) or name(b).endswith(("_door", "trapdoor", "fence_gate"))
    def solid(x, y, z): return not pas(v.get(x, y, z))
    def ok(x, y, z):
        return pas(v.get(x, y, z)) and pas(v.get(x, y + 1, z)) and (solid(x, y - 1, z) or name(v.get(x, y, z)) == "ladder" or name(v.get(x, y, z)) == "water")
    seen = {start}; q = collections.deque([start])
    while q:
        x, y, z = q.popleft()
        for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1), (0, 0)):
            for dy in (-1, 0, 1):
                n = (x + dx, y + dy, z + dz)
                if n in seen or not (x0 <= n[0] <= x1 and y0 <= n[1] <= y1 and z0 <= n[2] <= z1): continue
                if (dx, dz) == (0, 0) and not (dy == 1 and name(v.get(x, y, z)) in ("ladder", "water")) and not (dy == -1 and not solid(x, y - 1, z)):
                    continue
                if dy == 1 and not pas(v.get(x, y + 2, z)): continue          # head room to step up
                drop = (dx, dz) != (0, 0) and dy == 0 and pas(v.get(*n)) and pas(v.get(n[0], n[1] + 1, n[2]))   # walk off a ledge
                if ok(*n) or drop or (dx, dz) == (0, 0) and dy == -1 and pas(v.get(*n)):
                    seen.add(n); q.append(n)
    return seen

# ------------------------------------------------------------------ build
def design(seed, ccx, ccz, start_y=-20, log=print):
    v = Virtual()
    ps = jigsaw.layout(v, "trial_chambers", seed, ccx, ccz, start_y=start_y)
    if not ps: log(f"  seed {seed} {(ccx, ccz)}: no layout"); return None
    box = BB(min(p.box.x0 for p in ps), min(p.box.y0 for p in ps), min(p.box.z0 for p in ps),
             max(p.box.x1 for p in ps), max(p.box.y1 for p in ps), max(p.box.z1 for p in ps))
    if box.y1 > BOX_BOTTOM - 12: return None
    # pieces under the stair column are fine as long as the spiral stops above them
    col_top = max([p.box.y1 for p in ps if p.box.x1 >= STAIR_COL[0] - 3 and p.box.x0 <= STAIR_COL[2] + 3
                   and p.box.z1 >= STAIR_COL[1] - 3 and p.box.z0 <= STAIR_COL[3] + 3], default=-999)
    jigsaw.place(v, "trial_chambers", seed, ccx, ccz, ps)
    spawners = {p: str(d[1].get("normal_config", "")) for p, d in v.bes.items() if "trial_spawner" in d[0]}
    rigs = []
    for sp, cfg in sorted(spawners.items(), key=lambda kv: abs(kv[0][0] - SX) + abs(kv[0][2] - SZ)):
        if len(rigs) == 2: break
        if any(abs(sp[0] - r["sp"][0]) < 16 and abs(sp[2] - r["sp"][2]) < 16 for r in rigs): continue
        r = rig(v, sp, cfg)
        if r: apply_rig(v, r); rigs.append(r)
    if not rigs: log(f"  seed {seed} {(ccx, ccz)}: no riggable spawner"); return None
    # connector: chamber walkable cells on the rock edge nearest the stair, at a feet level the stair can reach
    cand = []
    for (x, y, z), s in v.sets.items():
        if not (passable(s) and passable(v.get(x, y + 1, z)) and not passable(v.get(x, y - 1, z))): continue
        for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            if not v.touched(x + dx, y, z + dz) and not v.touched(x + dx, y + 1, z + dz):
                cand.append((abs(x + dx - (SX + 2)) + abs(z + dz - (SZ + 2)), (x, y, z), (x + dx, z + dz)))
    cand.sort()
    feets = [r["cellar"][4] for r in rigs]
    tried = 0; rej = collections.Counter()
    for _, T, R in cand:
        if tried >= 8: break
        feet = T[1]
        bottom = feet
        if bottom - 2 <= col_top: rej["col_top"] += 1; continue      # the spiral would cut into a room below
        at = spiral_at(bottom)
        plan = []
        for f, goal in [(feet, R)]:
            if f not in at: plan = None; rej["not_in_spiral"] += 1; break
            _, dvec = door_out(*at[f])
            start = (at[f][0] + dvec[0], at[f][1] + dvec[1])
            best = None
            for xf in (True, False):
                p = lpath(start, goal, xf)
                body = [c for c in p[1:-1] if not (STAIR_COL[0] <= c[0] <= STAIR_COL[2] and STAIR_COL[1] <= c[1] <= STAIR_COL[3])]
                if clear_path(v, body, f): best = p; break
            if best is None: plan = None; rej["path_blocked"] += 1; break
            plan.append((f, best))
        if not plan: continue
        tried += 1
        vv = Virtual(); vv.sets = dict(v.sets); vv.bes = dict(v.bes); vv.starts = v.starts
        at = spiral(vv, bottom)
        for f, p in plan:
            tunnel(vv, p, f)
        st = (at[min(at)][0], min(at), at[min(at)][1])
        reach = walk(vv, st, (box.x0 - 40, box.y0 - 10, box.z0 - 40, box.x1 + 40, BOX_BOTTOM + 3, box.z1 + 40), at)
        targets = {f"chest {i}": (r["sp"][0], r["cellar"][4], r["zend"] + 1) for i, r in enumerate(rigs)}
        for i, r in enumerate(rigs):
            targets[f"rigged spawner {i}"] = (r["sp"][0] + 2, r["sp"][1], r["sp"][2])
        vaults = [p for p, d in vv.bes.items() if d[0] == "minecraft:vault"]
        near = lambda t: any((t[0] + a, t[1] + b, t[2] + c) in reach for a in range(-2, 3) for b in (-1, 0, 1) for c in range(-2, 3))
        miss = [k for k, t in targets.items() if not near(t)]
        vreach = sum(near(p) for p in vaults); sreach = sum(near(p) for p in spawners)
        log(f"  seed {seed} chunk {(ccx, ccz)}: connector {T}, reach {len(reach)}, spawners {sreach}/{len(spawners)}, vaults {vreach}/{len(vaults)}, missing {miss}")
        if miss: continue
        info = dict(seed=seed, chunk=(ccx, ccz), box=box.ints(), rigs=[(r["sp"], r["cfg"], len(r["cells"]), r["cellar"]) for r in rigs],
                    connector=T, stair_bottom=min(at), spawners=len(spawners), spawners_reached=sreach,
                    vaults=len(vaults), vaults_reached=vreach, reach=len(reach))
        return vv, info
    log(f"  seed {seed} {(ccx, ccz)}: no connector; {len(cand)} candidates, col_top {col_top}, cellar feet {feets}, {dict(rej)}")
    return None

def spiral_at(bottom_feet):
    """feet y -> ring cell of the spiral (no writes)"""
    at = {}
    for k in range(0, GYW + 1 - bottom_feet + 1):
        rx, rz = RING[k % 16]; ys = GYW - k
        if ys < BOX_BOTTOM: at[ys + 1] = (SX + rx, SZ + rz)
    return at

CHOSEN = [(7, (324, 303))]       # found by the full search below (seed, start chunk); tried first so builds are fast

def choose(log=print):
    for seed, (cx, cz) in CHOSEN:
        r = design(seed, cx, cz, log=log)
        if r and r[1]["spawners_reached"] >= 0.8 * r[1]["spawners"]:
            return r
    for seed in range(1, 200):
        for (dx, dz) in ((4, 0), (-4, 0), (0, 4), (0, -4), (4, 4), (-4, -4), (4, -4), (-4, 4)):
            r = design(seed, (SX + 2 >> 4) + dx, (SZ + 2 >> 4) + dz, log=log)
            if r:
                vv, info = r
                if info["spawners_reached"] >= 0.8 * info["spawners"]:
                    return r
                log(f"  seed {seed}: only {info['spawners_reached']}/{info['spawners']} spawners reachable")
    raise RuntimeError("no trial chamber layout fits under the keep")

def build(W, log=print):
    """design (deterministic) + write the owned chunks of W (an anvil.AnvilWorld, possibly clipped to columns)"""
    vv, info = choose(log)
    log(f"castle trial chamber: {info}")
    cv = core.Canvas(W)
    for (x, y, z), s in vv.sets.items():
        if W.owns(x >> 4): cv.set(x, y, z, s)
    for (x, y, z), (bid, data) in vv.bes.items():
        if W.owns(x >> 4) and (x, y, z) in vv.sets: cv.set_be(x, y, z, bid, data)
    for sid, cx, cz, pieces, bb in vv.starts:
        cv.add_start(sid, cx, cz, pieces, bb)
    cv.flush(); W.save()
    return vv, info

if __name__ == "__main__":
    vv, info = choose()
    print(info)
