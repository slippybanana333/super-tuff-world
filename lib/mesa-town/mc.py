"""Core toolkit: numpy voxel world, palette, schematic export, block-shape helpers."""
import math, random
import numpy as np
import nbtlib
from nbtlib import tag

# --------------------------------------------------------------------------- block shape knowledge
NON_FULL = ("air", "water", "lava", "stairs", "slab", "pane", "bars", "fence", "_wall", "door", "trapdoor",
            "lantern", "chain", "ladder", "carpet", "torch", "button", "lever", "pressure_plate", "flower",
            "pot", "_bed", "sign", "banner", "rail", "sapling", "bush", "short_grass", "tall_grass", "fern",
            "cactus", "sugar_cane", "wheat", "carrots", "potatoes", "beetroots", "lily", "vine", "scaffolding",
            "campfire", "bell", "lectern", "enchanting", "anvil", "grindstone", "stonecutter", "cauldron",
            "brewing", "composter", "dead_bush", "poppy", "dandelion", "candle", "leaves", "chest", "snow",
            "rod", "hopper", "cornflower", "allium", "tulip", "daisy", "bluet", "orchid", "azalea", "farmland",
            "dirt_path", "bamboo", "cobweb", "head", "skull", "frame", "cake", "turtle_egg", "kelp", "seagrass")

def name(b):
    return b.split("[")[0]

def is_full(b):
    """Full, sturdy cube (supports ladders, doors, hanging lanterns, ...)."""
    n = name(b)
    if n in ("grass_block", "mud_bricks", "packed_mud", "red_sandstone", "barrel", "glass", "tinted_glass"):
        return True
    if n.endswith("_wall") and not n.endswith("_wall_sign"):
        return False
    return not any(k in n for k in NON_FULL)

GRAVITY = ("sand", "red_sand", "gravel", "concrete_powder", "suspicious_sand", "suspicious_gravel")
def is_gravity(b):
    n = name(b)
    return n in GRAVITY or n.endswith("concrete_powder")

FACES = {"north": (0, 0, -1), "south": (0, 0, 1), "east": (1, 0, 0), "west": (-1, 0, 0)}
OPP = {"north": "south", "south": "north", "east": "west", "west": "east"}
LEFT = {"north": "west", "south": "east", "east": "north", "west": "south"}   # left-hand side when facing dir

def props(b):
    if "[" not in b:
        return {}
    return dict(kv.split("=") for kv in b[b.index("[") + 1:-1].split(","))

def with_props(b, **kw):
    p = props(b); p.update({k: str(v).lower() for k, v in kw.items()})
    return name(b) + ("[" + ",".join(f"{k}={v}" for k, v in p.items()) + "]" if p else "")

def stairs(mat, facing, half="bottom"):
    return f"{mat}_stairs[facing={facing},half={half},shape=straight,waterlogged=false]"

def slab(mat, typ="bottom"):
    return f"{mat}_slab[type={typ},waterlogged=false]"

