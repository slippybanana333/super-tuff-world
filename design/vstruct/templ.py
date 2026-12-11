"""Template-based single-piece structures, ported from the decompiled code: igloo, shipwreck, ruined portal,
ocean ruins, buried treasure. Templates are read from the vanilla jar at run time."""
import os, sys
from nbtlib import tag
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from jrand import JRandom
from core import BB, transform, parse, fmt, is_air, is_liquid, A_chunk_long
import jigsaw as J
import plan as P

ROTS = ("NONE", "CLOCKWISE_90", "CLOCKWISE_180", "COUNTERCLOCKWISE_90")
MIRRORS = {None: "NONE", "lr": "LEFT_RIGHT", "fb": "FRONT_BACK"}

def tf(x, y, z, mirror, rot, pivot):
    """StructureTemplate.transform(pos, mirror, rotation, pivot)"""
    if mirror == "lr": z = -z
    elif mirror == "fb": x = -x
    px, pz = pivot[0], pivot[2]
    if rot == 2: return px + px - x, y, pz + pz - z
    if rot == 3: return px - pz + z, y, px + pz - x
    if rot == 1: return px + pz - z, y, pz - px + x
    return x, y, z
def tf_vec(x, y, z, mirror, rot, pivot):
    if mirror == "lr": z = 1.0 - z
    elif mirror == "fb": x = 1.0 - x
    px, pz = pivot[0], pivot[2]
    if rot == 2: return px + px + 1 - x, y, pz + pz + 1 - z
    if rot == 3: return px - pz + z, y, px + pz + 1 - x
    if rot == 1: return px + pz + 1 - z, y, pz - px + x
    return x, y, z

def tpl_box(t, pos, mirror, rot, pivot):
    sx, sy, sz = t.size
    a = tf(0, 0, 0, mirror, rot, pivot); b = tf(sx - 1, sy - 1, sz - 1, mirror, rot, pivot)
    return BB(a[0] + pos[0], a[1] + pos[1], a[2] + pos[2], b[0] + pos[0], b[1] + pos[1], b[2] + pos[2])

def place_template(cv, t, pos, rnd, mirror=None, rot=0, pivot=(0, 0, 0), procs=(), ignore_air=True, waterlog=True, ref=None):
    """StructureTemplate.placeInWorld (+ data markers returned as [(metadata, world pos)])"""
    ref = ref or pos
    procs = [{"processor_type": "block_ignore", "blocks": [{"Name": "structure_block"}] + ([{"Name": "air"}] if ignore_air else [])}] + list(procs)
    pal = t.palettes[rnd.next_int(len(t.palettes))] if len(t.palettes) > 1 else t.palettes[0]
    markers = []
    infos = []
    for (x, y, z, si, nb) in t.blocks:
        st = pal[si]
        a = tf(x, y, z, mirror, rot, pivot)
        w = (a[0] + pos[0], a[1] + pos[1], a[2] + pos[2])
        if st.startswith("structure_block"):
            if nb is not None and str(nb.get("mode", "")).upper() == "DATA":
                markers.append((str(nb.get("metadata", "")), w))
            continue
        if st.startswith("jigsaw"):
            st = J.strip(str(nb.get("final_state", "minecraft:air"))) if nb is not None else "air"; nb = None
        out = run(cv, procs, w, (x, y, z), st, nb, ref)
        if out is None:
            continue
        infos.append((out[0], (x, y, z), out[1], out[2]))
    infos = J.run_capped(cv, procs, infos, ref, rnd)
    for (w, local, st, nb) in infos:
        st = transform(st, mirror, rot)
        if waterlog and "waterlogged=" in st:
            prev = cv.get(*w)
            if prev == "water" or prev.startswith("water[") and "level=0" in prev:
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
    for (ep, bp, enb) in t.entities:
        b = tf(*bp, mirror, rot, pivot)
        e = tf_vec(*ep, mirror, rot, pivot)
        ew = (e[0] + pos[0], e[1] + pos[1], e[2] + pos[2])
        n = tag.Compound(dict(enb)); n.pop("UUID", None)
        n["Pos"] = tag.List[tag.Double]([tag.Double(v) for v in ew])
        cv.W.add_entity(n, ew[0], ew[2])
    return markers

