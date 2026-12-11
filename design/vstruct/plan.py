"""Where every vanilla structure goes: the game's own placement rules (structure sets from the 1.21.11 jar, random-spread
grid + frequency reducers + exclusion zones, stronghold rings for a flat world) with OUR biome map deciding which
structure of a set fits, and our protected zones / the maze kept clear.
python3 plan.py  -> out/vstruct_plan.json + out/vstruct_plan.png"""
import json, math, os, sys, zipfile
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, ".."), os.path.join(HERE, "..", "..", "lib"), os.path.join(HERE, "..", "..", "tools")]
import jrand
from jrand import JRandom, _s32, _s64
import get_vanilla

SEED = 7346128054301977   # the world seed (tools/finish_level.py writes it into level.dat)
WORLD = 10000             # world spans -WORLD..WORLD-1
EDGE = 64                 # keep structures this far inside the border
MAPS = os.path.join(HERE, "..", "out", "world")
OUT = os.path.join(HERE, "..", "out")

_Z = None
def Z():
    global _Z
    if _Z is None:
        _Z = zipfile.ZipFile(get_vanilla.jar_path())
    return _Z
def jload(path):
    return json.loads(Z().read(path))

# ------------------------------------------------------------------ biome tags
_TAGS = {}
def tag_biomes(t):
    t = t.lstrip("#").replace("minecraft:", "")
    if t not in _TAGS:
        out = set()
        for v in jload(f"data/minecraft/tags/worldgen/biome/{t}.json")["values"]:
            v = v["id"] if isinstance(v, dict) else v
            out |= tag_biomes(v) if v.startswith("#") else {v.replace("minecraft:", "")}
        _TAGS[t] = out
    return _TAGS[t]
def structure_biomes(sid):
    b = jload(f"data/minecraft/worldgen/structure/{sid.replace('minecraft:', '')}.json")["biomes"]
    if isinstance(b, str):
        return tag_biomes(b) if b.startswith("#") else {b.replace("minecraft:", "")}
    return {x.replace("minecraft:", "") for x in b}

# ------------------------------------------------------------------ placement (exact ports)
def potential_chunk(p, seed, sx, sz):
    sp, se = p["spacing"], p["separation"]
    gx, gz = sx // sp, sz // sp
    r = JRandom(0); r.set_large_feature_with_salt(seed, gx, gz, p["salt"])
    lim = sp - se
    if p.get("spread_type") == "triangular":
        ox = (r.next_int(lim) + r.next_int(lim)) // 2; oz = (r.next_int(lim) + r.next_int(lim)) // 2
    else:
        ox = r.next_int(lim); oz = r.next_int(lim)
    return gx * sp + ox, gz * sp + oz

def freq_ok(p, seed, sx, sz):
    f = p.get("frequency", 1.0)
    if f >= 1.0:
        return True
    m = p.get("frequency_reduction_method", "default"); salt = p["salt"]
    r = JRandom(0)
    if m == "default":
        r.set_large_feature_with_salt(seed, salt, sx, sz); return r.next_float() < f
    if m == "legacy_type_2":
        r.set_large_feature_with_salt(seed, sx, sz, 10387320); return r.next_float() < f
    if m == "legacy_type_3":
        r.set_large_feature_seed(seed, sx, sz); return r.next_double() < f
    if m == "legacy_type_1":
        cx, cz = sx >> 4, sz >> 4
        r.set_seed(_s64(_s32(cx ^ _s32(cz << 4)) ^ seed)); r.next_int()
        return r.next_int(int(1.0 / f)) == 0
    raise ValueError(m)

def is_structure_chunk(p, seed, sx, sz):
    if p["spacing"] > 1:
        if potential_chunk(p, seed, sx, sz) != (sx, sz):
            return False
    return freq_ok(p, seed, sx, sz)

def sets():
    out = {}
    for n in Z().namelist():
        if n.startswith("data/minecraft/worldgen/structure_set/") and n.endswith(".json"):
            name = n.rsplit("/", 1)[1][:-5]
            d = jload(n)
            out[name] = d
    return out

