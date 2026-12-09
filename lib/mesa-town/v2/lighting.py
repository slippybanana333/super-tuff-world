"""Mob-proof lighting for Canyon City (real players live there).

Vanilla 1.18+: hostile mobs spawn only where BLOCK light is 0. A cell can host a spawn when the block below has a
sturdy, non-transparent top (not glass, leaves, slabs, stairs, carpets...) and the feet + head cells are empty
(no collision, no liquid). block_light() floods light from every source through non-opaque cells (-1 per step);
fix() adds lamps until no spawnable cell in the city is dark. Run checks2 afterwards (walk check)."""
import numpy as np
from mc import name, is_full

EMIT = {"lantern": 15, "copper_lantern": 15, "waxed_copper_lantern": 15, "exposed_copper_lantern": 15,
        "weathered_copper_lantern": 15, "oxidized_copper_lantern": 15, "waxed_exposed_copper_lantern": 15,
        "waxed_weathered_copper_lantern": 15, "waxed_oxidized_copper_lantern": 15,
        "soul_lantern": 10, "torch": 14, "wall_torch": 14, "copper_torch": 14, "copper_wall_torch": 14,
        "soul_torch": 10, "soul_wall_torch": 10, "redstone_torch": 7, "redstone_wall_torch": 7,
        "glowstone": 15, "sea_lantern": 15, "jack_o_lantern": 15, "shroomlight": 15, "lava": 15, "fire": 15,
        "ochre_froglight": 15, "verdant_froglight": 15, "pearlescent_froglight": 15, "beacon": 15, "end_rod": 14,
        "conduit": 15, "crying_obsidian": 10, "enchanting_table": 7, "ender_chest": 7, "magma_block": 3,
        "glow_lichen": 7, "amethyst_cluster": 5, "large_amethyst_bud": 4, "sculk_catalyst": 6, "brewing_stand": 1,
        "light": 15}
LIT_ONLY = ("campfire", "soul_campfire", "furnace", "smoker", "blast_furnace", "redstone_lamp", "candle")
LIT_EMIT = {"campfire": 15, "soul_campfire": 10, "furnace": 13, "smoker": 13, "blast_furnace": 13, "redstone_lamp": 15}
NO_SPAWN_FLOOR = ("glass", "leaves", "slab", "stairs", "fence", "wall", "pane", "bars", "carpet", "farmland", "path",
                  "soul_sand", "ice", "bedrock", "barrier", "chest", "barrel", "bed", "door", "trapdoor", "hopper",
                  "piston", "observer", "glowstone", "sea_lantern", "froglight", "magma", "honey", "slime", "beacon",
                  "leaf", "scaffolding", "cactus", "campfire", "mud", "snow")
EMPTY_OK = ("air", "cave_air", "short_grass", "fern", "dead_bush", "vine", "glow_lichen", "torch", "button", "lever",
            "sign", "banner", "rail", "redstone_wire", "tripwire", "poppy", "dandelion", "tulip", "orchid", "allium",
            "bluet", "daisy", "cornflower", "lily_of_the_valley", "sunflower", "rose_bush", "peony", "lilac",
            "wheat", "carrots", "potatoes", "beetroots", "sugar_cane", "sweet_berry_bush", "pressure_plate", "item_frame")

def tables(pal):
    emit = np.zeros(len(pal), np.int8); opaque = np.zeros(len(pal), bool)
    floor_ok = np.zeros(len(pal), bool); empty = np.zeros(len(pal), bool)
    for i, b in enumerate(pal):
        n = name(b)
        e = EMIT.get(n, 0)
        if n in LIT_EMIT and "lit=true" in b:
            e = LIT_EMIT[n]
        if "candle" in n and "lit=true" in b:
            e = 3 * int(b.split("candles=")[1][0]) if "candles=" in b else 3
        emit[i] = e
        full = is_full(b) and n not in ("glass", "tinted_glass") and "leaves" not in n
        opaque[i] = full and e == 0
        floor_ok[i] = full and not any(k in n for k in NO_SPAWN_FLOOR)
        empty[i] = (n in ("air", "cave_air")) or (any(k in n for k in EMPTY_OK) and "carpet" not in n and "water" not in n)
    return emit, opaque, floor_ok, empty

def block_light(w):
    emit, opaque, _, _ = tables(w.pal)
    L = emit[w.v].astype(np.int8)
    trans = ~opaque[w.v]
    for _ in range(15):
        n = L.copy()
        for ax in range(3):
            for s in (1, -1):
                sh = np.roll(L, s, axis=ax)
                # no wrap-around
                idx = [slice(None)] * 3; idx[ax] = 0 if s == 1 else -1
                sh[tuple(idx)] = 0
                np.maximum(n, sh - 1, out=n)
        n = np.where(trans, n, L)          # opaque cells keep their own (emission) value only
        if np.array_equal(n, L):
            break
        L = n
    return L

def spawnable(w):
    _, _, floor_ok, empty = tables(w.pal)
    v = w.v
    f = floor_ok[v[:, :-2, :]] & empty[v[:, 1:-1, :]] & empty[v[:, 2:, :]]
    out = np.zeros(v.shape, bool); out[:, 1:-1, :] = f      # True at the FEET cell
    return out

def dark_cells(w, area=None):
    L = block_light(w)
    sp = spawnable(w)
    d = sp & (L == 0)
    if area is not None:
        d &= area
    return d, L

LIGHT_LEVEL = 12
def fix(w, area, reach, log=print):
    """1) visible lanterns on dark WALKABLE cells that touch a wall (never blocks a path);
    2) invisible vanilla `light` blocks (no collision) on whatever is still dark: roofs, ledges, open streets.
    Greedy with spacing, repeated until no spawnable cell in `area` is dark. Returns counts."""
    lamp = "lantern[hanging=false,waterlogged=false]"
    glow = f"light[level={LIGHT_LEVEL},waterlogged=false]"
    n_lamp = n_glow = 0
    for it in range(60):
        d, L = dark_cells(w, area)
        nd = int(d.sum())
        log(f"lighting pass {it}: dark spawnable cells {nd}")
        if nd == 0:
            break
        xs, ys, zs = np.nonzero(d)
        rng = np.random.default_rng(it)
        order = rng.permutation(len(xs))
        sp = 7 if it < 20 else 3
        taken = np.zeros((w.v.shape[0], w.v.shape[2]), bool)
        for k in order:
            x, y, z = int(xs[k]), int(ys[k]), int(zs[k])
            if taken[max(x - sp, 0):x + sp + 1, max(z - sp, 0):z + sp + 1].any():
                continue
            wy = y + w.ymin
            walls = sum(is_full(w.get(x + dx, wy, z + dz)) for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1))
                        if 0 <= x + dx < w.v.shape[0] and 0 <= z + dz < w.v.shape[2])
            if reach[x, y, z] and walls and it < 30:
                w.set(x, wy, z, lamp); n_lamp += 1
            elif reach[x, y, z] and it < 10:
                continue                     # open walkable cell: give a wall-side lamp nearby a chance first
            else:
                w.set(x, wy, z, glow); n_glow += 1
            taken[x, z] = True
    return n_lamp, n_glow
