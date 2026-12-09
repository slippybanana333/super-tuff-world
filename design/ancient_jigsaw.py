"""Re-creates the vanilla ancient-city layout from the game's own data (template pools + structure templates in the
server jar), following the vanilla jigsaw rules: start pool + city_anchor at y -27, size 7, max distance 116,
rigid pieces placed in free space (inside the parent's box when the connection point is inside it, else in the
global box), weighted shuffled candidates, shuffled rotations, empty elements stop a connector.
Processors (degradation) are NOT applied: the city comes out intact."""
import gzip, io, json, os, random, sys, zipfile
import nbtlib

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tools")); import get_vanilla; JAR = get_vanilla.jar_path()  # MC 1.21.11 (the server version)
_Z = None
def Z():
    global _Z
    if _Z is None:
        _Z = zipfile.ZipFile(JAR)
    return _Z

DIRS = ["north", "east", "south", "west"]
VEC = {"north": (0, 0, -1), "south": (0, 0, 1), "east": (1, 0, 0), "west": (-1, 0, 0), "up": (0, 1, 0), "down": (0, -1, 0)}
OPP = {"north": "south", "south": "north", "east": "west", "west": "east", "up": "down", "down": "up"}

def rot_dir(d, r):
    return DIRS[(DIRS.index(d) + r) % 4] if d in DIRS else d

def rot_pos(x, y, z, r):
    return [(x, y, z), (-z, y, x), (-x, y, -z), (z, y, -x)][r]

def rot_state(s, r):
    if r == 0 or "[" not in s:
        return s
    name, props = s[:-1].split("[", 1)
    kv = dict(p.split("=", 1) for p in props.split(","))
    out = {}
    for k, v in kv.items():
        if k in DIRS:
            out[rot_dir(k, r)] = v
        elif k in ("facing", "horizontal_facing", "vertical_direction") and v in DIRS:
            out[k] = rot_dir(v, r)
        elif k == "axis" and r % 2 and v in ("x", "z"):
            out[k] = "z" if v == "x" else "x"
        elif k == "rotation":
            out[k] = str((int(v) + 4 * r) % 16)
        elif k == "orientation":
            a, b = v.split("_")
            out[k] = rot_dir(a, r) + "_" + rot_dir(b, r)
        elif k == "shape" and ("north" in v or "east" in v) and "_" in v and not v.startswith(("inner", "outer", "straight")):
            parts = v.split("_")
            out[k] = "_".join(rot_dir(p, r) for p in parts) if all(p in DIRS for p in parts) else v
        else:
            out[k] = v
    return name + "[" + ",".join(f"{k}={out[k]}" for k in sorted(out)) + "]"

_T = {}
def template(loc):
    loc = loc.replace("minecraft:", "")
    if loc in _T:
        return _T[loc]
    f = nbtlib.File.parse(io.BytesIO(gzip.decompress(Z().read(f"data/minecraft/structure/{loc}.nbt"))))
    pal = []
    for p in f["palette"]:
        n = str(p["id"] if "id" in p else p["Name"]).replace("minecraft:", "")   # 26.x: id/properties, 1.21: Name/Properties
        pr = p.get("properties", p.get("Properties"))
        if pr:
            n += "[" + ",".join(f"{k}={pr[k]}" for k in sorted(pr)) + "]"
        pal.append(n)
    blocks, jigs = [], []
    for b in f["blocks"]:
        pos = tuple(int(v) for v in b["pos"]); n = pal[int(b["state"])]; nb = b.get("nbt")
        if n.startswith("jigsaw"):
            ori = n.split("orientation=")[1].split("]")[0].split(",")[0]
            front, top = ori.split("_")
            jigs.append(dict(pos=pos, front=front, top=top, name=str(nb["name"]), target=str(nb["target"]), pool=str(nb["pool"]),
                             joint=str(nb.get("joint", "rollable" if front in ("up", "down") else "aligned")),
                             final=str(nb.get("final_state", "minecraft:air")).replace("minecraft:", ""),
                             sel=int(nb.get("selection_priority", 0)), plc=int(nb.get("placement_priority", 0))))
            n = str(nb.get("final_state", "minecraft:air")).replace("minecraft:", "")
        blocks.append((pos, n, nb))
    _T[loc] = dict(size=tuple(int(v) for v in f["size"]), blocks=blocks, jigs=jigs, loc=loc)
    return _T[loc]

