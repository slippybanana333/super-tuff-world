"""Jigsaw structures (villages, pillager outposts, trial chambers, trail ruins), ported from the decompiled
JigsawPlacement / SinglePoolElement / StructureTemplate code and driven by the template pools, processor lists and
structure templates read from the vanilla jar at run time (nothing from the jar is stored in the repo).

Layout follows JigsawPlacement.addPieces exactly in shape (start rotation + template, heightmap projection,
free-space boxes, selection/placement priority, rigid vs terrain_matching y rules, the village expansion hack,
pool aliases). The world here already exists, so the result is written straight into the region files with the
structure start (pieces with full NBT) and References, so the game treats it as its own structure.
Things the game does during noise generation (beardifier/bury/encapsulate) are approximated after the fact."""
import gzip, io, json, os, sys, functools
import nbtlib
from nbtlib import tag
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "..", "lib"))
import anvil as A
from jrand import JRandom
from core import BB, transform, parse, fmt, is_air
import plan as P

ROT_NAMES = ("NONE", "CLOCKWISE_90", "CLOCKWISE_180", "COUNTERCLOCKWISE_90")
DIRS6 = {"north": (0, 0, -1), "south": (0, 0, 1), "east": (1, 0, 0), "west": (-1, 0, 0), "up": (0, 1, 0), "down": (0, -1, 0)}
OPP = {"north": "south", "south": "north", "east": "west", "west": "east", "up": "down", "down": "up"}
CWD = {"north": "east", "east": "south", "south": "west", "west": "north", "up": "up", "down": "down"}

def rot_pos(x, y, z, rot):
    """StructureTemplate.transform(pos, NONE, rot, ZERO)"""
    if rot == 0: return x, y, z
    if rot == 1: return -z, y, x
    if rot == 2: return -x, y, -z
    return z, y, -x
def rot_dir(d, rot):
    for _ in range(rot):
        d = CWD[d]
    return d

def strip(s):
    return s.replace("minecraft:", "")

# ------------------------------------------------------------------ block tags (for tag_match / protected_blocks)
_BT = {}
def block_tag(t):
    t = strip(t.lstrip("#"))
    if t not in _BT:
        out = set()
        try:
            vals = P.jload(f"data/minecraft/tags/block/{t}.json")["values"]
        except KeyError:
            vals = []
        for v in vals:
            v = v["id"] if isinstance(v, dict) else v
            out |= block_tag(v) if v.startswith("#") else {strip(v)}
        _BT[t] = out
    return _BT[t]
def holder_set(v):
    if isinstance(v, str):
        return block_tag(v) if v.startswith("#") else {strip(v)}
    return {strip(x) for x in v}

# ------------------------------------------------------------------ templates
class Template:
    def __init__(self, name):
        f = nbtlib.File.parse(io.BytesIO(gzip.decompress(P.Z().read(f"data/minecraft/structure/{name}.nbt"))))
        self.size = tuple(int(v) for v in f["size"])
        pals = f["palettes"] if "palettes" in f else [f["palette"]]
        self.palettes = [[A.nbt_to_state(p).replace("minecraft:", "") for p in pal] for pal in pals]
        self.blocks = []          # (x, y, z, palette index, nbt or None)
        self.jigsaws = []         # (x, y, z, front, top, info dict)
        for b in f["blocks"]:
            x, y, z = (int(v) for v in b["pos"])
            nb = b.get("nbt")
            self.blocks.append((x, y, z, int(b["state"]), nb))
            st = self.palettes[0][int(b["state"])]
            if st.startswith("jigsaw"):
                front, top = parse(st)[1]["orientation"].split("_")
                self.jigsaws.append((x, y, z, front, top, {
                    "name": str(nb.get("name", "minecraft:empty")), "target": str(nb.get("target", "minecraft:empty")),
                    "pool": str(nb.get("pool", "minecraft:empty")), "joint": str(nb.get("joint", "rollable" if front in ("up", "down") else "aligned")),
                    "final_state": str(nb.get("final_state", "minecraft:air")),
                    "selection_priority": int(nb.get("selection_priority", 0)), "placement_priority": int(nb.get("placement_priority", 0))}))
        self.entities = [(tuple(float(v) for v in e["pos"]), tuple(int(v) for v in e["blockPos"]), e["nbt"]) for e in f.get("entities", [])]