def run(cv, procs, w, local, st, nb, ref):
    out = []
    for pr in procs:
        k = J.strip(pr["processor_type"])
        if k == "block_age":
            r = JRandom(J.seed_at(*w)); st = block_age(st, r, pr["mossiness"])
        elif k == "lava_submerged":
            if cv.get(*w).startswith("lava") and not full_block(st):
                st = "lava[level=0]"
        elif k == "blackstone_replace":
            pass
        else:
            o = J.run_processors(cv, [pr], w, local, st, nb, ref)
            if o is None:
                return None
            w, st, nb = o
    return w, st, nb

def full_block(st):
    n = st.split("[")[0]
    return not any(k in n for k in ("slab", "stairs", "wall", "fence", "bars", "pane", "door", "chain", "lantern", "torch", "vine", "leaves", "air", "grass", "chest", "button"))

def block_age(st, r, moss):
    """BlockAgeProcessor"""
    n, p = parse(st)
    pick = lambda arr: arr[r.next_int(len(arr))]
    def mossy_or(non, mossy):
        return pick(mossy) if r.next_float() < moss else pick(non)
    if n in ("stone_bricks", "stone", "chiseled_stone_bricks"):
        if r.next_float() >= 0.5: return st
        f = ("north", "east", "south", "west")[r.next_int(4)]; h = ("top", "bottom")[r.next_int(2)]
        f2 = ("north", "east", "south", "west")[r.next_int(4)]; h2 = ("top", "bottom")[r.next_int(2)]
        return mossy_or(["cracked_stone_bricks", f"stone_brick_stairs[facing={f},half={h}]"], ["mossy_stone_bricks", f"mossy_stone_brick_stairs[facing={f2},half={h2}]"])
    if n.endswith("_stairs"):
        if r.next_float() >= 0.5: return st
        return mossy_or(["stone_slab", "stone_brick_slab"], [fmt("mossy_stone_brick_stairs", p), "mossy_stone_brick_slab"])
    if n.endswith("_slab"):
        return fmt("mossy_stone_brick_slab", p) if r.next_float() < moss else st
    if n.endswith("_wall"):
        return fmt("mossy_stone_brick_wall", p) if r.next_float() < moss else st
    if n == "obsidian":
        return "crying_obsidian" if r.next_float() < 0.15 else st
    return st

class TPiece:
    """a TemplateStructurePiece record for the structure start"""
    def __init__(self, typ, tname, pos, box, extra):
        self.typ, self.tname, self.pos, self.box, self.extra = typ, tname, pos, box, extra
    def nbt(self):
        c = {"id": tag.String("minecraft:" + self.typ), "BB": tag.IntArray(self.box.ints()), "O": tag.Int(2), "GD": tag.Int(0),
             "TPX": tag.Int(self.pos[0]), "TPY": tag.Int(self.pos[1]), "TPZ": tag.Int(self.pos[2]), "Template": tag.String(self.tname)}
        c.update(self.extra)
        return tag.Compound(c)

def finish(cv, sid, cx, cz, pieces):
    bb = pieces[0].box.copy()
    for p in pieces[1:]:
        q = p.box
        bb = BB(min(bb.x0, q.x0), min(bb.y0, q.y0), min(bb.z0, q.z0), max(bb.x1, q.x1), max(bb.y1, q.y1), max(bb.z1, q.z1))
    cv.add_start("minecraft:" + sid, cx, cz, [p.nbt() for p in pieces], bb)
    return bb

def struct_random(seed, cx, cz):
    r = JRandom(); r.set_large_feature_seed(seed, cx, cz); return r
def deco_random(seed, cx, cz):
    r = JRandom(); r.set_decoration_seed(seed, cx, cz); return r