# --------------------------------------------------------------------------- world
class World:
    def __init__(self, W, L, ymin, ymax, seed=1):
        self.W, self.L, self.ymin, self.ymax = W, L, ymin, ymax
        self.H = ymax - ymin + 1
        self.pal = ["air"]; self.idx = {"air": 0}
        self.v = np.zeros((W, self.H, L), np.uint16)
        self.rnd = random.Random(seed)
        self.buildings = []        # dicts: name, bbox, kind, leakcheck, doors, levels...
        self.claims = []           # (x0,z0,x1,z1,label) footprints for overlap checks
        self.be = {}               # (x,y,z) -> (Id, {field: nbt tag})   block entities (chests, spawners, vaults...)
        self.ents = []             # (x,y,z floats, Id, {field: nbt tag}) entities

    def id(self, b):
        i = self.idx.get(b)
        if i is None:
            i = self.idx[b] = len(self.pal); self.pal.append(b)
        return i

    def inb(self, x, y, z):
        return 0 <= x < self.W and 0 <= z < self.L and self.ymin <= y <= self.ymax

    def set(self, x, y, z, b):
        if callable(b):
            b = b()
        if self.inb(x, y, z):
            self.v[x, y - self.ymin, z] = self.id(b)
            if self.be and (x, y, z) in self.be:
                del self.be[(x, y, z)]          # a new block replaces any old block entity

    def get(self, x, y, z):
        if not self.inb(x, y, z):
            return "air"
        return self.pal[self.v[x, y - self.ymin, z]]

    def box(self, x0, y0, z0, x1, y1, z1, b):
        xa, xb = sorted((x0, x1)); ya, yb = sorted((y0, y1)); za, zb = sorted((z0, z1))
        if callable(b):
            for x in range(xa, xb + 1):
                for y in range(ya, yb + 1):
                    for z in range(za, zb + 1):
                        self.set(x, y, z, b)
        else:
            xa, xb = max(xa, 0), min(xb, self.W - 1); za, zb = max(za, 0), min(zb, self.L - 1)
            ya, yb = max(ya, self.ymin), min(yb, self.ymax)
            if xa <= xb and za <= zb and ya <= yb:
                self.v[xa:xb + 1, ya - self.ymin:yb - self.ymin + 1, za:zb + 1] = self.id(b)

    def top(self, x, z, ignore=("air",)):
        col = self.v[x, :, z]
        nz = np.nonzero(col)[0]
        return self.ymin + int(nz[-1]) if len(nz) else self.ymin - 1

    def claim(self, x0, z0, x1, z1, label):
        for (a, b, c, d, l) in self.claims:
            if not (x1 < a or x0 > c or z1 < b or z0 > d):
                raise ValueError(f"overlap: {label} with {l}")
        self.claims.append((x0, z0, x1, z1, label))

    def free(self, x0, z0, x1, z1):
        return all(x1 < a or x0 > c or z1 < b or z0 > d for (a, b, c, d, l) in self.claims)

    # ----------------------------------------------------------------------- schematic export
    def export(self, path, x0=0, z0=0, x1=None, z1=None, origin=(0, 0, 0), data_version=4554):
        x1 = self.W - 1 if x1 is None else x1; z1 = self.L - 1 if z1 is None else z1
        sub = self.v[x0:x1 + 1, :, z0:z1 + 1]
        used = np.unique(sub)
        remap = np.zeros(len(self.pal), np.uint32); remap[used] = np.arange(len(used))
        ids = remap[sub.transpose(1, 2, 0).ravel()]          # order y, z, x
        big = ids >= 128
        b0 = ((ids & 0x7F) | (big * 0x80)).astype(np.uint8)
        b1 = (ids >> 7).astype(np.uint8)
        stacked = np.stack([b0, b1], 1); mask = np.stack([np.ones_like(big), big], 1)
        data = stacked[mask].view(np.int8)
        palette = {"minecraft:" + self.pal[u]: tag.Int(i) for i, u in enumerate(used)}
        W, H, L = x1 - x0 + 1, self.H, z1 - z0 + 1
        ox, oy, oz = origin
        f = nbtlib.File({
            "Version": tag.Int(2), "DataVersion": tag.Int(data_version),
            "Width": tag.Short(W), "Height": tag.Short(H), "Length": tag.Short(L),
            "Offset": tag.IntArray([0, 0, 0]),
            "Metadata": tag.Compound({"WEOffsetX": tag.Int(x0 - ox), "WEOffsetY": tag.Int(self.ymin - oy),
                                      "WEOffsetZ": tag.Int(z0 - oz)}),
            "PaletteMax": tag.Int(len(palette)), "Palette": tag.Compound(palette),
            "BlockData": tag.ByteArray(data),
            "BlockEntities": tag.List[tag.Compound]([
                tag.Compound({"Id": tag.String(i), "Pos": tag.IntArray([bx - x0, by - self.ymin, bz - z0]), **d})
                for (bx, by, bz), (i, d) in sorted(self.be.items()) if x0 <= bx <= x1 and z0 <= bz <= z1]),
            "Entities": tag.List[tag.Compound]([
                tag.Compound({"Id": tag.String(i), "Pos": tag.List[tag.Double]([ex - x0, ey - self.ymin, ez - z0]),
                              "Rotation": tag.List[tag.Float]([0.0, 0.0]), "Motion": tag.List[tag.Double]([0.0, 0.0, 0.0]),
                              "PersistenceRequired": tag.Byte(1), **_rel(d, x0, self.ymin, z0)})
                for (ex, ey, ez, i, d) in self.ents if x0 <= ex < x1 + 1 and z0 <= ez < z1 + 1]),
        }, root_name="Schematic")
        f.save(path, gzipped=True)

def _rel(d, x0, y0, z0):
    """Entity extra data: an absolute ("block_pos": (x, y, z)) tuple becomes schematic-relative IntArray."""
    d = dict(d)
    if isinstance(d.get("block_pos"), tuple):
        bx, by, bz = d["block_pos"]
        d["block_pos"] = tag.IntArray([bx - x0, by - y0, bz - z0])
    return d

# --------------------------------------------------------------------------- noise
def value_noise(W, L, scale, rng):
    gw, gl = W // scale + 3, L // scale + 3
    g = rng.random((gw, gl))
    xs = np.arange(W) / scale; zs = np.arange(L) / scale
    xi = xs.astype(int); zi = zs.astype(int)
    xf = xs - xi; zf = zs - zi
    xf = xf * xf * (3 - 2 * xf); zf = zf * zf * (3 - 2 * zf)
    a = g[xi][:, zi]; b = g[xi + 1][:, zi]; c = g[xi][:, zi + 1]; d = g[xi + 1][:, zi + 1]
    X = xf[:, None]; Z = zf[None, :]
    return (a * (1 - X) + b * X) * (1 - Z) + (c * (1 - X) + d * X) * Z

def fbm(W, L, scale, rng, octaves=4):
    out = np.zeros((W, L)); amp, tot = 1.0, 0.0
    for o in range(octaves):
        out += amp * value_noise(W, L, max(2, int(scale / 2 ** o)), rng); tot += amp; amp *= 0.5
    return out / tot