@functools.lru_cache(maxsize=None)
def template(name):
    return Template(strip(name))

def tbox(size, pos, rot):
    sx, sy, sz = size
    a = rot_pos(0, 0, 0, rot); b = rot_pos(sx - 1, sy - 1, sz - 1, rot)
    return BB(a[0] + pos[0], a[1] + pos[1], a[2] + pos[2], b[0] + pos[0], b[1] + pos[1], b[2] + pos[2])

# ------------------------------------------------------------------ processors
def _rule_test(t, state, r):
    k = strip(t["predicate_type"]); name = state.split("[")[0]
    if k == "always_true": return True
    if k == "block_match": return name == strip(t["block"])
    if k == "blockstate_match":
        bs = t["block_state"]; want = fmt(strip(bs["Name"]), bs.get("Properties", {}))
        return fmt(*parse(state)) == want
    if k == "random_block_match": return name == strip(t["block"]) and r.next_float() < t["probability"]
    if k == "random_blockstate_match":
        bs = t["block_state"]; return fmt(*parse(state)) == fmt(strip(bs["Name"]), bs.get("Properties", {})) and r.next_float() < t["probability"]
    if k == "tag_match": return name in block_tag(t["tag"])
    raise ValueError(k)
def _pos_test(t, wpos, ref, r):
    if t is None or strip(t["predicate_type"]) == "always_true": return True
    if strip(t["predicate_type"]) == "axis_aligned_linear_pos":
        ax = t.get("axis", "y"); i = "xyz".index(ax)
        dist = abs(wpos[i] - ref[i]); lo, hi = t.get("min_dist", 0), t.get("max_dist", 0)
        f = min(1.0, max(0.0, (dist - lo) / (hi - lo))) if hi != lo else 0.0
        return r.next_float() <= t.get("min_chance", 0) + f * (t.get("max_chance", 0) - t.get("min_chance", 0))
    raise ValueError(t)
def _state_json(o):
    return fmt(strip(o["Name"]), o.get("Properties", {}))

def seed_at(x, y, z):
    """Mth.getSeed"""
    l = ((x * 3129871) & 0xffffffff); l = l - (1 << 32) if l >> 31 else l
    l = (l ^ (z * 116129781) ^ y) & 0xffffffffffffffff
    l = l - (1 << 64) if l >> 63 else l
    l = (l * l * 42317861 + l * 11) & 0xffffffffffffffff
    l = l - (1 << 64) if l >> 63 else l
    return l >> 16

def resolve_processors(p):
    if p is None: return []
    if isinstance(p, str):
        p = P.jload(f"data/minecraft/worldgen/processor_list/{strip(p)}.json")
    return p["processors"] if isinstance(p, dict) else p

def run_processors(cv, procs, wpos, local, state, nb, ref):
    """one block through the processor chain (minus capped, which runs over the whole piece); None = skip"""
    for pr in procs:
        k = strip(pr["processor_type"])
        if k == "rule":
            r = JRandom(seed_at(*wpos))
            for rule in pr["rules"]:
                if _rule_test(rule["input_predicate"], state, r) and \
                   _rule_test(rule["location_predicate"], cv.get(*wpos), r) and \
                   _pos_test(rule.get("position_predicate"), wpos, ref, r):
                    state = _state_json(rule["output_state"])
                    m = rule.get("block_entity_modifier")
                    if m and strip(m["type"]) == "append_loot":
                        nb = tag.Compound({"LootTable": tag.String(m["loot_table"])})
                    elif m is None:
                        nb = None if not state.startswith(("chest", "barrel", "suspicious", "trapped_chest")) else nb
                    break
        elif k == "block_rot":
            r = JRandom(seed_at(*wpos))
            rb = holder_set(pr["rottable_blocks"]) if "rottable_blocks" in pr else None
            if not (rb is not None and state.split("[")[0] not in rb or r.next_float() <= pr["integrity"]):
                return None
        elif k == "protected_blocks":
            if cv.get(*wpos).split("[")[0] in holder_set(pr["value"]):
                return None
        elif k == "block_ignore":
            if state.split("[")[0] in {strip(b["Name"]) for b in pr["blocks"]}:
                return None
        elif k == "gravity":
            wpos = (wpos[0], cv.first_free(wpos[0], wpos[2]) + pr.get("offset", 0) + local[1], wpos[2])
        elif k in ("capped", "nop"):
            pass
        else:
            raise ValueError(k)
    return wpos, state, nb