# ------------------------------------------------------------------ igloo
IGLOO_PIVOT = {"igloo/top": (3, 5, 5), "igloo/middle": (1, 3, 1), "igloo/bottom": (3, 6, 7)}
IGLOO_OFF = {"igloo/top": (0, 0, 0), "igloo/middle": (2, -3, 4), "igloo/bottom": (0, -3, -2)}
def igloo(cv, seed, cx, cz, biome=None):
    r = struct_random(seed, cx, cz)
    pos = (cx * 16, 90, cz * 16)
    rot = r.next_int(4)
    parts = []
    if r.next_double() < 0.5:
        depth = r.next_int(8) + 4
        parts.append(("igloo/bottom", depth * 3))
        for i in range(depth - 1):
            parts.append(("igloo/middle", i * 3))
    parts.append(("igloo/top", 0))
    dr = deco_random(seed, cx, cz)
    pieces = []
    # postProcess: height at the entrance of the top piece
    tp = J.template("igloo/top")
    off = IGLOO_OFF["igloo/top"]
    ent = tf(3 - off[0], 0, -off[2], None, rot, IGLOO_PIVOT["igloo/top"])
    h = cv.first_free(pos[0] + ent[0], pos[2] + ent[2])
    dy = h - 90 - 1
    J.clear_trees(cv, [tpl_box(tp, pos, None, rot, IGLOO_PIVOT["igloo/top"])])
    for name, d in parts:
        t = J.template(name); o = IGLOO_OFF[name]
        tpos = (pos[0] + o[0], pos[1] + o[1] - d, pos[2] + o[2])
        box = tpl_box(t, tpos, None, rot, IGLOO_PIVOT[name])
        pieces.append(TPiece("iglu", "minecraft:" + name, tpos, box, {"Rot": tag.String(ROTS[rot])}))
        wpos = (tpos[0], tpos[1] + dy, tpos[2])
        for meta, w in place_template(cv, t, wpos, dr, None, rot, IGLOO_PIVOT[name], waterlog=False, ignore_air=False):
            if meta == "chest":
                cv.set(*w, "air")
                below = (w[0], w[1] - 1, w[2])
                if cv.get(*below).startswith("chest"):
                    cv.set_be(*below, "chest", {"LootTable": tag.String("minecraft:chests/igloo_chest"), "LootTableSeed": tag.Long(dr.next_long())})
        if name == "igloo/top":
            tdp = tf(3, 0, 5, None, rot, IGLOO_PIVOT[name])
            tdw = (wpos[0] + tdp[0], wpos[1] + tdp[1], wpos[2] + tdp[2])
            b = cv.get(tdw[0], tdw[1] - 1, tdw[2])
            if not is_air(b) and not b.startswith("ladder"):
                cv.set(*tdw, "snow_block")
    # snow ground under the dome (vanilla igloos sit on the snow surface; fill gaps under the floor)
    tb = tpl_box(tp, (pos[0], pos[1] + dy, pos[2]), None, rot, IGLOO_PIVOT["igloo/top"])
    for x in range(tb.x0, tb.x1 + 1):
        for z in range(tb.z0, tb.z1 + 1):
            y = tb.y0 - 1
            while y > tb.y0 - 8 and (is_air(cv.get(x, y, z)) or J.A_plant(cv.get(x, y, z).split("[")[0])):
                cv.set(x, y, z, "snow_block"); y -= 1
    return finish(cv, "igloo", cx, cz, pieces)

# ------------------------------------------------------------------ shipwreck
SW_BEACHED = ["with_mast", "sideways_full", "sideways_fronthalf", "sideways_backhalf", "rightsideup_full", "rightsideup_fronthalf",
              "rightsideup_backhalf", "with_mast_degraded", "rightsideup_full_degraded", "rightsideup_fronthalf_degraded", "rightsideup_backhalf_degraded"]
SW_OCEAN = ["with_mast", "upsidedown_full", "upsidedown_fronthalf", "upsidedown_backhalf", "sideways_full", "sideways_fronthalf", "sideways_backhalf",
            "rightsideup_full", "rightsideup_fronthalf", "rightsideup_backhalf", "with_mast_degraded", "upsidedown_full_degraded",
            "upsidedown_fronthalf_degraded", "upsidedown_backhalf_degraded", "sideways_full_degraded", "sideways_fronthalf_degraded",
            "sideways_backhalf_degraded", "rightsideup_full_degraded", "rightsideup_fronthalf_degraded", "rightsideup_backhalf_degraded"]
