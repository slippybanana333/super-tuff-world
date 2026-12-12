"""Stamp the builds into the WorldPainter-exported world (region files edited in place).
python3 world_stamp.py <world_dir> [city] [hollowmere]
 - Canyon Cliff City (lib/mesa-town v2 pipeline + layout.flatten_wild): the full 600 x 600 box, local y 0 = world y ground_y.
 - Hollowmere (ancient_city_model, under the Red Spire maze centre): only real content is written - buildings, the tower,
   the cavern / sinkhole air (which also clears WorldPainter's sea-level water out of the shaft); the model's stand-in
   rock is skipped so WorldPainter's natural stone + ores stay. Cavern sections get the deep_dark biome (no mob spawns).
"""
import os, sys, time, json, numpy as np
HERE = os.path.dirname(os.path.realpath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, "..", "lib"), os.path.join(HERE, "..", "lib", "mesa-town"), os.path.join(HERE, "..", "lib", "mesa-town", "v2")]
import anvil as A
from nbtlib import tag
import layout as L

def ent_nbt(i, x, y, z, d, dx, dy, dz):
    d = dict(d)
    if isinstance(d.get("block_pos"), tuple):
        bx, by, bz = d["block_pos"]; d["block_pos"] = tag.IntArray([bx + dx, by + dy, bz + dz])
    c = {"id": tag.String(i if ":" in i else "minecraft:" + i),
         "Pos": tag.List[tag.Double]([x + dx, y + dy, z + dz]), "Rotation": tag.List[tag.Float]([0.0, 0.0]),
         "Motion": tag.List[tag.Double]([0.0, 0.0, 0.0]), "PersistenceRequired": tag.Byte(1)}
    for k, v in d.items():
        c[k] = A.to_nbt(v)
    return tag.Compound(c)

CHECKS = []      # (label, mc.World, dx, dy, dz, mask) for the read-back check after saving

def norm(b):
    b = (b or "air").replace("minecraft:", "")
    n = b.split("[")[0]; p = b[len(n):]
    if p:                                       # property order does not matter
        p = "[" + ",".join(sorted(p.strip("[]").split(","))) + "]"
    return A.RENAMES.get(n, n) + p

def verify(folder, n=4000, seed=1):
    """reopen the saved regions and compare random stamped cells with the models"""
    rng = np.random.default_rng(seed); R = A.AnvilWorld(folder); bad = 0
    for label, w, dx, dy, dz, mask in CHECKS:
        idx = np.argwhere(mask) if mask is not None else None
        miss = 0
        for _ in range(n):
            if idx is not None:
                x, yi, z = idx[rng.integers(len(idx))]
            else:
                x, yi, z = rng.integers(w.W), rng.integers(w.H), rng.integers(w.L)
            want = norm(w.pal[w.v[x, yi, z]]); got = norm(R.get_block(int(x) + dx, int(yi) + w.ymin + dy, int(z) + dz))
            if want != got:
                miss += 1
                if miss <= 5: print(f"  {label} mismatch at {(int(x) + dx, int(yi) + w.ymin + dy, int(z) + dz)}: want {want} got {got}")
        print(f"verify {label}: {n - miss}/{n} cells match", flush=True); bad += miss
    return bad

def stamp_world(W, w, dx, dz, dy=0, mask=None, biome=None, biome_ybox=None, label=""):
    """mc.World w -> world, block (x, y, z) of w goes to (x + dx, y + dy, z + dz)"""
    t0 = time.time(); CHECKS.append((label, w, dx, dy, dz, mask))
    bes = {(x + dx, y + dy, z + dz): v for (x, y, z), v in w.be.items()}
    if mask is not None:
        bes = {k: v for k, v in bes.items() if mask[k[0] - dx, k[1] - dy - w.ymin, k[2] - dz]}
    W.stamp(w.v, w.pal, dx, w.ymin + dy, dz, mask=mask, block_entities=bes, biome=biome, biome_ybox=biome_ybox)
    n = 0
    for (x, y, z, i, d) in w.ents:
        if mask is None or mask[int(x), int(y) - w.ymin, int(z)]:
            W.add_entity(ent_nbt(i, x, y, z, d, dx, dy, dz), x + dx, z + dz); n += 1
    print(f"{label}: stamped {w.v.shape} at ({dx}, {w.ymin + dy}, {dz}), {len(bes)} block entities, {n} entities, {time.time() - t0:.0f}s", flush=True)

def city(W):
    t = L.SPEC["towns"][0]
    import pipeline
    c, info, reach = pipeline.build_all()
    L.flatten_wild(c, info)
    x0, z0 = t["x"] - t["size"] // 2, t["z"] - t["size"] // 2
    stamp_world(W, c.w, x0, z0, dy=t["ground_y"], label="Canyon Cliff City")

