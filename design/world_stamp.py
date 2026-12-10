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
    n = b.split("[")[0]; return A.RENAMES.get(n, n) + b[len(n):]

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

def hollowmere(W):
    import ancient_model as AM, ancient_city_model as AC
    AC.build()
    w = AM.w; m = L.SPEC["maze"]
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
    if "hollowmere" in want: hollowmere(W)
    t0 = time.time(); W.save(); print(f"saved {time.time() - t0:.0f}s")
    bad = verify(world)
    print("STAMP CHECK", "OK" if bad == 0 else f"FAILED ({bad} mismatches)")