def run_capped(cv, procs, infos, ref, rnd):
    for pr in procs:
        if strip(pr["processor_type"]) != "capped":
            continue
        lim = pr["limit"]
        n = lim if isinstance(lim, int) else rnd.next_int_between(lim["min_inclusive"], lim["max_inclusive"])
        idx = list(range(len(infos)))
        for i in range(len(idx) - 1, 0, -1):
            j = rnd.next_int(i + 1); idx[i], idx[j] = idx[j], idx[i]
        done = 0
        for i in idx:
            if done >= n: break
            wpos, local, state, nb = infos[i]
            out = run_processors(cv, [pr["delegate"]], wpos, local, state, nb, ref)
            if out is None or out[1:] == (state, nb): continue
            infos[i] = (out[0], local, out[1], out[2]); done += 1
    return infos

# ------------------------------------------------------------------ pool elements
class Element:
    def __init__(self, js, projection=None):
        self.js = js
        self.kind = strip(js["element_type"])
        self.projection = projection or js.get("projection", "rigid")
        if self.kind == "list_pool_element":
            self.subs = [Element(e, self.projection) for e in js["elements"]]
    @property
    def empty(self): return self.kind == "empty_pool_element"
    def tpl(self): return template(self.js["location"])
    def size(self, rot):
        if self.kind in ("single_pool_element", "legacy_single_pool_element"):
            s = self.tpl().size
        elif self.kind == "list_pool_element":
            ss = [e.size(rot) for e in self.subs]; s = tuple(max(v[i] for v in ss) for i in range(3))
            return s
        else:
            return (0, 0, 0)
        return (s[2], s[1], s[0]) if rot % 2 else s
    def bbox(self, pos, rot):
        if self.kind in ("single_pool_element", "legacy_single_pool_element"):
            return tbox(self.tpl().size, pos, rot)
        if self.kind == "list_pool_element":
            bs = [e.bbox(pos, rot) for e in self.subs if not e.empty]
            return BB(min(b.x0 for b in bs), min(b.y0 for b in bs), min(b.z0 for b in bs), max(b.x1 for b in bs), max(b.y1 for b in bs), max(b.z1 for b in bs))
        return BB(pos[0], pos[1], pos[2], pos[0], pos[1], pos[2])
    def jigsaws(self, pos, rot, rnd):
        """getShuffledJigsawBlocks: [(wx, wy, wz, front, top, info)], shuffled then stable-sorted by selection priority"""
        if self.kind == "list_pool_element":
            return self.subs[0].jigsaws(pos, rot, rnd)
        if self.kind == "feature_pool_element":
            return [(pos[0], pos[1], pos[2], "down", "south", {"name": "minecraft:bottom", "target": "minecraft:empty", "pool": "minecraft:empty",
                     "joint": "rollable", "final_state": "minecraft:air", "selection_priority": 0, "placement_priority": 0})]
        if self.empty:
            return []
        out = []
        for (x, y, z, f, t, info) in self.tpl().jigsaws:
            a = rot_pos(x, y, z, rot)
            out.append((a[0] + pos[0], a[1] + pos[1], a[2] + pos[2], rot_dir(f, rot), rot_dir(t, rot), info))
        shuffle(out, rnd)
        out.sort(key=lambda j: -j[5]["selection_priority"])
        return out
    def ground_delta(self): return 1
    def nbt(self):
        return to_nbt(self.js)

def to_nbt(v):
    if isinstance(v, bool): return tag.Byte(int(v))
    if isinstance(v, int): return tag.Int(v)
    if isinstance(v, float): return tag.Float(v)
    if isinstance(v, str): return tag.String(v)
    if isinstance(v, dict): return tag.Compound({k: to_nbt(x) for k, x in v.items()})
    items = [to_nbt(x) for x in v]
    return tag.List[type(items[0]) if items else tag.Compound](items)

