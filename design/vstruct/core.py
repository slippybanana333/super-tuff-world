"""Core of the vanilla-structure port (Minecraft 26.4 code, decompiled, re-written in Python).

- BoundingBox, Direction, block-state rotate/mirror (StructurePiece.placeBlock semantics)
- Piece: the StructurePiece base (orientation -> world coords, generateBox, placeBlock, chests, spawners)
- Canvas: block read/write over an AnvilWorld with per-chunk caches; collects block entities, entities and the
  chunk "structures" data (starts + References) so the game treats the structures as its own
  (eyes of ender, /locate, structure mob spawns)."""
import math, os, sys
import numpy as np
from nbtlib import tag
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "lib"))
import anvil as A

# ------------------------------------------------------------------ directions
N, E, S, W = "north", "east", "south", "west"
HORIZ = (N, E, S, W)                       # Direction.Plane.HORIZONTAL order
DVEC = {N: (0, -1), S: (0, 1), W: (-1, 0), E: (1, 0)}
D2D = {S: 0, W: 1, N: 2, E: 3}            # get2DDataValue
OPP = {N: S, S: N, E: W, W: E, "up": "down", "down": "up"}
CW = {N: E, E: S, S: W, W: N}

def rand_dir(r):
    return HORIZ[r.next_int(4)]

