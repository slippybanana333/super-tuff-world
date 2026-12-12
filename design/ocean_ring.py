"""Put the island back: everything the layout map (design/layout.json, the map the user approved) calls sea becomes real
ocean in the vanilla world - the layout's stepped sea floor (shelf by the coast, ~14-block steps down to y ~ -8),
water up to sea level, gravel/sand/clay bottom with seagrass and kelp, ocean / deep_ocean / warm_ocean biomes, and a
sandy beach where the vanilla land meets the sea (land within ~COAST blocks of the sea is eased down to y 64).
Vanilla structures and mobs in the new sea are removed (vanilla_stamp.clean_chunk / clean_entities).

Used by vanilla_stamp.py (step "ocean", after the maze/city terrain pass, before the city stamp)."""
import time, numpy as np
import layout as L

SEA_TOP = 62                    # top water block (vanilla sea level 63)
COAST = 120                     # blocks of land, measured from the sea, eased down to a beach
PAD = COAST + 8

def _box(a, r):
    """mean over a (2r+1)^2 box, edges clamped (cumulative sums, any size)"""
    a = np.pad(a.astype(np.float32), r, mode="edge")
    c = np.cumsum(np.cumsum(a, 0), 1); c = np.pad(c, ((1, 0), (1, 0)))
    k = 2 * r + 1
    return (c[k:, k:] - c[:-k, k:] - c[k:, :-k] + c[:-k, :-k]) / (k * k)

class OceanZone:
    pass

