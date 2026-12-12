"""Put the island back: everything the layout map (design/layout.json, the map the user approved) calls sea becomes real
ocean in the vanilla world - the layout's stepped sea floor (shelf by the coast, ~14-block steps down to y ~ -8),
water up to sea level, and a sandy beach where the vanilla land meets the sea (land within ~COAST blocks of the sea is
eased down to y 64).

Like a vanilla ocean:
- biome variants from the seed's own climate (design/data/ocean_temp.png, made by tools/ocean_temp.c with cubiomes):
  frozen / cold / ocean / lukewarm / warm and their deep versions, so they match the land and vanilla seas next to them
  and the game spawns the right mobs (cod, salmon, tropical fish, pufferfish, squid, glow squid, dolphins, drowned...).
- floor plants: seagrass + tall seagrass, kelp forests (cold / normal / lukewarm), coral reefs with coral fans, wall fans
  and sea pickles (warm), surface ice + icebergs of packed / blue ice with snow (frozen), magma vents with bubble columns.
- ocean structures on the game's own placement grids for the seed: ocean monuments (+ elder guardians), ocean ruins
  (cold / warm), shipwrecks, buried treasure on the new beaches (design/vstruct builders).
- animals that only appear when chunks generate: turtles on the beaches, polar bears on icebergs.
Vanilla structures and land mobs in the new sea are removed (vanilla_stamp.clean_chunk / clean_entities); sea mobs stay.
Vanilla seas inside the layout sea get the same floor; their ocean structures come back on the game's grid positions.

Used by vanilla_stamp.py (step "ocean", after the maze/city terrain pass, before the city stamp)."""
import os, sys, time, math, numpy as np
import layout as L

HERE = os.path.dirname(os.path.abspath(__file__))
SEA_TOP = 62                    # top water block (vanilla sea level 63)
COAST = 120                     # blocks of land, measured from the sea, eased down to a beach
PAD = COAST + 8
WORLD_SEED = -5411648336924710390   # tools/vanilla/stripe.sh level-seed (structure grids)

# ocean biomes: index 0 = none; temperature class 0..4 (frozen, cold, normal, lukewarm, warm) x deep
NAMES = [None, "frozen_ocean", "deep_frozen_ocean", "cold_ocean", "deep_cold_ocean", "ocean", "deep_ocean",
         "lukewarm_ocean", "deep_lukewarm_ocean", "warm_ocean"]
TEMP_OF = np.array([-1, 0, 0, 1, 1, 2, 2, 3, 3, 4], np.int8)
DEEP_OF = np.array([0, 0, 1, 0, 1, 0, 1, 0, 1, 0], bool)
DEEP_Y = 36                     # layout floor below this -> deep variant
CORALS = ("tube", "brain", "bubble", "fire", "horn")
AQUATIC = {"cod", "salmon", "tropical_fish", "pufferfish", "squid", "glow_squid", "dolphin", "turtle", "drowned",
           "guardian", "elder_guardian", "axolotl", "nautilus", "zombie_nautilus"}