PLAIN = {"red_sand", "red_sandstone", "sandstone", "smooth_red_sandstone", "cut_red_sandstone", "air", "dead_bush", "cactus",
         "short_dry_grass", "tall_dry_grass", "terracotta", "orange_terracotta", "stone", "dirt"}
SURF_SOIL = {"grass_block", "dirt", "coarse_dirt", "podzol", "sand", "terracotta", "orange_terracotta", "red_terracotta",
             "yellow_terracotta", "white_terracotta", "brown_terracotta", "light_gray_terracotta", "red_sand", "gravel"}

def _vn(X, Z, sc, seed):
    """Smooth value noise on numpy grids (blobby patches)."""
    fx, fz = X / sc, Z / sc; ix, iz = np.floor(fx), np.floor(fz); tx, tz = fx - ix, fz - iz
    tx, tz = tx * tx * (3 - 2 * tx), tz * tz * (3 - 2 * tz)
    def v(a, b):
        n = (a.astype(np.int64) * 374761393 + b.astype(np.int64) * 668265263 + seed * 1274126177) & 0xffffffff
        n = ((n ^ (n >> 13)) * 1274126177) & 0xffffffff
        return ((n ^ (n >> 16)) & 0xffff) / 65536.0
    return (v(ix, iz) * (1 - tx) + v(ix + 1, iz) * tx) * (1 - tz) + (v(ix, iz + 1) * (1 - tx) + v(ix + 1, iz + 1) * tx) * tz

def fade_city_sand(W, backup):
    """User: the city's red sand should fade into the mesa, not stop at a hard square. Inside the city box, past the
    built-up area, plain sand columns are swapped back to the original WorldPainter terrain in growing blobs; outside
    the box, red sand spills onto the terrain in shrinking blobs. Roads, the smugglers' knoll and anything built stay."""
    t = L.SPEC["towns"][0]; cx, cz, half = t["x"], t["z"], t["size"] // 2
    B = A.AnvilWorld(backup)
    R_IN, OUT = 262, 112                         # built-up radius; how far the sand spills past the box
    knoll = (cx - half + 406, cz - half + 574)
    y0, y1 = 56, 96
    nsw = nsand = 0
    for ccx in range((cx - half - OUT) >> 4, ((cx + half + OUT) >> 4) + 1):
        for ccz in range((cz - half - OUT) >> 4, ((cz + half + OUT) >> 4) + 1):
            X, Z = np.meshgrid(np.arange(16) + ccx * 16, np.arange(16) + ccz * 16, indexing="xy")      # [z, x]
            r = np.hypot(X - cx, Z - cz)
            inside = (np.abs(X - cx) < half) & (np.abs(Z - cz) < half)
            e_in = half - np.maximum(np.abs(X - cx), np.abs(Z - cz))                 # >0 inside the box
            if (r < R_IN).all():
                continue
            n = 0.65 * _vn(X, Z, 14.0, 7) + 0.35 * _vn(X, Z, 4.0, 8)
            # chance that a column is city sand: ~0 at 110 past the box edge, 1 at 40 inside it
            u = np.clip((e_in + 110) / 150.0, 0, 1); u = u * u * (3 - 2 * u)
            p = np.where(r < R_IN, 1.5, 0.05 + 0.95 * u)
            sand = n < p
            sand |= np.hypot(X - knoll[0], Z - knoll[1]) < 45
            c = W.chunk(ccx, ccz, create=False); b = B.chunk(ccx, ccz, create=False)
            if c is None or b is None:
                continue
            secs = {int(s_["Y"]): s_ for s_ in c["sections"]}; bsecs = {int(s_["Y"]): s_ for s_ in b["sections"]}
            ys = range(y0 >> 4, (y1 >> 4) + 1)
            col = {}; bcol = {}
            for sy in ys:
                if sy in secs: col[sy] = list(A.section_blocks(secs[sy]))
                if sy in bsecs: bcol[sy] = list(A.section_blocks(bsecs[sy]))
            def get(cc, x, y, z):
                sy = y >> 4
                if sy not in cc: return "minecraft:air"
                pal, idx = cc[sy]; return pal[idx[((y & 15) * 16 + z) * 16 + x]]
            def put(cc, x, y, z, st):
                sy = y >> 4
                if sy not in cc: return
                pal, idx = cc[sy]
                if st not in pal: pal.append(st)
                idx[((y & 15) * 16 + z) * 16 + x] = pal.index(st)
            bn = lambda st: st.split("[")[0].replace("minecraft:", "")
            changed = False
            for lz in range(16):
                for lx in range(16):
                    if inside[lz, lx] and not sand[lz, lx] and r[lz, lx] >= R_IN:
                        colw = [bn(get(col, lx, y, lz)) for y in range(68, y1 + 1)]   # surface layer and above
                        if all(k in PLAIN for k in colw):                      # plain city sand: give back the mesa
                            for y in range(y0, y1 + 1):
                                put(col, lx, y, lz, get(bcol, lx, y, lz))
                            nsw += 1; changed = True
                    elif not inside[lz, lx] and sand[lz, lx]:
                        for y in range(y1, y0 - 1, -1):                       # top solid of the WP terrain
                            k = bn(get(col, lx, y, lz))
                            if k in ("air", "short_grass", "tall_grass", "fern", "large_fern", "dandelion", "poppy",
                                     "dead_bush", "short_dry_grass", "tall_dry_grass", "bush", "snow"): continue
                            if k in SURF_SOIL:
                                put(col, lx, y, lz, "minecraft:red_sand"); put(col, lx, y - 1, lz, "minecraft:red_sand")
                                for ya in range(y + 1, min(y + 3, y1 + 1)):        # plants can't sit on sand
                                    if bn(get(col, lx, ya, lz)) in ("short_grass", "tall_grass", "fern", "large_fern",
                                                                     "dandelion", "poppy", "bush", "snow"):
                                        put(col, lx, ya, lz, "minecraft:air")
                                nsand += 1; changed = True
                            break
            if changed:
                for sy, (pal, idx) in col.items():
                    A.set_section_blocks(secs[sy], pal, np.asarray(idx))
                    for k_ in ("SkyLight", "BlockLight"):
                        if k_ in secs[sy]: del secs[sy][k_]
                W.region(ccx >> 5, ccz >> 5).put(ccx & 31, ccz & 31, c)
    print(f"sand fade: {nsw} city columns returned to mesa, {nsand} mesa columns sanded", flush=True)