def shuffle(lst, rnd):
    """Util.shuffle / Collections.shuffle-like (backwards Fisher-Yates)"""
    for i in range(len(lst) - 1, 0, -1):
        j = rnd.next_int(i + 1); lst[i], lst[j] = lst[j], lst[i]

class Pool:
    def __init__(self, name):
        js = P.jload(f"data/minecraft/worldgen/template_pool/{strip(name)}.json")
        self.name = name
        self.fallback = js.get("fallback", "minecraft:empty")
        self.entries = [(Element(e["element"]), e["weight"]) for e in js["elements"]]
        self.flat = [el for el, w in self.entries for _ in range(w)]
    def shuffled(self, rnd):
        l = list(self.flat); shuffle(l, rnd); return l
    def random(self, rnd):
        return self.flat[rnd.next_int(len(self.flat))]
    def max_size(self):
        return max([e.bbox((0, 0, 0), 0).ys() for e in self.flat if not e.empty] or [0])
_POOLS = {}
def pool(name):
    name = name if ":" in name else "minecraft:" + name
    if name == "minecraft:empty":
        return None
    if name not in _POOLS:
        try:
            _POOLS[name] = Pool(name)
        except KeyError:
            _POOLS[name] = None
    return _POOLS[name]

def pool_aliases(js, rnd):
    out = {}
    for a in js.get("pool_aliases", []):
        k = strip(a["type"])
        if k == "direct":
            out[a["alias"]] = a["target"]
        elif k == "random":
            out[a["alias"]] = weighted(a["targets"], rnd)
        elif k == "random_group":
            for b in weighted(a["groups"], rnd):
                if strip(b["type"]) == "direct":
                    out[b["alias"]] = b["target"]
                else:
                    out[b["alias"]] = weighted(b["targets"], rnd)
    return out
def weighted(lst, rnd):
    tot = sum(e["weight"] for e in lst); r = rnd.next_int(tot)
    for e in lst:
        r -= e["weight"]
        if r < 0:
            return e["data"]

# ------------------------------------------------------------------ the layout
class PPiece:
    def __init__(self, el, pos, rot, box, delta, depth):
        self.el, self.pos, self.rot, self.box, self.delta, self.depth = el, pos, rot, box, delta, depth
        self.junctions = []
    def nbt(self):
        c = tag.Compound({"id": tag.String("minecraft:jigsaw"), "BB": tag.IntArray(self.box.ints()), "O": tag.Int(-1), "GD": tag.Int(0),
                          "PosX": tag.Int(self.pos[0]), "PosY": tag.Int(self.pos[1]), "PosZ": tag.Int(self.pos[2]),
                          "ground_level_delta": tag.Int(self.delta), "pool_element": self.el.nbt(), "rotation": tag.String(ROT_NAMES[self.rot]),
                          "junctions": tag.List[tag.Compound]([tag.Compound({"source_x": tag.Int(a), "source_ground_y": tag.Int(b), "source_z": tag.Int(c_),
                                                                             "delta_y": tag.Int(d), "dest_proj": tag.String(e)}) for a, b, c_, d, e in self.junctions])})
        return c

class Free:
    """a VoxelShape that starts as one box and has boxes cut out of it"""
    def __init__(self, outer, cut=()):
        self.outer = outer; self.cut = list(cut)
    def fits(self, b):
        o = self.outer
        if not (o.x0 <= b.x0 and b.x1 <= o.x1 and o.y0 <= b.y0 and b.y1 <= o.y1 and o.z0 <= b.z0 and b.z1 <= o.z1):
            return False
        return not any(b.intersects(c) for c in self.cut)

def can_attach(src, tgt):
    """JigsawBlock.canAttach"""
    if tgt[3] != OPP[src[3]]:
        return False
    if src[5]["joint"] != "rollable" and src[4] != tgt[4]:
        return False
    return src[5]["target"] == tgt[5]["name"]