SW_LOOT = {"map_chest": "chests/shipwreck_map", "treasure_chest": "chests/shipwreck_treasure", "supply_chest": "chests/shipwreck_supply"}
SW_PIVOT = (4, 0, 15)
def shipwreck(cv, seed, cx, cz, beached=False):
    r = struct_random(seed, cx, cz)
    rot = r.next_int(4)
    lst = SW_BEACHED if beached else SW_OCEAN
    name = "shipwreck/" + lst[r.next_int(len(lst))]
    t = J.template(name)
    pos = (cx * 16, 90, cz * 16)
    sx, sy, sz = t.size
    kind = "wg" if beached else "floor"
    hs = []
    for x in range(sx):
        for z in range(sz):
            hs.append(cv.top(pos[0] + x, pos[2] + z, kind) + 1)
    mean = sum(hs) // len(hs); mn = min(hs)
    dr = deco_random(seed, cx, cz)
    y = mn - sy // 2 - dr.next_int(3) if beached else mean
    tpos = (pos[0], y, pos[2])
    box = tpl_box(t, tpos, None, rot, SW_PIVOT)
    for meta, w in place_template(cv, t, tpos, dr, None, rot, SW_PIVOT, ignore_air=True):
        if meta in SW_LOOT:
            below = (w[0], w[1] - 1, w[2])
            if cv.get(*below).startswith("chest"):
                cv.set_be(*below, "chest", {"LootTable": tag.String("minecraft:" + SW_LOOT[meta]), "LootTableSeed": tag.Long(dr.next_long())})
    p = TPiece("shipwreck", "minecraft:" + name, tpos, box, {"isBeached": tag.Byte(int(beached)), "Rot": tag.String(ROTS[rot]), "height_adjusted": tag.Byte(1)})
    return finish(cv, "shipwreck_beached" if beached else "shipwreck", cx, cz, [p])

# ------------------------------------------------------------------ ruined portal
COLD_BIOMES = {"snowy_plains", "ice_spikes", "snowy_taiga", "snowy_beach", "grove", "snowy_slopes", "jagged_peaks", "frozen_peaks",
               "frozen_river", "frozen_ocean", "deep_frozen_ocean", "cold_ocean", "deep_cold_ocean", "windswept_hills",
               "windswept_gravelly_hills", "windswept_forest", "taiga", "old_growth_pine_taiga", "old_growth_spruce_taiga", "stony_peaks"}