_TEMP = None
def temp_class():
    """vanilla climate temperature class per 16x16 cell, [z, x] from -10000"""
    global _TEMP
    if _TEMP is None:
        from PIL import Image
        _TEMP = np.asarray(Image.open(os.path.join(HERE, "data", "ocean_temp.png")), np.int8)
    return _TEMP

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
    OCB = [L.BI[n] for n in L.OCEANS]
    TC = temp_class()
    H = np.zeros((z1 - z0, x1 - x0), np.int16); oc = np.zeros(H.shape, bool); bi = np.zeros(H.shape, np.uint8)
    xi = np.clip((np.arange(x0, x1) + 10000) // 16, 0, TC.shape[1] - 1)
    for a in range(z0, z1, 500):
        b = min(z1, a + 500)
        hh, bb = L.fine(np.arange(x0, x1) + 0.5, np.arange(a, b) + 0.5)          # [x, z]
        hh, bb = hh.T, bb.T
        o = np.isin(bb, OCB)
        hb = np.floor(np.minimum(hh, SEA_TOP - 2)).astype(np.int16)
        H[a - z0:b - z0] = hb
        oc[a - z0:b - z0] = o
        zi = np.clip((np.arange(a, b) + 10000) // 16, 0, TC.shape[0] - 1)
        T = TC[zi][:, xi].astype(np.int16)
        T = np.where(bb == L.BI["warm_ocean"], 4, T)                              # the layout's own warm sea stays warm
        idx = np.where(T == 4, 9, 1 + 2 * T + (hb < DEEP_Y))
        bi[a - z0:b - z0] = np.where(o, idx, 0)
    if not oc.any():
        print(f"ocean zone: no sea in x {xlim}", flush=True); return None
    names = NAMES
    # coast: share of sea within COAST blocks -> land eases down to a beach (weight 1 at the waterline)
    f = _box(oc, COAST // 2)
    t = np.clip(f * 2.0, 0, 1)
    w = np.where(oc, 1.0, t * t * (3 - 2 * t)).astype(np.float32)
    H = np.where(oc, H, L.SEA + 1).astype(np.int16)
    z = OceanZone(); z.name = "ocean"; z.x0, z.z0, z.x1, z.z1 = x0, z0, x1, z1
    z.H, z.w, z.oc, z.bi, z.names = H, w, oc, bi, names
    z.floor = np.zeros(H.shape, bool)
    z.new = np.zeros(H.shape, bool)             # columns this pass turned into sea (structures go only there)
    z.beach = np.zeros(H.shape, bool)           # new beach columns (buried treasure, turtles)
    print(f"ocean zone x {x0}..{x1}: {int(oc.sum())} sea columns, {int(((w > 0) & ~oc).sum())} coast columns, "
          f"{time.time() - t0:.0f}s", flush=True)
    return z

def _hash(X, Z, s):
    n = (X.astype(np.int64) * 73856093 ^ Z.astype(np.int64) * 19349663 ^ s * 83492791) & 0xffffffff
    n = ((n ^ (n >> 13)) * 1274126177) & 0xffffffff
    return ((n ^ (n >> 16)) & 0xffff) / 65536.0

def _h3(X, Y, Z, s):
    return _hash(X * 7919 + Y * 104729, Z + Y * 31, s)

def mob(VS, mid, x, y, z, extra=None):
    T = VS.tag
    n = {"id": T.String("minecraft:" + mid), "Pos": T.List[T.Double]([T.Double(x), T.Double(y), T.Double(z)]),
         "Rotation": T.List[T.Float]([T.Float(float((x * 37 + z * 11) % 360)), T.Float(0.0)]),
         "Motion": T.List[T.Double]([T.Double(0.0)] * 3), "OnGround": T.Byte(1)}
    for k, v in (extra or {}).items():
        n[k] = v
    return T.Compound(n)

FACING = {(1, 0): "east", (-1, 0): "west", (0, 1): "south", (0, -1): "north"}

def icebergs(new, pid, X, Z, hf, oc, cx, cz, oz, VS, stats):
    """frozen seas: icebergs of packed ice with blue ice veins and a snow cap, polar bears on some. -> mask of berg columns"""
    berg = np.zeros(hf.shape, bool)
    G = 80; x0, z0 = cx * 16, cz * 16
    for i in range((x0 - 24) // G, (x0 + 16 + 24) // G + 1):
        for j in range((z0 - 24) // G, (z0 + 16 + 24) // G + 1):
            I, J = np.array(i), np.array(j)
            if _hash(I, J, 51) > 0.55: continue
            ccx = int(i * G + 12 + _hash(I, J, 52) * (G - 24)); ccz = int(j * G + 12 + _hash(I, J, 53) * (G - 24))
            ix, iz = ccx - oz.x0, ccz - oz.z0
            if not (0 <= ix < oz.x1 - oz.x0 and 0 <= iz < oz.z1 - oz.z0): continue
            if not oz.oc[iz, ix] or TEMP_OF[oz.bi[iz, ix]] != 0 or SEA_TOP - oz.H[iz, ix] < 10: continue
            r = 5 + _hash(I, J, 54) * 10
            hu = min(r * 1.3, 22) * (0.5 + 0.5 * _hash(I, J, 55)); hd = r * 1.1
            q = np.hypot(X - ccx, Z - ccz) / (r * (0.75 + 0.5 * VS._vn(X, Z, 5, 61 + i * 7 + j)))
            ins = (q < 1) & oc
            if not ins.any(): continue
            sh = 1 - q * q
            top = SEA_TOP + np.round(hu * np.clip(sh, 0, 1) ** 1.3).astype(np.int32)
            bot = np.maximum(hf + 1, SEA_TOP - np.round(hd * np.sqrt(np.clip(sh, 0, 1))).astype(np.int32))
            pk, bl, sn = pid("packed_ice"), pid("blue_ice"), pid("snow_block")
            for z_, x_ in zip(*np.nonzero(ins)):
                t_, b_ = int(top[z_, x_]), int(bot[z_, x_])
                ys = np.arange(b_, t_ + 1)
                h = _h3(np.full(ys.shape, X[z_, x_]), ys, np.full(ys.shape, Z[z_, x_]), 57)
                band = ((ys + int(_hash(I, J, 58) * 9)) % 9 == 0) & (sh[z_, x_] > 0.4)
                col = np.where((h < 0.035) | (band & (h < 0.6)), bl, pk)
                if t_ > SEA_TOP and sh[z_, x_] > 0.12:
                    col[-1] = sn
                    if t_ - 1 > SEA_TOP and sh[z_, x_] > 0.5: col[-2] = sn
                new[ys + 64, z_, x_] = col
                berg[z_, x_] = True
            if x0 <= ccx < x0 + 16 and z0 <= ccz < z0 + 16 and berg[ccz - z0, ccx - x0] and _hash(I, J, 59) < 0.45:
                ty = int(top[ccz - z0, ccx - x0]) + 1
                if ty > SEA_TOP + 1:
                    stats.setdefault("new_ents", []).append(mob(VS, "polar_bear", ccx + .5, ty, ccz + .5))
                    stats["polar_bears"] = stats.get("polar_bears", 0) + 1
            stats["icebergs"] = stats.get("icebergs", 0) + 1
    return berg

def decorate(new, pid, X, Z, hf, oc, T, cx, cz, oz, VS, stats):
    """vanilla-like ocean floor life on the new sea columns (new[y+64, z, x])"""
    if not oc.any(): return
    dep = SEA_TOP - hf
    r = [_hash(X, Z, 200 + k) for k in range(12)]
    used = ~oc | (dep < 2)                                   # columns already taken (or not ours)
    # frozen: icebergs, surface ice
    if (oc & (T == 0)).any():
        berg = icebergs(new, pid, X, Z, hf, oc & (T == 0), cx, cz, oz, VS, stats)
        used |= berg
        ice = oc & (T == 0) & ~berg & (VS._vn(X, Z, 14, 71) > 0.56)
        new[SEA_TOP + 64, ice] = pid("ice")
    # magma vents with (downward) bubble columns
    vent = ~used & (T >= 1) & (T <= 3) & (dep >= 18) & (r[0] < 0.0015)
    for z_, x_ in zip(*np.nonzero(vent)):
        h = int(hf[z_, x_])
        new[h + 64, z_, x_] = pid("magma_block")
        new[h + 65:SEA_TOP + 65, z_, x_] = pid("bubble_column[drag=true]")
    used |= vent
    # warm: coral reefs (mounds + stalks of coral blocks, coral, fans, wall fans, sea pickles)
    wm = ~used & (T == 4) & (dep >= 5)
    if wm.any():
        rn = VS._vn(X, Z, 22, 81)
        e = np.clip((rn - 0.48) / 0.2, 0, 1)
        reef = wm & (rn > 0.48)
        rh = np.floor(e * 3.5 * (0.4 + 0.6 * r[1])).astype(np.int32)
        rh += np.where(r[2] < 0.07 * e, 2 + (r[3] * 3).astype(np.int32), 0)
        rh = np.where(reef, np.minimum(rh, dep - 3), 0)
        colr = (VS._vn(X, Z, 7, 91) * 10).astype(np.int32) % 5
        deco = np.where(reef, np.select([r[4] < 0.35, r[4] < 0.62, r[4] < 0.74], [1, 2, 3], 0), 0)
        for z_, x_ in zip(*np.nonzero(reef)):
            h, k, c = int(hf[z_, x_]), int(rh[z_, x_]), CORALS[colr[z_, x_]]
            if k > 0:
                new[h + 65:h + 65 + k, z_, x_] = pid(c + "_coral_block")
            d = deco[z_, x_]
            if d == 1: new[h + k + 65, z_, x_] = pid(c + "_coral[waterlogged=true]")
            elif d == 2: new[h + k + 65, z_, x_] = pid(c + "_coral_fan[waterlogged=true]")
            elif d == 3: new[h + k + 65, z_, x_] = pid("sea_pickle[pickles=%d,waterlogged=true]" % (1 + int(r[5][z_, x_] * 4)))
        # wall fans on the sides of coral blocks (neighbours inside this chunk only)
        topc = hf + rh + (deco > 0)
        for z_, x_ in zip(*np.nonzero(oc & (T == 4) & ~used)):
            for (dx, dz), face in FACING.items():
                nx, nz = x_ - dx, z_ - dz                    # the coral block the fan hangs on
                if not (0 <= nx < 16 and 0 <= nz < 16) or rh[nz, nx] <= 0 or not reef[nz, nx]: continue
                for y in range(int(hf[nz, nx]) + 1, int(hf[nz, nx] + rh[nz, nx]) + 1):
                    if y > topc[z_, x_] and y <= SEA_TOP - 1 and _h3(np.array(X[z_, x_]), np.array(y), np.array(Z[z_, x_]), 95 + dx + 3 * dz) < 0.22:
                        if new[y + 64, z_, x_] == pid("water"):
                            new[y + 64, z_, x_] = pid(f"{CORALS[colr[nz, nx]]}_coral_wall_fan[facing={face},waterlogged=true]")
        used |= reef
        pick = ~used & (T == 4) & (r[6] < 0.025)
        for z_, x_ in zip(*np.nonzero(pick)):
            new[hf[z_, x_] + 65, z_, x_] = pid("sea_pickle[pickles=%d,waterlogged=true]" % (1 + int(r[5][z_, x_] * 4)))
        used |= pick
        stats["reef_cols"] = stats.get("reef_cols", 0) + int(reef.sum())
    # kelp forests (cold / normal / lukewarm)
    kn = VS._vn(X, Z, 30, 101)
    e = np.clip((kn - 0.5) / 0.2, 0, 1)
    dens = (0.02 + 0.28 * e) * np.where(T == 3, 0.6, 1.0)
    kelp = ~used & (T >= 1) & (T <= 3) & (dep >= 4) & (r[7] < dens)
    if kelp.any():
        kh = 1 + np.floor(r[8] * np.minimum(10, dep - 2)).astype(np.int32)
        kh = np.maximum(kh, np.floor((dep - 2) * (0.25 + 0.7 * r[8]) * e).astype(np.int32))
        kh = np.minimum(kh, dep - 2)
        kp = pid("kelp_plant")
        for z_, x_ in zip(*np.nonzero(kelp)):
            y0 = int(hf[z_, x_]) + 1; n = int(kh[z_, x_])
            new[y0 + 64:y0 + 64 + n, z_, x_] = kp
            new[y0 + n + 64, z_, x_] = pid("kelp[age=%d]" % int(r[9][z_, x_] * 25))
        stats["kelp"] = stats.get("kelp", 0) + int(kelp.sum())
    used |= kelp
    # seagrass + tall seagrass everywhere
    gp = np.choose(np.clip(T, 0, 4), [0.07, 0.15, 0.18, 0.25, 0.24])
    grass = ~used & (dep >= 3) & (r[10] < gp)
    tall = grass & (dep >= 4) & (r[11] < 0.35)
    short = grass & ~tall
    new[hf[short] + 65, *np.nonzero(short)] = pid("seagrass")
    new[hf[tall] + 65, *np.nonzero(tall)] = pid("tall_seagrass[half=lower]")
    new[hf[tall] + 66, *np.nonzero(tall)] = pid("tall_seagrass[half=upper]")

def turtles(X, Z, hf, newbeach, cx, cz, VS, stats):
    """turtles only spawn when beach chunks generate: put a few on the new beaches (not snowy ones)"""
    if newbeach.sum() < 6 or _hash(np.array(cx), np.array(cz), 111) > 0.05: return
    TC = temp_class()
    zz, xx = np.nonzero(newbeach)
    ok = TC[(Z[zz, xx] + 10000) // 16, (X[zz, xx] + 10000) // 16] >= 2
    zz, xx = zz[ok], xx[ok]
    if len(zz) < 6: return
    order = np.argsort(_hash(X[zz, xx], Z[zz, xx], 112))
    n = 2 + int(_hash(np.array(cx), np.array(cz), 113) * 4)
    T = VS.tag
    for k in order[:n]:
        x, z, y = int(X[zz[k], xx[k]]), int(Z[zz[k], xx[k]]), int(hf[zz[k], xx[k]]) + 1
        stats.setdefault("new_ents", []).append(mob(VS, "turtle", x + .5, y, z + .5, {
            "home_pos": T.IntArray([x, y, z]), "HomePosX": T.Int(x), "HomePosY": T.Int(y), "HomePosZ": T.Int(z)}))
        stats["turtles"] = stats.get("turtles", 0) + 1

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
    # vanilla seas inside the layout sea are reshaped too (a kept vanilla floor at y ~50 next to the layout's deep floor
    # made 60-block underwater cliffs); their shipwrecks / ruins / monuments are rebuilt on the same grids (pass_structures)
    if not (w > 0.002).any():
        return False
    get = lambda y: arr[np.clip(y + 64, 0, 383), np.arange(16)[:, None], np.arange(16)[None, :]]
    stone = pid("stone")
    vt, vs = get(hv), get(hv - 2)
    vt = np.where(isg[vt], vt, stone); vs = np.where(isg[vs], vs, stone)
    # sea-floor / beach materials
    r1, r2 = _hash(X, Z, 1), _hash(X, Z, 2)
    warm = TEMP_OF[bi] >= 3                      # lukewarm / warm seas have sand floors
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
    # everything that lives on / in the new sea (reefs, kelp, ice, vents, animals)
    T = TEMP_OF[bi]
    decorate(new, pid, X, Z, hf, oc, T, cx, cz, oz, VS, stats)
    newbeach = (w > 0.002) & ~oc & beach & (hf >= SEA_TOP + 1)
    oz.new[zs:zs + 16, xs:xs + 16] |= oc
    oz.beach[zs:zs + 16, xs:xs + 16] |= newbeach
    turtles(X, Z, hf, newbeach, cx, cz, VS, stats)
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

def clean_land_mobs(ec, oz, VS, stats):
    """land mobs in the new sea go (vanilla_stamp.clean_entities); fish, squid, dolphins, turtles, drowned stay"""
    if ec is None or "Entities" not in ec: return False
    sea = [e for e in ec["Entities"] if str(e.get("id", "")).replace("minecraft:", "") in AQUATIC]
    if not sea: return VS.clean_entities(ec, [oz], stats)
    ec["Entities"] = VS.tag.List[VS.tag.Compound]([e for e in ec["Entities"] if e not in sea])
    VS.clean_entities(ec, [oz], stats)
    ec["Entities"] = VS.tag.List[VS.tag.Compound](list(ec["Entities"]) + sea)
    return True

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
                    b = VS.clean_chunk(c, [oz], stats)
                    if a or b: reg.put(lx, lz, c)
                    ec = ereg.get(lx, lz)
                    if clean_land_mobs(ec, oz, VS, stats): ereg.put(lx, lz, ec)
            for e in stats.pop("new_ents", []):
                W.add_entity(e, float(e["Pos"][0]), float(e["Pos"][2]))
            W.flush()
            print(f"  ocean region {rx},{rz}: {stats['chunks']} chunks so far, {time.time() - t0:.0f}s", flush=True)
    print(f"ocean pass: {stats}", flush=True)
    return stats

# ------------------------------------------------------------------ ocean structures on the game's own grids
def _owned_box(W, x0, z0, x1, z1):
    return all(W.owns(c) for c in (x0 >> 4, x1 >> 4))

def _all_new(oz, x0, z0, x1, z1, step=4):
    a, b = x0 - oz.x0, z0 - oz.z0; c, d = x1 - oz.x0, z1 - oz.z0
    if a < 0 or b < 0 or c >= oz.x1 - oz.x0 or d >= oz.z1 - oz.z0: return False
    return bool(oz.new[b:d + 1:step, a:c + 1:step].all())

def plan_structures(W, oz, xlim):
    """(kind, cx, cz) for every ocean structure the game's random-spread grids put on the new sea / new beaches"""
    sys.path.insert(0, os.path.join(HERE, "vstruct"))
    import plan as P
    S = P.sets(); out = []
    cx0, cx1 = max(xlim[0], -10000 + 64) >> 4, (min(xlim[1], 10000 - 64) - 1) >> 4
    cz0, cz1 = (oz.z0 + 64) >> 4, (oz.z1 - 64 - 1) >> 4
    def cells(p):
        sp = p["spacing"]
        for gx in range(cx0 // sp - 1, cx1 // sp + 2):
            for gz in range(cz0 // sp - 1, cz1 // sp + 2):
                cx, cz = P.potential_chunk(p, WORLD_SEED, gx * sp, gz * sp)
                if cx0 <= cx <= cx1 and cz0 <= cz <= cz1 and P.freq_ok(p, WORLD_SEED, cx, cz):
                    yield cx, cz
    def at(x, z):
        i, j = x - oz.x0, z - oz.z0
        return oz.bi[j, i], oz.new[j, i], oz.beach[j, i], oz.H[j, i]
    for cx, cz in cells(S["ocean_monuments"]["placement"]):
        x, z = cx * 16 + 8, cz * 16 + 8
        b, n, _, h = at(x, z)
        if n and DEEP_OF[b] and h <= 38 and _owned_box(W, x - 40, z - 40, x + 40, z + 40) and _all_new(oz, x - 40, z - 40, x + 40, z + 40):
            out.append(("monument", cx, cz))
    for cx, cz in cells(S["ocean_ruins"]["placement"]):
        x, z = cx * 16 + 8, cz * 16 + 8
        b, n, _, h = at(x, z)
        if n and _owned_box(W, x - 40, z - 40, x + 40, z + 40) and _all_new(oz, x - 32, z - 32, x + 40, z + 40):
            out.append(("ocean_ruin_warm" if TEMP_OF[b] >= 3 else "ocean_ruin_cold", cx, cz))
    for cx, cz in cells(S["shipwrecks"]["placement"]):
        x, z = cx * 16 + 8, cz * 16 + 8
        b, n, bch, h = at(x, z)
        if n and SEA_TOP - h >= 6 and _owned_box(W, x - 40, z - 40, x + 40, z + 40) and _all_new(oz, x - 24, z - 24, x + 40, z + 40):
            out.append(("shipwreck", cx, cz))
    p = S["buried_treasures"]["placement"]
    for cx in range(cx0, cx1 + 1):
        for cz in range(cz0, cz1 + 1):
            if P.freq_ok(p, WORLD_SEED, cx, cz) and at(cx * 16 + 9, cz * 16 + 9)[2]:
                out.append(("buried_treasure", cx, cz))
    return out

def pass_structures(W, oz, xlim):
    sys.path.insert(0, os.path.join(HERE, "vstruct"))
    import core, templ, monument
    t0 = time.time()
    todo = plan_structures(W, oz, xlim)
    done = {}; fails = 0
    for kind, cx, cz in sorted(todo, key=lambda e: (e[2] >> 5, e[1] >> 5, e[0])):
        cv = core.Canvas(W)
        try:
            if kind == "monument": monument.place(cv, WORLD_SEED, cx, cz)
            elif kind.startswith("ocean_ruin"): templ.ocean_ruin(cv, WORLD_SEED, cx, cz, kind)
            elif kind == "shipwreck": templ.shipwreck(cv, WORLD_SEED, cx, cz, False)
            else: templ.buried_treasure(cv, WORLD_SEED, cx, cz)
            cv.flush(); done[kind] = done.get(kind, 0) + 1
        except Exception as ex:
            fails += 1; print(f"  {kind} at chunk {cx},{cz} failed: {ex!r}", flush=True)
        if sum(done.values()) % 20 == 0: W.flush()
    W.flush()
    print(f"ocean structures: {done}, {fails} failed, {time.time() - t0:.0f}s", flush=True)
    return done