_P = {}
def pool(name):
    name = name.replace("minecraft:", "")
    if name in _P:
        return _P[name]
    if name == "empty":
        _P[name] = dict(elements=[], fallback=None); return _P[name]
    d = json.loads(Z().read(f"data/minecraft/worldgen/template_pool/{name}.json"))
    _P[name] = dict(elements=[(e["weight"], e["element"]) for e in d["elements"]], fallback=d.get("fallback", "minecraft:empty"))
    return _P[name]

def element_templates(el):
    t = el.get("element_type", "").replace("minecraft:", "")
    if t == "single_pool_element":
        try:
            return [template(el["location"])]
        except KeyError:                                  # the vanilla pool lists a template that is not in the jar
            return []
    if t == "list_pool_element":
        return [template(e["location"]) for e in el["elements"] if e.get("element_type", "").endswith("single_pool_element")]
    return []

def box_of(size, r, off):
    sx, sy, sz = size
    cs = [rot_pos(x, 0, z, r) for x in (0, sx - 1) for z in (0, sz - 1)]
    xs = [c[0] for c in cs]; zs = [c[2] for c in cs]
    return (off[0] + min(xs), off[1], off[2] + min(zs), off[0] + max(xs), off[1] + sy - 1, off[2] + max(zs))

def inside(b, outer):
    return outer[0] <= b[0] and outer[1] <= b[1] and outer[2] <= b[2] and b[3] <= outer[3] and b[4] <= outer[4] and b[5] <= outer[5]
def overlap(a, b):
    return not (a[3] < b[0] or b[3] < a[0] or a[4] < b[1] or b[4] < a[1] or a[5] < b[2] or b[5] < a[2])
def contains_pt(b, p):
    return b[0] <= p[0] <= b[3] and b[1] <= p[1] <= b[4] and b[2] <= p[2] <= b[5]

class Space:
    """free space = an outer box minus occupied boxes"""
    def __init__(self, outer):
        self.outer = outer; self.occ = []
    def fits(self, b):
        return inside(b, self.outer) and not any(overlap(b, o) for o in self.occ)

def shuffled_jigs(t, r, rnd):
    js = list(t["jigs"]); rnd.shuffle(js)
    js.sort(key=lambda j: -j["sel"])
    return js