def layout(cv, sid, seed, cx, cz, start_y=None):
    """JigsawPlacement.addPieces -> list of PPiece or None"""
    js = P.jload(f"data/minecraft/worldgen/structure/{strip(sid)}.json")
    rnd = JRandom(); rnd.set_large_feature_seed(seed, cx, cz)
    aliases = pool_aliases(js, rnd)
    lookup = lambda p: aliases.get(p, p)
    sh = js["start_height"]
    if start_y is None:
        if "absolute" in sh:
            start_y = sh["absolute"]
        else:
            lo, hi = sh["min_inclusive"]["absolute"], sh["max_inclusive"]["absolute"]
            start_y = rnd.next_int_between(lo, hi)
    rot = rnd.next_int(4)
    sp = pool(lookup(js["start_pool"]))
    el = sp.random(rnd)
    if el.empty:
        return None
    x0, z0 = cx * 16, cz * 16
    anchor = (x0, start_y, z0)
    pos = anchor
    if "start_jigsaw_name" in js:
        for j in el.jigsaws((0, 0, 0), rot, rnd):
            if j[5]["name"] == js["start_jigsaw_name"]:
                pos = (x0 - j[0], start_y - j[1], z0 - j[2]); anchor = (x0, start_y, z0); break
        else:
            return None
    box = el.bbox(pos, rot)
    cxx = (box.x1 + box.x0) // 2; czz = (box.z1 + box.z0) // 2
    if "project_start_to_heightmap" in js:
        if not cv.exists(cxx, czz):
            return None
        bottom = start_y + cv.first_free(cxx, czz)
    else:
        bottom = anchor[1]
    dy = bottom - (box.y0 + el.ground_delta())
    pos = (pos[0], pos[1] + dy, pos[2]); box.move(0, dy, 0)
    start = PPiece(el, pos, rot, box, el.ground_delta(), 0)
    pieces = [start]
    size = js["size"]
    if size <= 0:
        return pieces
    md = js["max_distance_from_center"]
    md_h, md_v = (md, md) if isinstance(md, int) else (md["horizontal"], md.get("vertical", md["horizontal"]))
    pad = js.get("dimension_padding", 0)
    pb, pt = (pad, pad) if isinstance(pad, int) else (pad.get("bottom", 0), pad.get("top", 0))
    cy = box.y0 + start.delta
    outer = BB(cxx - md_h, max(cy - md_v, A.MIN_Y + pb), czz - md_h, cxx + md_h, min(cy + md_v, A.MAX_Y - 1 - pt), czz + md_h)
    free = Free(outer, [box])
    expansion = js.get("use_expansion_hack", False)
    queue = [(0, 0, start, free, 0)]       # (-priority, seq, piece, free, depth)
    seq = 1
    import heapq
    surf = {}
    def ffh(x, z):
        if (x, z) not in surf:
            surf[(x, z)] = cv.first_free(x, z) if cv.exists(x, z) else start.box.y0
        return surf[(x, z)]
    while queue:
        _, _, src, cfree, depth = heapq.heappop(queue)
        s_el, s_pos, s_rot = src.el, src.pos, src.rot
        s_rigid = s_el.projection == "rigid"
        sbox = src.box; sby = sbox.y0
        sfree = None
        for sj in s_el.jigsaws(s_pos, s_rot, rnd):
            front = sj[3]; d = DIRS6[front]
            tpos = (sj[0] + d[0], sj[1] + d[1], sj[2] + d[2])
            sj_local_y = sj[1] - sby
            base_h = None
            tp = pool(lookup(sj[5]["pool"]))
            if tp is None:
                continue
            fb = pool(tp.fallback)
            if sbox.inside(*tpos):
                if sfree is None:
                    sfree = Free(sbox.copy())
                cf = sfree
            else:
                cf = cfree
            cands = []
            if depth != size:
                cands += tp.shuffled(rnd)
            if fb is not None:
                cands += fb.shuffled(rnd)
            placed = False
            for t_el in cands:
                if t_el.empty:
                    break
                rots = [0, 1, 2, 3]; shuffle(rots, rnd)
                for t_rot in rots:
                    tjs = t_el.jigsaws((0, 0, 0), t_rot, rnd)
                    hack = t_el.bbox((0, 0, 0), t_rot)
                    expand = 0
                    if expansion and hack.ys() <= 16:
                        for tj in tjs:
                            dd = DIRS6[tj[3]]
                            if not hack.inside(tj[0] + dd[0], tj[1] + dd[1], tj[2] + dd[2]):
                                continue
                            cp = pool(lookup(tj[5]["pool"]))
                            cfb = pool(cp.fallback) if cp else None
                            expand = max(expand, cp.max_size() if cp else 0, cfb.max_size() if cfb else 0)
                    for tj in tjs:
                        if not can_attach(sj, tj):
                            continue
                        raw_pos = (tpos[0] - tj[0], tpos[1] - tj[1], tpos[2] - tj[2])
                        raw_box = t_el.bbox(raw_pos, t_rot)
                        t_rigid = t_el.projection == "rigid"
                        tj_local_y = tj[1]
                        delta_y = sj_local_y - tj_local_y + d[1]
                        if s_rigid and t_rigid:
                            tby = sby + delta_y
                        else:
                            if base_h is None:
                                base_h = ffh(sj[0], sj[2])
                            tby = base_h - tj_local_y
                        yo = tby - raw_box.y0
                        tbox_ = raw_box.copy(); tbox_.move(0, yo, 0)
                        t_pos = (raw_pos[0], raw_pos[1] + yo, raw_pos[2])
                        test = tbox_
                        if expand > 0:
                            ns = max(expand + 1, tbox_.y1 - tbox_.y0)
                            test = tbox_.copy(); test.y1 = max(test.y1, test.y0 + ns); tbox_ = test
                        if not cf.fits(test):
                            continue
                        s_gd = src.delta
                        t_gd = s_gd - delta_y if t_rigid else t_el.ground_delta()
                        cf.cut.append(tbox_)
                        tp_ = PPiece(t_el, t_pos, t_rot, tbox_, t_gd, depth + 1)
                        if s_rigid:
                            jy = sby + sj_local_y
                        elif t_rigid:
                            jy = tby + tj_local_y
                        else:
                            if base_h is None:
                                base_h = ffh(sj[0], sj[2])
                            jy = base_h + delta_y // 2
                        src.junctions.append((tpos[0], jy - sj_local_y + s_gd, tpos[2], delta_y, t_el.projection))
                        tp_.junctions.append((sj[0], jy - tj_local_y + t_gd, sj[2], -delta_y, s_el.projection))
                        pieces.append(tp_)
                        if depth + 1 <= size:
                            heapq.heappush(queue, (-sj[5]["placement_priority"], seq, tp_, cf, depth + 1)); seq += 1
                        placed = True
                        break
                    if placed: break
                if placed: break
    return pieces

