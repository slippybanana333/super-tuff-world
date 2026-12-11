"""Minimal Anvil (.mca) reader/writer for stamping our voxel builds into a WorldPainter-exported 1.21.11 world.

Model: a Region holds up to 32x32 chunks as parsed NBT (nbtlib). stamp() overwrites a box of blocks from a numpy
voxel array (palette of blockstate strings, mc.World style) and adds block entities. Touched chunks are converted to
DataVersion 4671 (1.21.11): WorldPainter writes chunks as DataVersion 2860 with old names (e.g. "grass"), and our data
(chest items, signs) is 1.21.11 format, which the game's upgrader would mangle if the chunk claimed 2860.
Light is dropped in touched chunks (isLightOn=0) and heightmaps removed, so the game recomputes both on load.
Entities go to entities/r.X.Z.mca (separate entity storage since 1.17)."""
import io, math, os, struct, time, zlib
import numpy as np
import nbtlib
from nbtlib import tag

DATA_VERSION = 4671                 # Minecraft 1.21.11
MIN_Y, MAX_Y = -64, 320
NSEC = (MAX_Y - MIN_Y) // 16        # 24 sections, Y -4..19
RENAMES = {"grass": "short_grass", "chain": "iron_chain"}  # names WorldPainter writes (DataVersion 2860) that changed by 1.21.11

# ------------------------------------------------------------------ blockstate strings <-> NBT
def state_to_nbt(s):
    name, props = (s[:-1].split("[", 1) if "[" in s else (s, ""))
    if ":" not in name:
        name = "minecraft:" + name
    c = tag.Compound({"Name": tag.String(name)})
    if props:
        c["Properties"] = tag.Compound({k: tag.String(v) for k, v in (p.split("=", 1) for p in props.split(","))})
    return c

def nbt_to_state(c):
    n = str(c["Name"]).replace("minecraft:", "")
    n = RENAMES.get(n, n)
    pr = c.get("Properties")
    return n + ("[" + ",".join(f"{k}={pr[k]}" for k in sorted(pr)) + "]" if pr else "")

# ------------------------------------------------------------------ packed long arrays (1.16+: no spanning)
def unpack(longs, bits, n):
    vpl = 64 // bits
    a = np.asarray(longs, dtype=np.int64).view(np.uint64)
    shifts = (np.arange(vpl, dtype=np.uint64) * np.uint64(bits))
    v = (a[:, None] >> shifts[None, :]) & np.uint64((1 << bits) - 1)
    return v.reshape(-1)[:n].astype(np.int32)