def generate(seed, start=(0, -27, 0), size=7, maxd=116, exclude=(), ymin=-57, ymax=313):
    rnd = random.Random(seed)
    sp = pool("ancient_city/city_center")
    el = rnd.choice([e for w, e in sp["elements"] for _ in range(w)])
    t0 = element_templates(el)[0]
    r0 = rnd.randrange(4)
    anc = [j for j in t0["jigs"] if j["name"] == "minecraft:city_anchor"][0]
    ax, ay, az = rot_pos(*anc["pos"], r0)
    off = (start[0] - ax, start[1] - ay, start[2] - az)
    b0 = box_of(t0["size"], r0, off)
    glob = Space((start[0] - maxd, max(start[1] - maxd, ymin), start[2] - maxd, start[0] + maxd, min(start[1] + maxd, ymax), start[2] + maxd))
    glob.occ.append(b0)
    pieces = [dict(t=[t0], r=r0, off=off, box=b0, depth=0, name=t0["loc"], internal=Space(b0))]
    queue = [pieces[0]]
    while queue:
        pc = queue.pop(0)
        tmain = pc["t"][0]
        for j in shuffled_jigs(tmain, pc["r"], rnd):
            jp = rot_pos(*j["pos"], pc["r"]); jp = (jp[0] + pc["off"][0], jp[1] + pc["off"][1], jp[2] + pc["off"][2])
            front = rot_dir(j["front"], pc["r"]); top = rot_dir(j["top"], pc["r"])
            v = VEC[front]; tgt = (jp[0] + v[0], jp[1] + v[1], jp[2] + v[2])
            P = pool(j["pool"])
            if not P["elements"] and P["fallback"] in (None, "minecraft:empty"):
                continue
            space = pc["internal"] if contains_pt(pc["box"], tgt) else glob
            cands = []
            if pc["depth"] < size:
                c = [e for w, e in P["elements"] for _ in range(w)]; rnd.shuffle(c); cands += c
            fb = pool(P["fallback"] or "minecraft:empty")
            c = [e for w, e in fb["elements"] for _ in range(w)]; rnd.shuffle(c); cands += c
            placed = False
            for el in cands:
                et = el.get("element_type", "").replace("minecraft:", "")
                if et == "empty_pool_element":
                    break
                if et == "feature_pool_element":
                    # the sculk patch feature: attaches to an upward connector; we skip the sculk itself (sculk kept minimal)
                    if front == "up":
                        placed = True; break
                    continue
                if any(x in el.get("location", "") for x in exclude):
                    continue
                ts = element_templates(el)
                if not ts:
                    continue
                t = ts[0]
                rots = [0, 1, 2, 3]; rnd.shuffle(rots)
                for r in rots:
                    for cj in shuffled_jigs(t, r, rnd):
                        cf = rot_dir(cj["front"], r); ctop = rot_dir(cj["top"], r)
                        if cf != OPP[front] or cj["name"] != j["target"]:
                            continue
                        if j["joint"] == "aligned" and front in ("up", "down") and ctop != top:
                            continue
                        cp = rot_pos(*cj["pos"], r)
                        coff = (tgt[0] - cp[0], tgt[1] - cp[1], tgt[2] - cp[2])
                        b = box_of(t["size"], r, coff)
                        for extra in ts[1:]:                       # list elements: union of boxes
                            eb = box_of(extra["size"], r, coff)
                            b = (min(b[0], eb[0]), min(b[1], eb[1]), min(b[2], eb[2]), max(b[3], eb[3]), max(b[4], eb[4]), max(b[5], eb[5]))
                        if not space.fits(b):
                            continue
                        space.occ.append(b)
                        npc = dict(t=ts, r=r, off=coff, box=b, depth=pc["depth"] + 1, name=t["loc"], internal=Space(b))
                        pieces.append(npc)
                        if npc["depth"] <= size:
                            queue.append(npc)
                        placed = True; break
                    if placed:
                        break
                if placed:
                    break
    return pieces

def blocks(pc):
    """world blocks of a placed piece: [(x, y, z, state, nbt)]"""
    out = []
    for t in pc["t"]:
        for (p, n, nb) in t["blocks"]:
            if n.startswith("structure_void"):
                continue
            x, y, z = rot_pos(*p, pc["r"])
            out.append((x + pc["off"][0], y + pc["off"][1], z + pc["off"][2], rot_state(n, pc["r"]), nb))
    return out

if __name__ == "__main__":
    import collections, sys
    for s in range(int(sys.argv[1]) if len(sys.argv) > 1 else 6):
        ps = generate(s)
        xs = [p["box"][0] for p in ps] + [p["box"][3] for p in ps]; zs = [p["box"][2] for p in ps] + [p["box"][5] for p in ps]
        ys = [p["box"][1] for p in ps] + [p["box"][4] for p in ps]
        c = collections.Counter(p["name"].split("/")[1] for p in ps)
        print(s, len(ps), "x", min(xs), max(xs), "z", min(zs), max(zs), "y", min(ys), max(ys), dict(c))