# ------------------------------------------------------------------ maps
class Maps:
    def __init__(self):
        meta = json.load(open(os.path.join(MAPS, "maps.json")))
        self.names = meta["names"]; self.ox, self.oz = meta["origin"]; self.n = meta["size"]
        self.biome = np.memmap(os.path.join(MAPS, "biome8.raw"), np.uint8, "r", shape=(self.n, self.n))
        self.zone = np.memmap(os.path.join(MAPS, "zone8.raw"), np.uint8, "r", shape=(self.n, self.n))
        sys.path.insert(0, os.path.join(HERE, ".."))
        import layout as L
        self.maze = (L.SPEC["maze"]["x"] if "x" in L.SPEC["maze"] else 7500, L.SPEC["maze"].get("z", 6900), L.SPEC["maze"]["rmax"])
        t = L.SPEC["towns"][0]
        self.city = (t["x"] - t["size"] // 2 - 48, t["z"] - t["size"] // 2 - 48, t["x"] + t["size"] // 2 + 48, t["z"] + t["size"] // 2 + 48)
    def b(self, x, z):
        return self.names[int(self.biome[z - self.oz, x - self.ox])]
    def protected(self, x0, z0, x1, z1, surface=True):
        x0 = max(x0, -WORLD); z0 = max(z0, -WORLD); x1 = min(x1, WORLD - 1); z1 = min(z1, WORLD - 1)
        if (self.zone[z0 - self.oz:z1 - self.oz + 1:4, x0 - self.ox:x1 - self.ox + 1:4] != 0).any():
            return True
        c = self.city
        if not (x1 < c[0] or x0 > c[2] or z1 < c[1] or z0 > c[3]):
            return True
        if surface:
            mx, mz, mr = self.maze
            cx, cz = (x0 + x1) / 2, (z0 + z1) / 2
            if math.hypot(cx - mx, cz - mz) < mr + 64:
                return True
        return False

UNDERGROUND = {"mineshaft", "mineshaft_mesa", "trial_chambers", "ancient_city", "stronghold", "buried_treasure"}
SKIP_SETS = {"nether_complexes", "nether_fossils", "end_cities", "strongholds"}
SIZE = {"village": 112, "mansion": 64, "monument": 32, "trial_chambers": 64, "ancient_city": 120, "pillager_outpost": 40,
        "mineshaft": 80, "mineshaft_mesa": 80}

def plan():
    M = Maps(); S = sets(); out = []
    cmin, cmax = (-WORLD + EDGE) >> 4, (WORLD - EDGE) >> 4
    # strongholds: rings of a flat world (eyes of ender aim at these)
    for (cx, cz, ring) in jrand.stronghold_rings_flat():
        if cmin + 8 <= cx <= cmax - 8 and cmin + 8 <= cz <= cmax - 8:
            x, z = cx * 16 + 8, cz * 16 + 8
            out.append(dict(set="strongholds", id="minecraft:stronghold", cx=cx, cz=cz, x=x, z=z, biome=M.b(x, z),
                            protected=M.protected(x - 80, z - 80, x + 80, z + 80, surface=False)))
    vil = S["villages"]["placement"]
    for name, d in sorted(S.items()):
        if name in SKIP_SETS:
            continue
        p = d["placement"]
        if p["type"] != "minecraft:random_spread":
            continue
        cands = [(s["structure"], structure_biomes(s["structure"])) for s in d["structures"]]
        sp = p["spacing"]
        if sp == 1:
            chunks = ((cx, cz) for cx in range(cmin, cmax + 1) for cz in range(cmin, cmax + 1) if freq_ok(p, SEED, cx, cz))
        else:
            chunks = []
            for gx in range(cmin // sp - 1, cmax // sp + 2):
                for gz in range(cmin // sp - 1, cmax // sp + 2):
                    cx, cz = potential_chunk(p, SEED, gx * sp, gz * sp)
                    if cmin <= cx <= cmax and cmin <= cz <= cmax and freq_ok(p, SEED, cx, cz):
                        chunks.append((cx, cz))
        ex = p.get("exclusion_zone")
        for (cx, cz) in chunks:
            if ex:
                k = ex["chunk_count"]
                if any(is_structure_chunk(vil, SEED, a, b) for a in range(cx - k, cx + k + 1) for b in range(cz - k, cz + k + 1)):
                    continue
            x, z = cx * 16 + 8, cz * 16 + 8
            bio = M.b(x, z)
            ok = [sid for sid, bs in cands if bio in bs]
            if not ok:
                continue
            # multi-structure sets: vanilla picks weighted with the chunk's large-feature random among those that fit
            r = JRandom(0); r.set_large_feature_seed(SEED, cx, cz)
            wts = {s["structure"]: s["weight"] for s in d["structures"]}
            tot = sum(wts[s] for s in ok); pick = r.next_int(tot); sid = ok[-1]
            for s in ok:
                pick -= wts[s]
                if pick < 0:
                    sid = s; break
            short = sid.replace("minecraft:", "")
            half = next((v for k, v in SIZE.items() if short.startswith(k)), 24)
            prot = M.protected(x - half, z - half, x + half, z + half, surface=short not in UNDERGROUND)
            out.append(dict(set=name, id=sid, cx=cx, cz=cz, x=x, z=z, biome=bio, protected=prot))
    return out

if __name__ == "__main__":
    import collections, time
    t = time.time(); P = plan()
    json.dump(P, open(os.path.join(OUT, "vstruct_plan.json"), "w"))
    c = collections.Counter(p["id"].replace("minecraft:", "") for p in P if not p["protected"])
    cp = collections.Counter(p["id"].replace("minecraft:", "") for p in P if p["protected"])
    for k, v in sorted(c.items(), key=lambda kv: -kv[1]):
        print(f"{k:28s} {v:5d}   (skipped in protected/maze: {cp.get(k, 0)})")
    print(f"total {sum(c.values())}, {time.time() - t:.0f}s")