def pack(vals, bits):
    vpl = 64 // bits
    n = len(vals); L = -(-n // vpl)
    v = np.zeros(L * vpl, np.uint64); v[:n] = vals.astype(np.uint64)
    v = v.reshape(L, vpl) << (np.arange(vpl, dtype=np.uint64) * np.uint64(bits))[None, :]
    return np.bitwise_or.reduce(v, axis=1).view(np.int64)

# ------------------------------------------------------------------ sections
def section_blocks(sec):
    """-> (palette list of state strings, int32 array 4096 in y,z,x order)"""
    bs = sec.get("block_states")
    if bs is None:
        return ["air"], np.zeros(4096, np.int32)
    pal = [nbt_to_state(p) for p in bs["palette"]]
    if len(pal) == 1 or "data" not in bs:
        return pal, np.zeros(4096, np.int32)
    bits = max(4, math.ceil(math.log2(len(pal))))
    return pal, unpack(bs["data"], bits, 4096)

def set_section_blocks(sec, pal, idx):
    used, inv = np.unique(idx, return_inverse=True)
    pal2 = [pal[i] for i in used]
    bs = tag.Compound({"palette": tag.List[tag.Compound]([state_to_nbt(p) for p in pal2])})
    if len(pal2) > 1:
        bits = max(4, math.ceil(math.log2(len(pal2))))
        bs["data"] = tag.LongArray(pack(inv.astype(np.int64), bits))
    sec["block_states"] = bs

def set_section_biome(sec, biome):
    sec["biomes"] = tag.Compound({"palette": tag.List[tag.String]([tag.String("minecraft:" + biome)])})

# ------------------------------------------------------------------ region files
class Region:
    def __init__(self, path):
        self.path = path; self.chunks = {}; self.raw = {}; self.dirty = set()
        if os.path.exists(path):
            f = open(path, "rb").read()
            for i in range(1024):
                o = struct.unpack(">I", f[i * 4:i * 4 + 4])[0]
                if o:
                    off = (o >> 8) * 4096
                    L, ct = struct.unpack(">IB", f[off:off + 5])
                    self.raw[(i % 32, i // 32)] = (ct, f[off + 5:off + 4 + L])

    def get(self, lx, lz):
        """parsed chunk NBT (local chunk coords 0..31), or None"""
        if (lx, lz) not in self.chunks:
            r = self.raw.get((lx, lz))
            if r is None:
                return None
            ct, data = r
            data = zlib.decompress(data) if ct == 2 else data
            self.chunks[(lx, lz)] = nbtlib.File.parse(io.BytesIO(data))
        return self.chunks[(lx, lz)]

    def put(self, lx, lz, chunk):
        self.chunks[(lx, lz)] = chunk; self.dirty.add((lx, lz))

    def save(self):
        if not self.dirty:
            return
        blobs = {}
        for k, (ct, data) in self.raw.items():
            if k not in self.dirty:
                blobs[k] = (ct, data)
        for k in self.dirty:
            b = io.BytesIO(); self.chunks[k].write(b)
            blobs[k] = (2, zlib.compress(b.getvalue(), 6))
        head = bytearray(8192); body = bytearray(); sector = 2
        for (lx, lz), (ct, data) in sorted(blobs.items(), key=lambda kv: (kv[0][1], kv[0][0])):
            rec = struct.pack(">IB", len(data) + 1, ct) + data
            n = -(-len(rec) // 4096)
            assert n < 256, "chunk too large for one region entry"
            i = lz * 32 + lx
            head[i * 4:i * 4 + 4] = struct.pack(">I", (sector << 8) | n)
            head[4096 + i * 4:4096 + i * 4 + 4] = struct.pack(">I", int(time.time()))
            body += rec + bytes(n * 4096 - len(rec)); sector += n
        os.makedirs(os.path.dirname(self.path), exist_ok=True)
        tmp = self.path + ".tmp"
        open(tmp, "wb").write(bytes(head) + bytes(body)); os.replace(tmp, self.path)
        self.raw = blobs; self.dirty = set()

def new_chunk(cx, cz):
    return nbtlib.File({"DataVersion": tag.Int(DATA_VERSION), "xPos": tag.Int(cx), "zPos": tag.Int(cz),
                        "yPos": tag.Int(MIN_Y // 16), "Status": tag.String("minecraft:full"), "LastUpdate": tag.Long(0),
                        "InhabitedTime": tag.Long(0), "isLightOn": tag.Byte(0),
                        "sections": tag.List[tag.Compound]([tag.Compound({"Y": tag.Byte(y)}) for y in range(MIN_Y // 16, MAX_Y // 16)]),
                        "block_entities": tag.List[tag.Compound]([]), "fluid_ticks": tag.List[tag.Compound]([]),
                        "block_ticks": tag.List[tag.Compound]([])})

def modernize_chunk(c):
    """WorldPainter chunk (DataVersion 2860) -> 1.21.11: rename old block names, fix old item stacks, drop light/heightmaps"""
    for s in c["sections"]:
        bs = s.get("block_states")
        if bs is not None:
            for p in bs["palette"]:
                n = str(p["Name"]).replace("minecraft:", "")
                if n in RENAMES:
                    p["Name"] = tag.String("minecraft:" + RENAMES[n])
        for k in ("SkyLight", "BlockLight"):
            if k in s:
                del s[k]
    for be in c.get("block_entities", []):
        for it in be.get("Items", []):
            if "Count" in it:
                it["count"] = tag.Int(int(it["Count"])); del it["Count"]
            if "tag" in it:
                del it["tag"]
    if "Heightmaps" in c:
        del c["Heightmaps"]
    c["isLightOn"] = tag.Byte(0)
    c["DataVersion"] = tag.Int(DATA_VERSION)

# ------------------------------------------------------------------ world
class AnvilWorld:
    """a world folder; regions are loaded lazily and written on save()"""
    def __init__(self, folder, cols=None):
        """cols=(rx0, rx1): only region columns rx0..rx1 (inclusive) are touched (one GitHub Actions stripe each)"""
        self.folder = folder; self.regions = {}; self.ent_regions = {}; self.ents = {}; self.cols = cols

    def owns(self, cx):
        return self.cols is None or self.cols[0] <= (cx >> 5) <= self.cols[1]

    def flush(self):
        """write and forget every loaded region (keeps memory bounded during big passes)"""
        self.save(); self.regions = {}; self.ent_regions = {}

    def region(self, rx, rz, kind="region"):
        d = self.regions if kind == "region" else self.ent_regions
        if (rx, rz) not in d:
            d[(rx, rz)] = Region(os.path.join(self.folder, kind, f"r.{rx}.{rz}.mca"))
        return d[(rx, rz)]

    def chunk(self, cx, cz, create=True):
        r = self.region(cx >> 5, cz >> 5)
        c = r.get(cx & 31, cz & 31)
        if c is None and create:
            c = new_chunk(cx, cz); r.put(cx & 31, cz & 31, c)
        return c

    def stamp(self, vox, pal, x0, y0, z0, mask=None, block_entities=None, biome=None, biome_ybox=None):
        """vox[x, y, z] palette indices into pal (strings); world origin of vox[0,0,0] = (x0, y0, z0).
        mask[x, y, z] (bool) limits which cells are written (default all). block_entities: {(wx,wy,wz): (id, dict)}.
        biome: set this biome on every touched section within biome_ybox (wy0, wy1) (e.g. deep_dark for Hollowmere)."""
        W, H, L = vox.shape
        pal = [RENAMES.get(p.split("[")[0], p.split("[")[0]) + (p[len(p.split("[")[0]):]) for p in pal]
        bes = block_entities or {}
        for cx in range(x0 >> 4, (x0 + W - 1 >> 4) + 1):
            if not self.owns(cx): continue
            for cz in range(z0 >> 4, (z0 + L - 1 >> 4) + 1):
                c = self.chunk(cx, cz)
                modernize_chunk(c)
                secs = {int(s["Y"]): s for s in c["sections"]}
                ax0 = max(x0, cx * 16); ax1 = min(x0 + W, cx * 16 + 16)
                az0 = max(z0, cz * 16); az1 = min(z0 + L, cz * 16 + 16)
                for sy in range(max(y0, MIN_Y) >> 4, (min(y0 + H, MAX_Y) - 1 >> 4) + 1):
                    ay0 = max(y0, sy * 16); ay1 = min(y0 + H, sy * 16 + 16)
                    sub = vox[ax0 - x0:ax1 - x0, ay0 - y0:ay1 - y0, az0 - z0:az1 - z0]
                    m = None if mask is None else mask[ax0 - x0:ax1 - x0, ay0 - y0:ay1 - y0, az0 - z0:az1 - z0]
                    if m is not None and not m.any():
                        continue
                    sec = secs.get(sy)
                    if sec is None:
                        sec = tag.Compound({"Y": tag.Byte(sy)}); c["sections"].append(sec); secs[sy] = sec
                    spal, idx = section_blocks(sec)
                    grid = idx.reshape(16, 16, 16)                    # [y, z, x]
                    # merge palettes
                    lookup = {p: i for i, p in enumerate(spal)}
                    used = np.unique(sub if m is None else sub[m])
                    remap = np.zeros(int(sub.max()) + 1, np.int32)        # sized for every cell (unmasked ones are indexed too)
                    for u in used:
                        st = pal[u]
                        if st not in lookup:
                            lookup[st] = len(spal); spal.append(st)
                        remap[u] = lookup[st]
                    tgt = grid[ay0 - sy * 16:ay1 - sy * 16, az0 - cz * 16:az1 - cz * 16, ax0 - cx * 16:ax1 - cx * 16]
                    newv = remap[np.transpose(sub, (1, 2, 0))]
                    if m is None:
                        tgt[...] = newv
                    else:
                        mt = np.transpose(m, (1, 2, 0)); tgt[mt] = newv[mt]
                    set_section_blocks(sec, spal, grid.reshape(-1))
                    if biome and (biome_ybox is None or (biome_ybox[0] <= sy * 16 < biome_ybox[1])):
                        set_section_biome(sec, biome)
                    if "SkyLight" in sec: del sec["SkyLight"]
                    if "BlockLight" in sec: del sec["BlockLight"]
                # block entities: drop old ones in the written box, add ours
                keep = []
                for be in c["block_entities"]:
                    bx, by, bz = int(be["x"]), int(be["y"]), int(be["z"])
                    inside = ax0 <= bx < ax1 and az0 <= bz < az1 and y0 <= by < y0 + H
                    if inside and (mask is None or mask[bx - x0, by - y0, bz - z0]):
                        continue
                    keep.append(be)
                for (bx, by, bz), (bid, data) in bes.items():
                    if ax0 <= bx < ax1 and az0 <= bz < az1:
                        keep.append(be_nbt(bid, bx, by, bz, data))
                c["block_entities"] = tag.List[tag.Compound](keep)
                self.region(cx >> 5, cz >> 5).put(cx & 31, cz & 31, c)

    def replace_blocks(self, cx0, cz0, cx1, cz1, y0, y1, names, to, keep=None):
        """Replace blocks whose base name is in `names` by `to` in chunks cx0..cx1 x cz0..cz1, world y0..y1.
        keep(x, z) -> bool (vectorised over numpy arrays) limits the columns touched. Returns the count replaced."""
        n = 0
        for cx in range(cx0, cx1 + 1):
            if not self.owns(cx): continue
            for cz in range(cz0, cz1 + 1):
                c = self.chunk(cx, cz, create=False)
                if c is None: continue
                X, Z = np.meshgrid(np.arange(16) + cx * 16, np.arange(16) + cz * 16, indexing="xy")   # [z, x]
                col = np.ones((16, 16), bool) if keep is None else keep(X, Z)
                if not col.any(): continue
                hit = False
                for sec in c["sections"]:
                    sy = int(sec["Y"]) * 16
                    if sy + 15 < y0 or sy > y1: continue
                    spal, idx = section_blocks(sec)
                    bad = [i for i, p in enumerate(spal) if p.split("[")[0].replace("minecraft:", "") in names]
                    if not bad: continue
                    g = idx.reshape(16, 16, 16)                                  # [y, z, x]
                    ys = (np.arange(16) + sy >= y0) & (np.arange(16) + sy <= y1)
                    m = np.isin(g, bad) & col[None] & ys[:, None, None]
                    k = int(m.sum())
                    if not k: continue
                    if to not in spal: spal.append(to)
                    g[m] = spal.index(to); n += k; hit = True
                    set_section_blocks(sec, spal, g.reshape(-1))
                    if "SkyLight" in sec: del sec["SkyLight"]
                    if "BlockLight" in sec: del sec["BlockLight"]
                if hit: self.region(cx >> 5, cz >> 5).put(cx & 31, cz & 31, c)
        return n

    def add_entity(self, nbt_compound, x, z):
        """nbt_compound: full entity NBT (with id, Pos, ...) as nbtlib Compound"""
        if not self.owns(int(math.floor(x)) >> 4): return
        self.ents.setdefault((int(math.floor(x)) >> 4, int(math.floor(z)) >> 4), []).append(nbt_compound)

    def save(self):
        for (cx, cz), lst in self.ents.items():
            r = self.region(cx >> 5, cz >> 5, "entities")
            c = r.get(cx & 31, cz & 31)
            if c is None:
                c = nbtlib.File({"DataVersion": tag.Int(DATA_VERSION), "Position": tag.IntArray([cx, cz]),
                                 "Entities": tag.List[tag.Compound]([])})
            ents = list(c["Entities"]) + lst
            c["Entities"] = tag.List[tag.Compound](ents); c["DataVersion"] = tag.Int(DATA_VERSION)
            r.put(cx & 31, cz & 31, c)
        self.ents = {}
        for r in list(self.regions.values()) + list(self.ent_regions.values()):
            r.save()

    def get_block(self, x, y, z):
        c = self.chunk(x >> 4, z >> 4, create=False)
        if c is None:
            return None
        for s in c["sections"]:
            if int(s["Y"]) == y >> 4:
                pal, idx = section_blocks(s)
                return pal[idx[((y & 15) * 16 + (z & 15)) * 16 + (x & 15)]]
        return "air"

def to_nbt(v):
    """python value -> nbtlib tag (ints -> Int, floats -> Double, str, bool -> Byte, lists, dicts); tags pass through"""
    if isinstance(v, tag.Base) if hasattr(tag, "Base") else hasattr(v, "snbt"):
        return v
    if isinstance(v, bool): return tag.Byte(int(v))
    if isinstance(v, int): return tag.Int(v)
    if isinstance(v, float): return tag.Double(v)
    if isinstance(v, str): return tag.String(v)
    if isinstance(v, dict): return tag.Compound({k: to_nbt(x) for k, x in v.items()})
    if isinstance(v, (list, tuple)):
        items = [to_nbt(x) for x in v]
        return tag.List[type(items[0])](items) if items else tag.List[tag.Compound]([])
    raise TypeError(type(v))

def be_nbt(bid, x, y, z, data):
    c = to_nbt(dict(data)) if not hasattr(data, "snbt") else data
    c = tag.Compound(dict(c))
    c["id"] = tag.String(bid if ":" in bid else "minecraft:" + bid)
    c["x"] = tag.Int(x); c["y"] = tag.Int(y); c["z"] = tag.Int(z)
    return c