def ruined_portal(cv, seed, cx, cz, sid, biome="plains"):
    js = P.jload(f"data/minecraft/worldgen/structure/{sid}.json")
    setups = js["setups"]
    r = struct_random(seed, cx, cz)
    if len(setups) > 1:
        tot = sum(s["weight"] for s in setups); pick = r.next_float(); setup = setups[-1]
        for s in setups:
            pick -= s["weight"] / tot
            if pick < 0:
                setup = s; break
    else:
        setup = setups[0]
    ap = setup["air_pocket_probability"]
    air = False if ap == 0 else True if ap == 1 else r.next_float() < ap
    if r.next_float() < 0.05:
        name = "ruined_portal/giant_portal_%d" % (r.next_int(3) + 1)
    else:
        name = "ruined_portal/portal_%d" % (r.next_int(10) + 1)
    t = J.template(name)
    rot = r.next_int(4)
    mirror = None if r.next_float() < 0.5 else "fb"
    pivot = (t.size[0] // 2, 0, t.size[2] // 2)
    base = (cx * 16, 0, cz * 16)
    bb = tpl_box(t, base, mirror, rot, pivot)
    c = bb.center()
    placement = setup["placement"]
    floor = placement == "on_ocean_floor"
    surf = cv.top(c[0], c[2], "floor" if floor else "wg")
    ys = bb.ys(); miny = -64 + 15
    if placement == "in_mountain":
        mx = surf - ys; y = r.next_int_between(70, mx) if 70 < mx else mx
    elif placement == "underground":
        mx = surf - ys; y = r.next_int_between(miny, mx) if miny < mx else mx
    elif placement == "partly_buried":
        y = surf - ys + r.next_int_between(2, 8)
    else:
        y = surf
    corners = [(bb.x0, bb.z0), (bb.x1, bb.z0), (bb.x0, bb.z1), (bb.x1, bb.z1)]
    tops = [cv.top(x, z, "floor") for x, z in corners]
    while y > miny:
        if sum(1 for tt in tops if tt >= y) >= 3:
            break
        y -= 1
    tpos = (base[0], y, base[2])
    cold = setup["can_be_cold"] and biome in COLD_BIOMES
    props = {"cold": cold, "mossiness": setup["mossiness"], "air_pocket": air, "overgrown": setup["overgrown"], "vines": setup["vines"],
             "replace_with_blackstone": setup["replace_with_blackstone"]}
    rules = [{"input_predicate": {"predicate_type": "random_block_match", "block": "gold_block", "probability": 0.3},
              "location_predicate": {"predicate_type": "always_true"}, "output_state": {"Name": "air"}}]
    if floor:
        rules.append({"input_predicate": {"predicate_type": "block_match", "block": "lava"}, "location_predicate": {"predicate_type": "always_true"}, "output_state": {"Name": "magma_block"}})
    elif cold:
        rules.append({"input_predicate": {"predicate_type": "block_match", "block": "lava"}, "location_predicate": {"predicate_type": "always_true"}, "output_state": {"Name": "netherrack"}})
    else:
        rules.append({"input_predicate": {"predicate_type": "random_block_match", "block": "lava", "probability": 0.2}, "location_predicate": {"predicate_type": "always_true"}, "output_state": {"Name": "magma_block"}})
    if not cold:
        rules.append({"input_predicate": {"predicate_type": "random_block_match", "block": "netherrack", "probability": 0.07}, "location_predicate": {"predicate_type": "always_true"}, "output_state": {"Name": "magma_block"}})
    procs = [{"processor_type": "rule", "rules": rules}, {"processor_type": "block_age", "mossiness": setup["mossiness"]},
             {"processor_type": "protected_blocks", "value": "#minecraft:features_cannot_replace"}, {"processor_type": "lava_submerged"}]
    dr = deco_random(seed, cx, cz)
    if placement == "on_land_surface":
        J.clear_trees(cv, [tpl_box(t, tpos, mirror, rot, pivot)])
    place_template(cv, t, tpos, dr, mirror, rot, pivot, procs=procs, ignore_air=not air)
    box = tpl_box(t, tpos, mirror, rot, pivot)
    # netherrack spread + drips
    follow = placement in ("on_land_surface", "on_ocean_floor")
    probs = [1, 1, 1, 1, 1, 1, 1, .9, .9, .8, .7, .6, .4, .2]
    c = box.center(); md = len(probs)
    aw = (box.xs() + box.zs()) // 2
    adj = dr.next_int(max(1, 8 - aw // 2))
    def ok(s):
        n = s.split("[")[0]
        return not is_air(s) and n not in ("obsidian", "lava", "bedrock", "chest", "spawner", "end_portal_frame", "reinforced_deepslate")
    def nether(x, y, z):
        if ok(cv.get(x, y, z)):
            cv.set(x, y, z, "magma_block" if not cold and dr.next_float() < 0.07 else "netherrack")
    def drip(x, y, z):
        nether(x, y, z)
        k = 8
        while k > 0 and dr.next_float() < 0.5:
            y -= 1; nether(x, y, z); k -= 1
    for x in range(c[0] - md, c[0] + md + 1):
        for z in range(c[2] - md, c[2] + md + 1):
            d = abs(x - c[0]) + abs(z - c[2]); ad = max(0, d + adj)
            if ad >= md or not dr.next_double() < probs[ad]:
                continue
            sy = cv.top(x, z, "floor" if floor else "wg")
            yy = sy if follow else min(box.y0, sy)
            if abs(yy - box.y0) > 3 or not ok(cv.get(x, yy, z)):
                continue
            nether(x, yy, z)
            if props["overgrown"] and dr.next_float() < 0.5 and cv.get(x, yy, z) == "netherrack" and is_air(cv.get(x, yy + 1, z)):
                cv.set(x, yy + 1, z, "jungle_leaves[distance=7,persistent=true,waterlogged=false]")
            drip(x, yy - 1, z)
    for x in range(box.x0 + 1, box.x1):
        for z in range(box.z0 + 1, box.z1):
            if cv.get(x, box.y0, z) == "netherrack":
                drip(x, box.y0 - 1, z)
    if props["vines"] or props["overgrown"]:
        for x in range(box.x0, box.x1 + 1):
            for y in range(box.y0, box.y1 + 1):
                for z in range(box.z0, box.z1 + 1):
                    s = cv.get(x, y, z)
                    if props["vines"] and not is_air(s) and not s.startswith("vine"):
                        d = ("north", "east", "south", "west")[dr.next_int(4)]
                        dx, dz = {"north": (0, -1), "south": (0, 1), "east": (1, 0), "west": (-1, 0)}[d]
                        if is_air(cv.get(x + dx, y, z + dz)) and full_block(s):
                            opp = {"north": "south", "south": "north", "east": "west", "west": "east"}[d]
                            cv.set(x + dx, y, z + dz, f"vine[{opp}=true]")
                    if props["overgrown"] and dr.next_float() < 0.5 and s == "netherrack" and is_air(cv.get(x, y + 1, z)):
                        cv.set(x, y + 1, z, "jungle_leaves[distance=7,persistent=true,waterlogged=false]")
    pc = tag.Compound({k: (tag.Byte(int(v)) if isinstance(v, bool) else tag.Float(v)) for k, v in props.items()})
    p = TPiece("rupo", "minecraft:" + name, tpos, box, {"Rotation": tag.String(ROTS[rot]), "Mirror": tag.String(MIRRORS[mirror]),
                                                         "VerticalPlacement": tag.String(placement), "Properties": pc})
    return finish(cv, sid, cx, cz, [p])

# ------------------------------------------------------------------ ocean ruins
OR = {k: ["underwater_ruin/%s_%d" % (k, i) for i in range(1, 9)] for k in ("warm", "brick", "cracked", "mossy")}
OR.update({"big_" + k: ["underwater_ruin/big_%s_%d" % (k, i) for i in (1, 2, 3, 8)] for k in ("brick", "mossy", "cracked")})
OR["big_warm"] = ["underwater_ruin/big_warm_%d" % i for i in (4, 5, 6, 7)]
def ocean_ruin(cv, seed, cx, cz, sid):
    js = P.jload(f"data/minecraft/worldgen/structure/{sid}.json")
    temp = js["biome_temp"]; large_p = js["large_probability"]; cluster_p = js["cluster_probability"]
    r = struct_random(seed, cx, cz)
    pos = (cx * 16, 90, cz * 16)
    rot = r.next_int(4)
    plan_ = []
    def add(p, ro, large, integ):
        if temp == "warm":
            lst = OR["big_warm"] if large else OR["warm"]
            plan_.append((lst[r.next_int(len(lst))], p, ro, integ, large))
        else:
            i = r.next_int(4 if large else 8)
            pre = "big_" if large else ""
            plan_.append((OR[pre + "brick"][i], p, ro, integ, large))
            plan_.append((OR[pre + "cracked"][i], p, ro, 0.7, large))
            plan_.append((OR[pre + "mossy"][i], p, ro, 0.5, large))
    large = r.next_float() <= large_p
    add(pos, rot, large, 0.9 if large else 0.8)
    if large and r.next_float() <= cluster_p:
        pc = tf(15, 0, 15, None, rot, (0, 0, 0)); pc = (pc[0] + pos[0], 90, pc[2] + pos[2])
        pbb = BB(pos[0], 90, pos[2], pc[0], 90, pc[2])
        o = (min(pos[0], pc[0]), 90, min(pos[2], pc[2]))
        rn = lambda a, b: r.next_int_between(a, b)
        allp = [(o[0] - 16 + rn(1, 8), 90, o[2] + 16 + rn(1, 7)), (o[0] - 16 + rn(1, 8), 90, o[2] + rn(1, 7)),
                (o[0] - 16 + rn(1, 8), 90, o[2] - 16 + rn(4, 8)), (o[0] + rn(1, 7), 90, o[2] + 16 + rn(1, 7)),
                (o[0] + rn(1, 7), 90, o[2] - 16 + rn(4, 6)), (o[0] + 16 + rn(1, 7), 90, o[2] + 16 + rn(3, 8)),
                (o[0] + 16 + rn(1, 7), 90, o[2] + rn(1, 7)), (o[0] + 16 + rn(1, 7), 90, o[2] - 16 + rn(4, 8))]
        n = r.next_int_between(4, 8)
        for _ in range(n):
            if not allp:
                continue
            p = allp.pop(r.next_int(len(allp)))
            nr = r.next_int(4)
            c = tf(5, 0, 6, None, nr, (0, 0, 0)); c = (c[0] + p[0], 90, c[2] + p[2])
            if BB(p[0], 90, p[2], c[0], 90, c[2]).intersects(pbb):
                continue
            add(p, nr, False, 0.8)
    dr = deco_random(seed, cx, cz)
    sus = ("gravel", "suspicious_gravel", "chests/../archaeology/ocean_ruin_cold") if temp == "cold" else ("sand", "suspicious_sand", "")
    loot_arch = "minecraft:archaeology/ocean_ruin_cold" if temp == "cold" else "minecraft:archaeology/ocean_ruin_warm"
    pieces = []
    for (name, p, ro, integ, lg) in plan_:
        t = J.template(name)
        y = cv.top(p[0], p[2], "floor") + 1
        corner = tf(t.size[0] - 1, 0, t.size[2] - 1, None, ro, (0, 0, 0)); corner = (corner[0] + p[0], corner[2] + p[2])
        # getHeight: drop onto the lowest floor if the ruin would hang over a step
        miny, top_, area = 512, y - 1, 0
        for x in range(min(p[0], corner[0]), max(p[0], corner[0]) + 1):
            for z in range(min(p[2], corner[1]), max(p[2], corner[1]) + 1):
                fy = y - 1
                while fy > -63:
                    s = cv.get(x, fy, z)
                    if not (is_air(s) or s.startswith("water") or "ice" in s.split("[")[0] or is_liquid(s) and "water" in s):
                        break
                    fy -= 1
                miny = min(miny, fy)
                if fy < top_ - 2:
                    area += 1
        if top_ - miny > 2 and area > abs(p[0] - corner[0]) - 2:
            y = miny + 1
        tpos = (p[0], y, p[2])
        procs = [{"processor_type": "block_rot", "integrity": integ},
                 {"processor_type": "capped", "limit": 5, "delegate": {"processor_type": "rule", "rules": [
                     {"input_predicate": {"predicate_type": "block_match", "block": sus[0]}, "location_predicate": {"predicate_type": "always_true"},
                      "output_state": {"Name": sus[1]}, "block_entity_modifier": {"type": "minecraft:append_loot", "loot_table": loot_arch}}]}}]
        for meta, w in place_template(cv, t, tpos, dr, None, ro, (0, 0, 0), procs=procs, ignore_air=True):
            if meta == "chest":
                wl = cv.get(*w).startswith("water")
                cv.set(*w, f"chest[facing=north,type=single,waterlogged={'true' if wl else 'false'}]")
                cv.set_be(*w, "chest", {"LootTable": tag.String("minecraft:chests/underwater_ruin_" + ("big" if lg else "small")), "LootTableSeed": tag.Long(dr.next_long())})
            elif meta == "drowned":
                n = tag.Compound({"id": tag.String("minecraft:drowned"), "Pos": tag.List[tag.Double]([tag.Double(w[0] + .5), tag.Double(w[1]), tag.Double(w[2] + .5)]),
                                  "PersistenceRequired": tag.Byte(1), "Rotation": tag.List[tag.Float]([tag.Float(0), tag.Float(0)])})
                cv.W.add_entity(n, w[0] + .5, w[2] + .5)
                cv.set(*w, "air" if w[1] > 62 else "water[level=0]")
        box = tpl_box(t, (p[0], 90, p[2]), None, ro, (0, 0, 0))
        pieces.append(TPiece("orp", "minecraft:" + name, (p[0], 90, p[2]), box, {"Rot": tag.String(ROTS[ro]), "Integrity": tag.Float(integ),
                                                                                  "BiomeType": tag.String(temp.upper()), "IsLarge": tag.Byte(int(lg))}))
    return finish(cv, sid, cx, cz, pieces)

# ------------------------------------------------------------------ buried treasure
def buried_treasure(cv, seed, cx, cz):
    x, z = cx * 16 + 9, cz * 16 + 9
    y = cv.top(x, z, "floor") + 1
    dr = deco_random(seed, cx, cz)
    while y > -63:
        cur = cv.get(x, y, z); below = cv.get(x, y - 1, z)
        if below.split("[")[0] in ("sandstone", "stone", "andesite", "granite", "diorite"):
            soft = "sand" if is_air(cur) or cur.split("[")[0] in ("water", "lava") else cur
            for d in ((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1)):
                q = (x + d[0], y + d[1], z + d[2])
                s = cv.get(*q)
                if not (is_air(s) or s.split("[")[0] in ("water", "lava")):
                    continue
                b2 = cv.get(q[0], q[1] - 1, q[2])
                if (is_air(b2) or b2.split("[")[0] in ("water", "lava")) and d != (0, 1, 0):
                    cv.set(*q, below)
                else:
                    cv.set(*q, soft)
            cv.set(x, y, z, "chest[facing=north,type=single,waterlogged=false]")
            cv.set_be(x, y, z, "chest", {"LootTable": tag.String("minecraft:chests/buried_treasure"), "LootTableSeed": tag.Long(dr.next_long())})
            p = TPiece("btp", "", (x, y, z), BB(x, y, z, x, y, z), {})
            n = p.nbt(); [n.pop(k) for k in ("TPX", "TPY", "TPZ", "Template")]; n["O"] = tag.Int(-1)
            cv.add_start("minecraft:buried_treasure", cx, cz, [n], p.box)
            return p.box
        y -= 1
    return None