def hollowmere(W):
    import ancient_model as AM, ancient_city_model as AC
    AC.build()
    w = AM.w; m = L.SPEC["maze"]
    import connect; connect.fix(w)              # panes/fences/walls connected (a stamp gets no block updates)
    plain = {w.id(n) for n in ["bedrock", "deepslate", "tuff", "red_sand", "terracotta", "orange_terracotta", "yellow_terracotta",
                               "white_terracotta", "red_terracotta", "brown_terracotta", "light_gray_terracotta", "smooth_basalt"]}
    isplain = np.zeros(len(w.pal), bool); isplain[list(plain)] = True
    air = isplain.copy(); air[:] = False; air[w.id("air")] = True
    X, Z = np.meshgrid(np.arange(w.W) - AM.C, np.arange(w.L) - AM.C, indexing="ij")
    R = np.hypot(X, Z)
    Y = np.arange(w.ymin, w.ymin + w.H)[None, :, None]
    shaft = (R < AM.RIM + 3)[:, None, :]
    v = w.v
    mask = ~isplain[v] & ~air[v]                                   # real content
    mask |= air[v] & (Y <= AM.SURF)                                # cavern, tunnels, shaft below the surface
    mask |= air[v] & shaft                                         # the open shaft all the way up (clears water)
    mask &= (Y > w.ymin)                                           # never touch the bedrock floor layer
    print("hollowmere mask cells", int(mask.sum()), flush=True)
    # WorldPainter leaves small sealed water pockets in the rock; the cavern and shaft would open them. Seal them as stone
    # first (before the stamp, so Hollowmere's own water - the lift columns - is untouched).
    rr = AM.C + 40; mx, mz = m["x"], m["z"]
    n = W.replace_blocks((mx - rr) >> 4, (mz - rr) >> 4, (mx + rr) >> 4, (mz + rr) >> 4, -64, 120, {"water", "lava"}, "minecraft:stone",
                         keep=lambda X, Z: np.hypot(X - mx, Z - mz) <= rr)
    print(f"sealed {n} water/lava pocket blocks around the sinkhole", flush=True)
    stamp_world(W, w, m["x"] - AM.C, m["z"] - AM.C, mask=mask, biome="minecraft:deep_dark", biome_ybox=(-64, 0), label="Hollowmere")

if __name__ == "__main__":
    world = sys.argv[1]; want = sys.argv[2:] or ["city", "hollowmere"]
    L.build()
    W = A.AnvilWorld(world)
    if "city" in want: city(W)
    bk = os.path.join(os.path.dirname(os.path.abspath(world)), "world_unstamped_backup")
    if "city" in want and os.path.isdir(bk): fade_city_sand(W, bk)
    if "hollowmere" in want: hollowmere(W)
    t0 = time.time(); W.save(); print(f"saved {time.time() - t0:.0f}s")
    bad = verify(world)
    print("STAMP CHECK", "OK" if bad == 0 else f"FAILED ({bad} mismatches)")