# ------------------------------------------------------------------ placing
VILLAGER_TYPE = {"village_plains": "plains", "village_desert": "desert", "village_savanna": "savanna", "village_taiga": "taiga", "village_snowy": "snow"}

def place_element(cv, el, pos, rot, ref, rnd, sid, liquid="apply_waterlogging"):
    if el.kind == "list_pool_element":
        for e in el.subs:
            place_element(cv, e, pos, rot, ref, rnd, sid, liquid)
        return
    if el.kind == "feature_pool_element":
        from features import place_feature
        place_feature(cv, strip(el.js["feature"]), pos, rnd)
        return
    if el.empty:
        return
    t = el.tpl()
    procs = [{"processor_type": "block_ignore", "blocks": [{"Name": "structure_block"}] + ([{"Name": "air"}] if el.kind.startswith("legacy") else [])}]
    procs += resolve_processors(el.js.get("processors"))
    if el.projection == "terrain_matching":
        procs.append({"processor_type": "gravity", "heightmap": "WORLD_SURFACE_WG", "offset": -1})
    pal = t.palettes[rnd.next_int(len(t.palettes))] if len(t.palettes) > 1 else t.palettes[0]
    infos = []
    for (x, y, z, si, nb) in t.blocks:
        st = pal[si]
        if st.startswith("jigsaw"):           # JigsawReplacementProcessor (runs right after block_ignore)
            st = strip(str(nb.get("final_state", "minecraft:air"))) if nb is not None else st
            nb = None
            if st.startswith("structure_void"):
                continue
        a = rot_pos(x, y, z, rot)
        w = (a[0] + pos[0], a[1] + pos[1], a[2] + pos[2])
        out = run_processors(cv, procs, w, (x, y, z), st, nb, ref)
        if out is None:
            continue
        infos.append((out[0], (x, y, z), out[1], out[2]))
    infos = run_capped(cv, procs, infos, ref, rnd)
    for (w, local, st, nb) in infos:
        st = transform(st, None, rot)
        if liquid == "apply_waterlogging" and "waterlogged=" in st:
            prev = cv.get(*w)
            if prev.startswith("water") and "level=0" in prev or prev == "water":
                st = st.replace("waterlogged=false", "waterlogged=true")
        cv.set(*w, st)
        if nb is not None:
            nb = tag.Compound(dict(nb))
            bid = str(nb.get("id", "minecraft:" + st.split("[")[0]))
            if "LootTable" in nb:
                nb["LootTableSeed"] = tag.Long(rnd.next_long())
            for k in ("x", "y", "z", "id"):
                nb.pop(k, None)
            cv.set_be(*w, bid, nb)
    # entities
    for (ep, bp, enb) in t.entities:
        b = rot_pos(*bp, rot)
        bw = (b[0] + pos[0], b[1] + pos[1], b[2] + pos[2])
        e = rot_vec(ep, rot)
        ew = (e[0] + pos[0], e[1] + pos[1], e[2] + pos[2])
        n = tag.Compound(dict(enb))
        n.pop("UUID", None)
        n["Pos"] = tag.List[tag.Double]([tag.Double(v) for v in ew])
        if "Rotation" in n:
            r = [float(v) for v in n["Rotation"]]
            n["Rotation"] = tag.List[tag.Float]([tag.Float((r[0] + 90 * rot) % 360), tag.Float(r[1])])
        if "block_pos" in n:
            n["block_pos"] = tag.IntArray(list(bw))
        if "Facing" in n and int(n["Facing"]) >= 2:
            f = ("north", "south", "west", "east")[int(n["Facing"]) - 2]
            n["Facing"] = tag.Byte(2 + ("north", "south", "west", "east").index(rot_dir(f, rot)))
        eid = strip(str(n.get("id", "")))
        if eid in ("villager", "zombie_villager") and sid in VILLAGER_TYPE:
            vd = tag.Compound(dict(n.get("VillagerData", {})))
            vd["type"] = tag.String("minecraft:" + VILLAGER_TYPE[sid])
            vd.setdefault("profession", tag.String("minecraft:none")); vd.setdefault("level", tag.Int(1))
            n["VillagerData"] = vd
        if eid in ("villager", "iron_golem", "cat", "horse", "cow", "pig", "sheep", "camel", "allay"):
            n["PersistenceRequired"] = tag.Byte(1)
        cv.W.add_entity(n, ew[0], ew[2])