def ocean_zone(xlim, zlim=(-10000, 10000)):
    """target floor H, weight w, ocean mask oc, biome name index on [z, x] for the stripe (+PAD), or None if no sea"""
    t0 = time.time()
    x0, x1 = max(-10000, xlim[0] - PAD), min(10000, xlim[1] + PAD)
    z0, z1 = zlim
    OCB = {L.BI[n]: n for n in L.OCEANS}
    H = np.zeros((z1 - z0, x1 - x0), np.int16); oc = np.zeros(H.shape, bool); bi = np.zeros(H.shape, np.uint8)
    for a in range(z0, z1, 500):
        b = min(z1, a + 500)
        hh, bb = L.fine(np.arange(x0, x1) + 0.5, np.arange(a, b) + 0.5)          # [x, z]
        hh, bb = hh.T, bb.T
        o = np.isin(bb, list(OCB))
        H[a - z0:b - z0] = np.floor(np.minimum(hh, SEA_TOP - 2)).astype(np.int16)
        oc[a - z0:b - z0] = o
        bi[a - z0:b - z0] = np.select([bb == k for k in OCB], [i + 1 for i in range(len(OCB))], 0)
    if not oc.any():
        print(f"ocean zone: no sea in x {xlim}", flush=True); return None
    names = [None] + list(OCB.values())
    # deep_ocean where the layout floor is deep (like the layout's biome rule)
    deep = oc & (H < 36) & (bi == names.index("ocean"))
    bi[deep] = names.index("deep_ocean")
    # coast: share of sea within COAST blocks -> land eases down to a beach (weight 1 at the waterline)
    f = _box(oc, COAST // 2)
    t = np.clip(f * 2.0, 0, 1)
    w = np.where(oc, 1.0, t * t * (3 - 2 * t)).astype(np.float32)
    H = np.where(oc, H, L.SEA + 1).astype(np.int16)
    z = OceanZone(); z.name = "ocean"; z.x0, z.z0, z.x1, z.z1 = x0, z0, x1, z1
    z.H, z.w, z.oc, z.bi, z.names = H, w, oc, bi, names
    z.floor = np.zeros(H.shape, bool)
    print(f"ocean zone x {x0}..{x1}: {int(oc.sum())} sea columns, {int(((w > 0) & ~oc).sum())} coast columns, "
          f"{time.time() - t0:.0f}s", flush=True)
    return z

def _hash(X, Z, s):
    n = (X.astype(np.int64) * 73856093 ^ Z.astype(np.int64) * 19349663 ^ s * 83492791) & 0xffffffff
    n = ((n ^ (n >> 13)) * 1274126177) & 0xffffffff
    return ((n ^ (n >> 16)) & 0xffff) / 65536.0

def ocean_chunk(c, cx, cz, oz, VS, stats):
    """reshape one chunk; VS = the vanilla_stamp module (chunk helpers). -> changed?"""
    xs = cx * 16 - oz.x0; zs = cz * 16 - oz.z0
    if xs < 0 or zs < 0 or xs + 16 > oz.x1 - oz.x0 or zs + 16 > oz.z1 - oz.z0:
        return False
    w = oz.w[zs:zs + 16, xs:xs + 16]
    if not (w > 0.002).any():
        return False
    Ht = oz.H[zs:zs + 16, xs:xs + 16].astype(np.int32); oc = oz.oc[zs:zs + 16, xs:xs + 16]; bi = oz.bi[zs:zs + 16, xs:xs + 16]
    X, Z = np.meshgrid(np.arange(16) + cx * 16, np.arange(16) + cz * 16, indexing="xy")
    A = VS.A
    A.modernize_chunk(c)
    pal, look, arr = VS.chunk_arrays(c)
    def pid(s):
        if s not in look: look[s] = len(pal); pal.append(s)
        return look[s]
    base = [p.split("[")[0] for p in pal]
    isg = np.array([VS.is_ground(b) for b in base])
    g = isg[arr]
    yy = np.arange(384)[:, None, None] - 64
    hv = np.where(g.any(0), 319 - np.argmax(g[::-1], 0), -64)
    hf = np.round(hv + w * (Ht - hv)).astype(np.int32)
    hf = np.where(oc, Ht, hf); hf = np.clip(hf, -58, 318)
    # columns that already are vanilla sea (water at sea level over a sea floor) keep vanilla's floor, shipwrecks, ruins
    base_w = np.array([b in ("water", "bubble_column") for b in base])
    vsea = oc & base_w[arr[SEA_TOP + 64]] & (hv <= SEA_TOP - 4)
    w = np.where(vsea, 0.0, w); oc = oc & ~vsea
    if not (w > 0.002).any():
        return False
    get = lambda y: arr[np.clip(y + 64, 0, 383), np.arange(16)[:, None], np.arange(16)[None, :]]
    stone = pid("stone")
    vt, vs = get(hv), get(hv - 2)
    vt = np.where(isg[vt], vt, stone); vs = np.where(isg[vs], vs, stone)
    # sea-floor / beach materials
    r1, r2 = _hash(X, Z, 1), _hash(X, Z, 2)
    warm = bi == oz.names.index("warm_ocean")
    fl_top = np.where(warm | (hf >= 52), pid("sand"), np.where(r1 < 0.08, pid("clay"), np.where(r1 < 0.30, pid("sand"), pid("gravel"))))
    beach = ~oc & (hf <= L.SEA + 3)
    top = np.where(oc, fl_top, np.where(beach, pid("sand"), vt))
    sub = np.where(oc, np.where(warm, pid("sand"), pid("gravel")), np.where(beach, pid("sand"), vs))
    sub2 = np.where(oc | beach, pid("sandstone"), vs)
    d = hf[None] - yy
    mat = np.where(d == 0, top[None], np.where(d <= 2, sub[None], np.where(d <= 4, sub2[None], stone)))
    act = (w > 0.002)[None]; full = oc[None]
    lowered = (hf < hv)[None]
    raised = (hf > hv)[None]
    new = arr.copy()
    above = act & (yy > hf[None])
    # above the new ground: sea columns lose everything (trees, land, structures); coast columns lose old ground
    # where it was lowered. Water fills up to sea level wherever the new ground is under it.
    new[above & (full | lowered)] = look["air"]
    wet = above & (yy <= SEA_TOP) & (full | (hf[None] < SEA_TOP))
    new[wet] = pid("water")
    fill = act & raised & (yy > hv[None]) & (yy <= hf[None])
    resurf = act & (yy <= hf[None]) & (d <= 4) & ~fill
    new[fill | resurf] = mat[fill | resurf]
    # seal caves / pockets just under the sea floor so the sea does not drain into them when a block updates
    seal = full & (yy <= hf[None] - 5) & (yy > hf[None] - 12) & ~isg[arr]
    new[seal] = stone
    # seagrass and kelp on the open floor
    dep = SEA_TOP - hf
    grass = oc & (dep >= 3) & (r2 < 0.16)
    kelp = oc & (dep >= 6) & (r2 >= 0.16) & (r2 < 0.20) & ~warm
    gy, gz_, gx = hf[grass] + 1 + 64, *np.nonzero(grass)
    new[gy, gz_, gx] = pid("seagrass")
    if kelp.any():
        kh = np.minimum(dep - 2, 3 + (_hash(X, Z, 3) * 14).astype(np.int32))
        for z_, x_ in zip(*np.nonzero(kelp)):
            y0 = hf[z_, x_] + 1
            for k in range(kh[z_, x_]):
                new[y0 + k + 64, z_, x_] = pid("kelp_plant")
            new[y0 + kh[z_, x_] + 64, z_, x_] = pid("kelp[age=%d]" % (int(_hash(np.array(x_), np.array(z_), 4) * 24)))
    ch = new != arr
    if not ch.any():
        return False
    secs = sorted(set((np.nonzero(ch.any((1, 2)))[0] // 16 - 4).tolist()))
    VS.write_arrays(c, pal, new, secs)
    keep = []
    for be in c.get("block_entities", []):
        bx, by, bz = int(be["x"]) - cx * 16, int(be["y"]), int(be["z"]) - cz * 16
        if 0 <= bx < 16 and 0 <= bz < 16 and -64 <= by < 320 and ch[by + 64, bz, bx]: continue
        keep.append(be)
    c["block_entities"] = VS.tag.List[VS.tag.Compound](keep)
    # biomes: sea cells -> their ocean biome (whole column from y -16 up), coast cells with weight >= .5 -> beach
    cw = w.reshape(4, 4, 4, 4).mean((1, 3)); co = oc.reshape(4, 4, 4, 4).mean((1, 3)) >= 0.5
    cb = bi.reshape(4, 4, 4, 4)[:, 1, :, 1]
    for s in c["sections"]:
        sy = int(s["Y"])
        if sy < -1 or sy > 19: continue
        bp, bix = VS.biome_cells(s); bix = bix.reshape(4, 4, 4)
        for zz in range(4):
            for xx in range(4):
                if co[zz, xx] and cb[zz, xx]:
                    n = oz.names[cb[zz, xx]]
                elif cw[zz, xx] >= 0.5 and sy >= 3:
                    n = "beach"
                else:
                    continue
                if n not in bp: bp.append(n)
                bix[:, zz, xx] = bp.index(n)
        VS.set_biome_cells(s, bp, bix.reshape(-1))
    # heightmaps are stale now: drop them, the game recomputes them when the chunk loads
    if "Heightmaps" in c: c["Heightmaps"] = VS.tag.Compound({})
    stats["chunks"] += 1; stats["cells"] += int(ch.sum())
    return True

SEA_NATIVE = ("ocean", "shipwreck", "buried_treasure", "monument")

def clean_keep_sea(c, oz, VS, stats):
    """drop land structures the new sea cuts through; sea structures (shipwrecks, ocean ruins, ...) stay"""
    s = c.get("structures")
    if s is None or "starts" not in s: return False
    keep = {k: v for k, v in s["starts"].items() if any(n in str(v.get("id", "")) for n in SEA_NATIVE)}
    for k in keep: del s["starts"][k]
    hit = VS.clean_chunk(c, [oz], stats)
    for k, v in keep.items(): s["starts"][k] = v
    return hit

def pass_ocean(W, oz, xlim, VS):
    stats = dict(chunks=0, cells=0, starts=0, ents=0, names={})
    t0 = time.time()
    for rx in range(xlim[0] >> 9, ((xlim[1] - 1) >> 9) + 1):
        if not W.owns(rx * 32): continue
        for rz in range(oz.z0 >> 9, ((oz.z1 - 1) >> 9) + 1):
            # skip regions with no sea / coast at all (sampled every 16 blocks)
            xa, za = max(rx * 512, oz.x0) - oz.x0, max(rz * 512, oz.z0) - oz.z0
            sub = oz.w[za:za + 512:16, xa:xa + 512:16]
            if sub.size == 0 or not (sub > 0.002).any(): continue
            reg = W.region(rx, rz); ereg = W.region(rx, rz, "entities")
            for lx in range(32):
                for lz in range(32):
                    cx, cz = rx * 32 + lx, rz * 32 + lz
                    c = reg.get(lx, lz)
                    if c is None: continue
                    a = ocean_chunk(c, cx, cz, oz, VS, stats)
                    b = clean_keep_sea(c, oz, VS, stats)
                    if a or b: reg.put(lx, lz, c)
                    ec = ereg.get(lx, lz)
                    if VS.clean_entities(ec, [oz], stats): ereg.put(lx, lz, ec)
            W.flush()
            print(f"  ocean region {rx},{rz}: {stats['chunks']} chunks so far, {time.time() - t0:.0f}s", flush=True)
    print(f"ocean pass: {stats}", flush=True)
    return stats