class BB:
    __slots__ = ("x0", "y0", "z0", "x1", "y1", "z1")
    def __init__(self, x0, y0, z0, x1, y1, z1):
        self.x0, self.y0, self.z0 = min(x0, x1), min(y0, y1), min(z0, z1)
        self.x1, self.y1, self.z1 = max(x0, x1), max(y0, y1), max(z0, z1)
    def intersects(self, o):
        return self.x1 >= o.x0 and self.x0 <= o.x1 and self.z1 >= o.z0 and self.z0 <= o.z1 and self.y1 >= o.y0 and self.y0 <= o.y1
    def inside(self, x, y, z):
        return self.x0 <= x <= self.x1 and self.y0 <= y <= self.y1 and self.z0 <= z <= self.z1
    def move(self, dx, dy, dz):
        self.x0 += dx; self.x1 += dx; self.y0 += dy; self.y1 += dy; self.z0 += dz; self.z1 += dz
    def xs(self): return self.x1 - self.x0 + 1
    def ys(self): return self.y1 - self.y0 + 1
    def zs(self): return self.z1 - self.z0 + 1
    def center(self):
        return (self.x0 + (self.x1 - self.x0 + 1) // 2, self.y0 + (self.y1 - self.y0 + 1) // 2, self.z0 + (self.z1 - self.z0 + 1) // 2)
    def ints(self):
        return [self.x0, self.y0, self.z0, self.x1, self.y1, self.z1]
    def copy(self):
        return BB(self.x0, self.y0, self.z0, self.x1, self.y1, self.z1)
    def __repr__(self):
        return f"BB{tuple(self.ints())}"

def orient_box(fx, fy, fz, ox, oy, oz, w, h, d, direction):
    if direction == N:
        return BB(fx + ox, fy + oy, fz - d + 1 + oz, fx + w - 1 + ox, fy + h - 1 + oy, fz + oz)
    if direction == W:
        return BB(fx - d + 1 + oz, fy + oy, fz + ox, fx + oz, fy + h - 1 + oy, fz + w - 1 + ox)
    if direction == E:
        return BB(fx + oz, fy + oy, fz + ox, fx + d - 1 + oz, fy + h - 1 + oy, fz + w - 1 + ox)
    return BB(fx + ox, fy + oy, fz + oz, fx + w - 1 + ox, fy + h - 1 + oy, fz + d - 1 + oz)

def make_box(x, y, z, direction, w, h, d):
    if direction in (N, S):
        return BB(x, y, z, x + w - 1, y + h - 1, z + d - 1)
    return BB(x, y, z, x + d - 1, y + h - 1, z + w - 1)

# ------------------------------------------------------------------ block states
def parse(s):
    if "[" in s:
        n, p = s[:-1].split("[", 1)
        return n, dict(kv.split("=", 1) for kv in p.split(","))
    return s, {}
def fmt(n, p):
    return n + ("[" + ",".join(f"{k}={v}" for k, v in sorted(p.items())) + "]" if p else "")

DIR_DEFAULT = ("stairs", "door", "ladder", "wall_torch", "button", "end_portal_frame", "chest", "furnace", "dispenser",
               "trapdoor", "fence_gate", "lever", "observer", "piston", "dropper", "hopper", "_head", "lectern", "barrel",
               "bed", "anvil", "loom", "stonecutter", "smoker", "glazed_terracotta", "campfire", "bell", "grindstone",
               "carved_pumpkin", "jack_o_lantern", "repeater", "comparator", "cocoa", "tripwire_hook", "shelf")
def with_defaults(n, p):
    if "facing" not in p and any(k in n for k in DIR_DEFAULT):
        p["facing"] = "down" if n in ("hopper",) else N
    if "door" in n and "trapdoor" not in n:
        p.setdefault("hinge", "left"); p.setdefault("half", "lower")
    return p

def _mirror_dir(d, mirror):
    if mirror == "lr":   # LEFT_RIGHT: north <-> south
        return {N: S, S: N}.get(d, d)
    if mirror == "fb":   # FRONT_BACK: east <-> west
        return {E: W, W: E}.get(d, d)
    return d
def _rot_dir(d, rot):
    for _ in range(rot):
        d = CW.get(d, d)
    return d
RAIL_ROT = {"north_south": "east_west", "east_west": "north_south", "ascending_east": "ascending_south",
            "ascending_south": "ascending_west", "ascending_west": "ascending_north", "ascending_north": "ascending_east",
            "south_east": "south_west", "south_west": "north_west", "north_west": "north_east", "north_east": "south_east"}
RAIL_LR = {"ascending_north": "ascending_south", "ascending_south": "ascending_north", "south_east": "north_east",
           "north_east": "south_east", "south_west": "north_west", "north_west": "south_west"}
RAIL_FB = {"ascending_east": "ascending_west", "ascending_west": "ascending_east", "south_east": "south_west",
           "south_west": "south_east", "north_east": "north_west", "north_west": "north_east"}

def transform(state, mirror, rot):
    """BlockState.mirror(mirror) then .rotate(rot); mirror in (None, 'lr', 'fb'), rot = quarter turns clockwise"""
    if mirror is None and rot == 0:
        return state
    n, p = parse(state)
    p = with_defaults(n, dict(p))
    flipped = False
    if mirror:
        if "facing" in p:
            nd = _mirror_dir(p["facing"], mirror)
            flipped = nd != p["facing"]
            if ("door" in n and "trapdoor" not in n):         # DoorBlock.mirror: rotate + cycle hinge
                p["hinge"] = "right" if p["hinge"] == "left" else "left"
            if n.endswith("_stairs") and p.get("shape", "straight") != "straight":
                p["shape"] = {"inner_left": "inner_right", "inner_right": "inner_left",
                              "outer_left": "outer_right", "outer_right": "outer_left"}[p["shape"]]
            p["facing"] = nd
        conn = {k: p[k] for k in HORIZ if k in p}
        if conn:
            for k in HORIZ:
                p.pop(k, None)
            for k, v in conn.items():
                p[_mirror_dir(k, mirror)] = v
        if "rotation" in p:
            r = int(p["rotation"])
            p["rotation"] = str((8 - r + 16) % 16 if mirror == "lr" else (16 - r) % 16)
        if "shape" in p and "rail" in n:
            p["shape"] = (RAIL_LR if mirror == "lr" else RAIL_FB).get(p["shape"], p["shape"])
    if rot:
        if "facing" in p:
            p["facing"] = _rot_dir(p["facing"], rot)
        if "axis" in p and rot % 2:
            p["axis"] = {"x": "z", "z": "x"}.get(p["axis"], p["axis"])
        conn = {k: p[k] for k in HORIZ if k in p}
        if conn:
            for k in HORIZ:
                p.pop(k, None)
            for k, v in conn.items():
                p[_rot_dir(k, rot)] = v
        if "rotation" in p:
            p["rotation"] = str((int(p["rotation"]) + 4 * rot) % 16)
        if "shape" in p and "rail" in n:
            s = p["shape"]
            for _ in range(rot):
                s = RAIL_ROT.get(s, s)
            p["shape"] = s
    return fmt(n, p)

AIRS = ("air", "cave_air", "void_air")
def is_air(s):
    return s.split("[")[0] in AIRS
LIQUID = ("water", "lava")
def is_liquid(s):
    return s.split("[")[0] in LIQUID or "waterlogged=true" in s
SOLID_RENDER_NOT = ("air", "cave_air", "water", "lava", "glass", "leaves", "torch", "chest", "slab", "stairs", "fence",
                    "pane", "bars", "door", "ladder", "rail", "carpet", "grass", "flower", "vine", "snow", "web", "spawner",
                    "lantern", "sign", "banner", "button", "lever", "plate", "chain", "bush", "fern", "kelp", "seagrass", "ice",
                    "portal", "frame", "candle", "bed", "wall", "farmland", "path", "sapling", "mushroom", "sugar_cane")
def solid_render(s):
    n = s.split("[")[0]
    return not any(k in n for k in SOLID_RENDER_NOT)

PLANT_KEYS = ("leaves", "sapling", "mushroom", "flower", "tulip", "fern", "bush", "vine", "lichen", "petals", "seagrass", "kelp",
              "lily", "roots", "propagule", "azalea", "dripleaf", "litter", "sugar_cane", "bamboo", "cactus", "cocoa", "dandelion",
              "poppy", "orchid", "allium", "bluet", "daisy", "cornflower", "lilac", "peony", "moss_carpet", "torchflower",
              "pitcher", "spore_blossom", "wildflowers", "bee_nest", "pumpkin", "melon", "sweet_berry")
def PLANTISH(n):
    """blocks the game places AFTER structures (trees, plants, snow cover): ignored by the *_WG heightmaps here"""
    if n in ("short_grass", "tall_grass", "snow", "short_dry_grass", "tall_dry_grass", "firefly_bush"):
        return True
    if n.endswith(("_log", "_wood")) and not n.startswith("stripped"):
        return True
    return any(k in n for k in PLANT_KEYS) and not n.endswith(("_block", "_planks")) and "stem" not in n
def _ground_wg(s):
    n = s.split("[")[0]
    return n not in AIRS and not PLANTISH(n)
def _ground_floor(s):
    n = s.split("[")[0]
    return n not in AIRS and not PLANTISH(n) and n not in LIQUID and n not in ("bubble_column",)

# ------------------------------------------------------------------ canvas over an Anvil world
class Canvas:
    def __init__(self, W):
        self.W = W; self.cache = {}; self.dirty = set(); self.bes = {}; self.starts = {}; self.refs = {}
    def _col(self, cx, cz):
        k = (cx, cz)
        if k not in self.cache:
            c = self.W.chunk(cx, cz, create=False)
            secs = {}
            if c is not None:
                for s in c["sections"]:
                    pal, idx = A.section_blocks(s)
                    secs[int(s["Y"])] = [list(pal), np.asarray(idx, np.int32).reshape(16, 16, 16), {p: i for i, p in enumerate(pal)}]
            self.cache[k] = (c, secs)
        return self.cache[k]
    def exists(self, x, z):
        return self._col(x >> 4, z >> 4)[0] is not None
    def get(self, x, y, z):
        c, secs = self._col(x >> 4, z >> 4)
        s = secs.get(y >> 4)
        if s is None:
            return "air"
        return s[0][s[1][y & 15, z & 15, x & 15]]
    def set(self, x, y, z, state):
        if not (A.MIN_Y <= y < A.MAX_Y):
            return
        c, secs = self._col(x >> 4, z >> 4)
        if c is None:
            return
        sy = y >> 4
        s = secs.get(sy)
        if s is None:
            s = secs[sy] = [["air"], np.zeros((16, 16, 16), np.int32), {"air": 0}]
        i = s[2].get(state)
        if i is None:
            i = s[2][state] = len(s[0]); s[0].append(state)
        s[1][y & 15, z & 15, x & 15] = i
        self.dirty.add((x >> 4, z >> 4))
        self.bes.pop((x, y, z), None)
    def set_be(self, x, y, z, bid, data):
        self.bes[(x, y, z)] = (bid, data); self.dirty.add((x >> 4, z >> 4))
    def height(self, x, z, kind="ocean_floor", ylo=-64, yhi=319):
        """top y of a non-air (ocean_floor: also non-liquid, non-plant) block"""
        for y in range(yhi, ylo - 1, -1):
            b = self.get(x, y, z)
            if is_air(b):
                continue
            if kind == "ocean_floor" and (is_liquid(b) or not solid_render(b) and "leaves" not in b):
                continue
            return y
        return ylo
    def top(self, x, z, kind="wg"):
        """highest y whose block counts as ground (wg: not air/plants/trees, water counts; floor: also not water)"""
        c, secs = self._col(x >> 4, z >> 4)
        pred = _ground_wg if kind == "wg" else _ground_floor
        for sy in sorted(secs, reverse=True):
            s = secs[sy]
            if len(s) == 3:
                s.append({})
            m = s[3].get(kind)
            if m is None or len(m) != len(s[0]):
                m = s[3][kind] = np.array([pred(p) for p in s[0]], bool)
            hit = np.nonzero(m[s[1][:, z & 15, x & 15]])[0]
            if len(hit):
                return sy * 16 + int(hit[-1])
        return A.MIN_Y - 1
    def first_free(self, x, z):
        """ChunkGenerator.getFirstFreeHeight(WORLD_SURFACE_WG) without trees/plants"""
        return self.top(x, z, "wg") + 1
    def add_start(self, struct_id, cx, cz, pieces_nbt, bb, references=0):
        """record a structure start in chunk (cx, cz) and References in every chunk its bounding box touches"""
        self.starts[(cx, cz, struct_id)] = (pieces_nbt, references)
        self.dirty.add((cx, cz))
        key = A_chunk_long(cx, cz)
        for x in range(bb.x0 >> 4, (bb.x1 >> 4) + 1):
            for z in range(bb.z0 >> 4, (bb.z1 >> 4) + 1):
                self.refs.setdefault((x, z), {}).setdefault(struct_id, set()).add(key)
                self.dirty.add((x, z))
    def flush(self):
        """write every dirty chunk back into the AnvilWorld (call W.save() afterwards)"""
        for (cx, cz) in sorted(self.dirty):
            c, secs = self._col(cx, cz)
            if c is None:
                continue
            A.modernize_chunk(c)
            have = {int(s["Y"]): s for s in c["sections"]}
            for sy, sl in secs.items():
                pal, grid = sl[0], sl[1]
                sec = have.get(sy)
                if sec is None:
                    sec = tag.Compound({"Y": tag.Byte(sy)}); c["sections"].append(sec); have[sy] = sec
                A.set_section_blocks(sec, pal, grid.reshape(-1))
                for k in ("SkyLight", "BlockLight"):
                    if k in sec: del sec[k]
            # block entities: drop those whose block changed, add ours
            keep = []
            for be in c.get("block_entities", []):
                p = (int(be["x"]), int(be["y"]), int(be["z"]))
                if p in self.bes:
                    continue
                b = self.get(*p)
                if is_air(b):
                    continue
                keep.append(be)
            for (x, y, z), (bid, data) in self.bes.items():
                if x >> 4 == cx and z >> 4 == cz:
                    keep.append(A.be_nbt(bid, x, y, z, data))
            c["block_entities"] = tag.List[tag.Compound](keep)
            # structures
            st = c.get("structures")
            if st is None:
                st = tag.Compound({"starts": tag.Compound({}), "References": tag.Compound({})}); c["structures"] = st
            for (scx, scz, sid), (pieces, refs) in self.starts.items():
                if (scx, scz) == (cx, cz):
                    st["starts"][sid] = tag.Compound({"id": tag.String(sid), "ChunkX": tag.Int(cx), "ChunkZ": tag.Int(cz),
                                                      "references": tag.Int(refs), "Children": tag.List[tag.Compound](pieces)})
            for sid, keys in self.refs.get((cx, cz), {}).items():
                old = [int(v) for v in st["References"].get(sid, [])]
                st["References"][sid] = tag.LongArray(sorted(set(old) | keys))
            self.W.region(cx >> 5, cz >> 5).put(cx & 31, cz & 31, c)
        self.dirty = set()
    def release(self):
        """flush, save and drop caches (memory)"""
        self.flush(); self.W.save()
        self.cache = {}; self.bes = {}; self.starts = {}; self.refs = {}
        for r in self.W.regions.values():
            r.chunks = {}

def A_chunk_long(cx, cz):
    v = (cx & 0xffffffff) | ((cz & 0xffffffff) << 32)
    return v - (1 << 64) if v >> 63 else v

# ------------------------------------------------------------------ StructurePiece
class Piece:
    TYPE = "?"
    def __init__(self, gen_depth, box, orientation=None):
        self.gen_depth = gen_depth; self.bb = box; self.set_orientation(orientation)
    def set_orientation(self, o):
        self.orientation = o
        self.mirror, self.rot = {S: ("lr", 0), W: ("lr", 1), E: (None, 1)}.get(o, (None, 0))
    # coordinates
    def wx(self, x, z):
        o = self.orientation
        if o in (N, S): return self.bb.x0 + x
        if o == W: return self.bb.x1 - z
        if o == E: return self.bb.x0 + z
        return x
    def wy(self, y):
        return y if self.orientation is None else y + self.bb.y0
    def wz(self, x, z):
        o = self.orientation
        if o == N: return self.bb.z1 - z
        if o == S: return self.bb.z0 + z
        if o in (W, E): return self.bb.z0 + x
        return z
    def wpos(self, x, y, z):
        return self.wx(x, z), self.wy(y), self.wz(x, z)
    # blocks
    def can_replace(self, lv, x, y, z):
        return True
    def place(self, lv, state, x, y, z, cbb=None):
        p = self.wpos(x, y, z)
        if cbb is not None and not cbb.inside(*p):
            return
        if not self.can_replace(lv, x, y, z):
            return
        lv.set(*p, transform(state, self.mirror, self.rot))
    def get(self, lv, x, y, z):
        return lv.get(*self.wpos(x, y, z))
    def is_interior(self, lv, x, y, z):
        px, py, pz = self.wpos(x, y + 1, z)
        return py < lv.height(px, pz) + 1
    def air_box(self, lv, x0, y0, z0, x1, y1, z1):
        for y in range(y0, y1 + 1):
            for x in range(x0, x1 + 1):
                for z in range(z0, z1 + 1):
                    self.place(lv, "air", x, y, z)
    def box(self, lv, x0, y0, z0, x1, y1, z1, edge, fill, skip_air=False):
        for y in range(y0, y1 + 1):
            for x in range(x0, x1 + 1):
                for z in range(z0, z1 + 1):
                    if skip_air and is_air(self.get(lv, x, y, z)):
                        continue
                    e = y in (y0, y1) or x in (x0, x1) or z in (z0, z1)
                    self.place(lv, edge if e else fill, x, y, z)
    def box_sel(self, lv, x0, y0, z0, x1, y1, z1, skip_air, r, sel):
        for y in range(y0, y1 + 1):
            for x in range(x0, x1 + 1):
                for z in range(z0, z1 + 1):
                    if skip_air and is_air(self.get(lv, x, y, z)):
                        continue
                    st = sel(r, x, y, z, y in (y0, y1) or x in (x0, x1) or z in (z0, z1))
                    self.place(lv, st, x, y, z)
    def maybe_box(self, lv, r, prob, x0, y0, z0, x1, y1, z1, edge, fill, skip_air, inside):
        for y in range(y0, y1 + 1):
            for x in range(x0, x1 + 1):
                for z in range(z0, z1 + 1):
                    if r.next_float() > prob or skip_air and is_air(self.get(lv, x, y, z)) or inside and not self.is_interior(lv, x, y, z):
                        continue
                    e = y in (y0, y1) or x in (x0, x1) or z in (z0, z1)
                    self.place(lv, edge if e else fill, x, y, z)
    def maybe_block(self, lv, r, prob, x, y, z, state):
        if r.next_float() < prob:
            self.place(lv, state, x, y, z)
    def upper_half_sphere(self, lv, x0, y0, z0, x1, y1, z1, fill, skip_air):
        dx = float(x1 - x0 + 1); dy = float(y1 - y0 + 1); dz = float(z1 - z0 + 1)
        cx = x0 + dx / 2.0; cz = z0 + dz / 2.0
        for y in range(y0, y1 + 1):
            ny = (y - y0) / dy
            for x in range(x0, x1 + 1):
                nx = (x - cx) / (dx * 0.5)
                for z in range(z0, z1 + 1):
                    nz = (z - cz) / (dz * 0.5)
                    if skip_air and is_air(self.get(lv, x, y, z)):
                        continue
                    if nx * nx + ny * ny + nz * nz <= 1.05:
                        self.place(lv, fill, x, y, z)
    def fill_column_down(self, lv, state, x, y, z):
        px, py, pz = self.wpos(x, y, z)
        while py > A.MIN_Y + 1:
            b = lv.get(px, py, pz)
            if not (is_air(b) or is_liquid(b) or b.split("[")[0] in ("glow_lichen", "seagrass", "tall_seagrass")):
                break
            lv.set(px, py, pz, state); py -= 1
    # containers
    def chest(self, lv, r, x, y, z, loot, state=None):
        return self.chest_at(lv, r, self.wpos(x, y, z), loot, state)
    def chest_at(self, lv, r, pos, loot, state=None, block="chest"):
        if lv.get(*pos).startswith(block):
            return False
        if state is None:
            state = reorient(lv, pos, f"{block}[facing=north,type=single,waterlogged=false]")
        lv.set(*pos, state)
        lv.set_be(*pos, block, {"LootTable": "minecraft:" + loot, "LootTableSeed": tag.Long(r.next_long())})
        return True
    def dispenser(self, lv, r, x, y, z, facing, loot):
        pos = self.wpos(x, y, z)
        if lv.get(*pos).startswith("dispenser"):
            return False
        self.place(lv, f"dispenser[facing={facing},triggered=false]", x, y, z)
        lv.set_be(*pos, "dispenser", {"LootTable": "minecraft:" + loot, "LootTableSeed": tag.Long(r.next_long())})
        return True
    def spawner(self, lv, x, y, z, mob):
        pos = self.wpos(x, y, z)
        lv.set(*pos, "spawner")
        lv.set_be(*pos, "mob_spawner", spawner_nbt(mob))
    # serialisation
    def nbt(self):
        c = {"id": tag.String("minecraft:" + self.TYPE.lower()), "BB": tag.IntArray(self.bb.ints()),
             "O": tag.Int(-1 if self.orientation is None else D2D[self.orientation]), "GD": tag.Int(self.gen_depth)}
        c.update(self.extra_nbt())
        return tag.Compound(c)
    def extra_nbt(self):
        return {}

def spawner_nbt(mob):
    ent = tag.Compound({"id": tag.String("minecraft:" + mob)})
    return {"SpawnData": tag.Compound({"entity": ent}), "SpawnPotentials": tag.List[tag.Compound]([]),
            "Delay": tag.Short(20), "MinSpawnDelay": tag.Short(200), "MaxSpawnDelay": tag.Short(800), "SpawnCount": tag.Short(4),
            "MaxNearbyEntities": tag.Short(6), "RequiredPlayerRange": tag.Short(16), "SpawnRange": tag.Short(4)}

def reorient(lv, pos, state):
    """StructurePiece.reorient: chest faces away from its one solid neighbour"""
    x, y, z = pos
    solid = None
    for d in HORIZ:
        dx, dz = DVEC[d]
        b = lv.get(x + dx, y, z + dz)
        if b.startswith("chest"):
            return state
        if not solid_render(b):
            continue
        if solid is None:
            solid = d; continue
        solid = None; break
    n, p = parse(state)
    if solid is not None:
        p["facing"] = OPP[solid]; return fmt(n, p)
    d = p.get("facing", N)
    def sr(dd):
        dx, dz = DVEC[dd]; return solid_render(lv.get(x + dx, y, z + dz))
    if sr(d): d = OPP[d]
    if sr(d): d = CW[d]
    if sr(d): d = OPP[d]
    p["facing"] = d
    return fmt(n, p)

class Builder:
    """StructurePiecesBuilder"""
    def __init__(self):
        self.pieces = []
    def add(self, p):
        self.pieces.append(p)
    def collision(self, box):
        for p in self.pieces:
            if p.bb.intersects(box):
                return p
        return None
    def clear(self):
        self.pieces = []
    def bbox(self):
        b = self.pieces[0].bb.copy()
        for p in self.pieces[1:]:
            q = p.bb
            b = BB(min(b.x0, q.x0), min(b.y0, q.y0), min(b.z0, q.z0), max(b.x1, q.x1), max(b.y1, q.y1), max(b.z1, q.z1))
        return b
    def move_below_sea_level(self, sea, miny, r, off):
        maxy = sea - off
        b = self.bbox()
        y1 = b.ys() + miny + 1
        if y1 < maxy:
            y1 += r.next_int(maxy - y1)
        dy = y1 - b.y1
        for p in self.pieces:
            p.bb.move(0, dy, 0)
        return dy