def rot_vec(p, rot):
    x, y, z = p
    if rot == 0: return x, y, z
    if rot == 1: return 1.0 - z, y, x
    if rot == 2: return 1.0 - x, y, 1.0 - z
    return z, y, 1.0 - x

# ------------------------------------------------------------------ terrain adaptation (approximate beardifier)
NATURAL = ("stone", "deepslate", "dirt", "grass_block", "podzol", "mycelium", "coarse_dirt", "rooted_dirt", "sand", "red_sand",
           "gravel", "clay", "sandstone", "red_sandstone", "terracotta", "snow_block", "powder_snow", "ice", "packed_ice", "mud",
           "granite", "diorite", "andesite", "tuff", "calcite", "moss_block", "water", "dripstone_block")
def natural(s):
    n = s.split("[")[0]
    return n in NATURAL or n.endswith("_terracotta") or A_plant(n) or n.endswith("_ore")
def A_plant(n):
    from core import PLANTISH
    return PLANTISH(n)

def clear_trees(cv, boxes, pad=2):
    """remove whole trees (connected logs + leaves) that reach into the boxes (trees grow after structures in vanilla)"""
    seen = set()
    for b in boxes:
        for x in range(b.x0 - pad, b.x1 + pad + 1):
            for z in range(b.z0 - pad, b.z1 + pad + 1):
                if not cv.exists(x, z):
                    continue
                for y in range(b.y0, b.y1 + 14):
                    s = cv.get(x, y, z)
                    if ("leaves" in s or s.split("[")[0].endswith(("_log", "_wood"))) and (x, y, z) not in seen:
                        comp = [(x, y, z)]; seen.add((x, y, z)); i = 0
                        while i < len(comp) and len(comp) < 4000:
                            px, py, pz = comp[i]; i += 1
                            for dx, dy, dz in ((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1)):
                                q = (px + dx, py + dy, pz + dz)
                                if q in seen or not cv.exists(q[0], q[2]): continue
                                t = cv.get(*q).split("[")[0]
                                if "leaves" in t or (t.endswith(("_log", "_wood")) and not t.startswith("stripped")) or t in ("vine", "bee_nest", "cocoa"):
                                    seen.add(q); comp.append(q)
                        for q in comp:
                            cv.set(*q, "air")

def beard(cv, pieces, soil):
    """rigid pieces: clear terrain inside them above the floor, fill under them down to the ground (tapered skirt)"""
    for p in pieces:
        if p.el.projection != "rigid" or p.el.kind == "feature_pool_element":
            continue
        b = p.box; floor = b.y0 + p.delta - 1
        for x in range(b.x0 - 3, b.x1 + 4):
            for z in range(b.z0 - 3, b.z1 + 4):
                if not cv.exists(x, z):
                    continue
                d = max(b.x0 - x, x - b.x1, b.z0 - z, z - b.z1, 0)
                # clear above
                for y in range(floor + 1 + d, b.y1 + 2 + (0 if d == 0 else 0)):
                    s = cv.get(x, y, z)
                    if natural(s) and not s.startswith("water"):
                        cv.set(x, y, z, "air")
                # fill below
                top = floor - d
                y = top
                while y > top - 24:
                    s = cv.get(x, y, z)
                    if not (is_air(s) or s.startswith("water") or A_plant(s.split("[")[0])):
                        break
                    cv.set(x, y, z, soil[1] if y < top else soil[0]); y -= 1
                if d and y == top - 0:   # surface already solid: make the top block soil-coloured
                    pass

def encapsulate(cv, pieces):
    """trial chambers: a solid shell round every piece where caves cut into it"""
    boxes = [p.box for p in pieces]
    for b in boxes:
        for x in range(b.x0 - 1, b.x1 + 2):
            for z in range(b.z0 - 1, b.z1 + 2):
                for y in range(b.y0 - 1, b.y1 + 2):
                    if b.x0 <= x <= b.x1 and b.z0 <= z <= b.z1 and b.y0 <= y <= b.y1:
                        continue
                    if any(o.inside(x, y, z) for o in boxes):
                        continue
                    s = cv.get(x, y, z)
                    if is_air(s) or s.startswith(("water", "lava")):
                        cv.set(x, y, z, "deepslate" if y < 0 else "stone")

SOIL = {"village_desert": ("sand", "sandstone"), "village_snowy": ("snow_block", "dirt"), "village_savanna": ("grass_block", "dirt"),
        "village_taiga": ("grass_block", "dirt"), "village_plains": ("grass_block", "dirt"), "pillager_outpost": ("grass_block", "dirt")}

def place(cv, sid, seed, cx, cz, pieces):
    js = P.jload(f"data/minecraft/worldgen/structure/{strip(sid)}.json")
    rnd = JRandom(); rnd.set_decoration_seed(seed, cx, cz)
    ta = js.get("terrain_adaptation", "none")
    liquid = js.get("liquid_settings", "apply_waterlogging")
    if js.get("step") == "surface_structures":
        clear_trees(cv, [p.box for p in pieces])
    if ta in ("beard_thin", "beard_box"):
        beard(cv, pieces, SOIL.get(strip(sid), ("grass_block", "dirt")))
    if ta == "encapsulate":
        encapsulate(cv, pieces)
    for p in pieces:
        ref = p.pos
        place_element(cv, p.el, p.pos, p.rot, ref, rnd, strip(sid), liquid)
    # loose plants left floating on/inside placed paths
    bb = BB(min(p.box.x0 for p in pieces), min(p.box.y0 for p in pieces), min(p.box.z0 for p in pieces),
            max(p.box.x1 for p in pieces), max(p.box.y1 for p in pieces), max(p.box.z1 for p in pieces))
    cv.add_start("minecraft:" + strip(sid), cx, cz, [p.nbt() for p in pieces], bb)
    return bb
