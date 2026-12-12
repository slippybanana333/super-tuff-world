"""Give glass panes, iron bars, fences and walls the side connections the game would give them.

Minecraft only works out these connections when a neighbouring block changes. A schematic paste (WorldEdit pastes
without block updates) or a world written straight to region files keeps whatever state was saved, so a pane saved
as plain "glass_pane" shows as a thin post with see-through gaps: windows look like missing blocks until a player
breaks or places something next to them (bug seen in world-v2, ~7000 panes in Canyon City).

fix(w) rewrites every pane / bars / fence / wall in an mc.World (numpy v + pal) with vanilla's rules:
  panes + bars -> other panes/bars, walls, sturdy (full) faces
  fences       -> fences of the same kind (wooden vs nether brick), fence gates in line, sturdy faces
  walls        -> walls, panes/bars, fence gates in line, sturdy faces; side "tall" under a full block, post ("up")
                  except on a straight run
Sturdy faces are approximated by name: full cubes, double slabs, and the high back of stairs."""
import numpy as np

DIRS = (("north", 0, -1), ("east", 1, 0), ("south", 0, 1), ("west", -1, 0))
OPP = {"north": "south", "south": "north", "east": "west", "west": "east"}
NOT_FULL = ("stairs", "slab", "fence", "_wall", "wall_", "pane", "iron_bars", "door", "carpet", "torch", "lantern", "sign",
            "banner", "button", "lever", "pressure_plate", "rail", "flower", "sapling", "short_grass", "tall_grass", "fern",
            "bush", "vine", "ladder", "chain", "pot", "candle", "head", "skull", "bed", "chest", "campfire", "anvil", "cake",
            "cauldron", "hopper", "lectern", "grindstone", "bell", "scaffolding", "farmland", "dirt_path", "leaves", "air",
            "water", "lava", "light", "cobweb", "kelp", "seagrass", "coral", "end_rod", "lightning_rod", "cluster", "bud",
            "pointed_dripstone", "dead_bush", "cactus", "bamboo", "sugar_cane", "sculk_vein", "glow_lichen", "lily_pad",
            "redstone_wire", "repeater", "comparator", "daylight_detector", "stonecutter", "enchanting_table",
            "brewing_stand", "conduit", "frogspawn", "wheat", "carrots", "potatoes", "beetroots", "stem", "cocoa",
            "nether_wart", "tripwire", "string", "web", "barrier", "pumpkin", "melon", "shulker_box", "structure_void",
            "moving_piston", "piston_head", "snow[", "composter", "decorated_pot", "trial_spawner", "spawner", "vault",
            "roots", "mushroom[", "brown_mushroom", "red_mushroom", "fungus", "sprouts", "azalea", "dripleaf", "spore",
            "pickle", "egg", "amethyst_cluster", "frame", "petals", "leaf_litter", "firefly", "cactus_flower", "eyeblossom",
            "heavy_core", "creaking_heart", "copper_golem_statue", "shelf", "hanging_moss", "pale_moss_carpet")
FULL_OK = ("mushroom_block", "mushroom_stem", "snow_block", "grass_block", "moss_block", "pale_moss_block",
           "jack_o_lantern", "redstone_lamp", "sea_lantern", "melon_block")   # names that contain a NOT_FULL word but are cubes

def _base(s):
    return s.split("[")[0].replace("minecraft:", "")

def _props(s):
    if "[" not in s: return {}
    return dict(p.split("=") for p in s[s.index("[") + 1:-1].split(",") if "=" in p)

def _state(base, props, pre):
    return pre + base + ("[" + ",".join(f"{k}={v}" for k, v in sorted(props.items())) + "]" if props else "")

def _kind(s):
    b = _base(s)
    if b.endswith("_pane") or b == "glass_pane" or b == "iron_bars": return "pane"
    if b.endswith("_fence_gate"): return "gate"
    if b.endswith("_fence"): return "fence_nether" if b == "nether_brick_fence" else "fence_wood"
    if b.endswith("_wall") and "wall_" not in b: return "wall"
    return None

def _sturdy_sides(s):
    """set of directions whose face is full (sturdy) for this block"""
    b = _base(s); p = _props(s)
    if "slab" in b:
        return set(OPP) if p.get("type") == "double" else set()
    if b.endswith("_stairs"):
        return {p.get("facing", "north")} if p.get("shape", "straight") == "straight" else set()
    if any(k in b for k in FULL_OK):
        return set(OPP)
    if any(k in s for k in NOT_FULL):
        return set()
    return set(OPP)

def fix(w, log=print):
    pal = w.pal
    n = len(pal)
    kind = [_kind(s) for s in pal]
    targets = [i for i in range(n) if kind[i] in ("pane", "fence_wood", "fence_nether", "wall")]
    if not targets:
        return 0
    sturdy = [_sturdy_sides(s) if kind[i] is None else set() for i, s in enumerate(pal)]
    gate_axis = [(_props(s).get("facing", "north") in ("north", "south")) if kind[i] == "gate" else None for i, s in enumerate(pal)]
    full_above = [len(sturdy[i]) == 4 for i in range(n)]
    tmask = np.zeros(n, bool); tmask[targets] = True
    xs, ys, zs = np.nonzero(tmask[w.v])
    W_, H_, L_ = w.v.shape
    cache = {}; changed = 0; out = w.v.copy()          # read the old states, write the new ones to a copy
    for x, y, z in zip(xs.tolist(), ys.tolist(), zs.tolist()):
        me = int(w.v[x, y, z]); k = kind[me]
        conn = {}
        for d, dx, dz in DIRS:
            ax, az = x + dx, z + dz
            if not (0 <= ax < W_ and 0 <= az < L_):
                conn[d] = False; continue
            o = int(w.v[ax, y, az]); ok = kind[o]
            back = OPP[d]                                   # the neighbour's face that looks at us
            if k == "pane":
                c = ok in ("pane", "wall") or back in sturdy[o]
            elif k in ("fence_wood", "fence_nether"):
                c = ok == k or back in sturdy[o] or (ok == "gate" and gate_axis[o] == (d in ("east", "west")))
            else:   # wall
                c = ok in ("wall", "pane") or back in sturdy[o] or (ok == "gate" and gate_axis[o] == (d in ("east", "west")))
            conn[d] = bool(c)
        above = int(w.v[x, y + 1, z]) if y + 1 < H_ else 0
        key = (me, tuple(conn[d] for d, _, _ in DIRS), full_above[above], kind[above] == "wall")
        new = cache.get(key)
        if new is None:
            s = pal[me]; pre = "minecraft:" if s.startswith("minecraft:") else ""
            p = _props(s); b = _base(s)
            if k == "wall":
                tall = full_above[above]
                for d, _, _ in DIRS:
                    p[d] = ("tall" if tall else "low") if conn[d] else "none"
                straight = (conn["north"] and conn["south"] and not conn["east"] and not conn["west"]) or \
                           (conn["east"] and conn["west"] and not conn["north"] and not conn["south"])
                p["up"] = "false" if straight and not kind[above] == "wall" else "true"
            else:
                for d, _, _ in DIRS:
                    p[d] = "true" if conn[d] else "false"
            p.setdefault("waterlogged", "false")
            new = cache[key] = w.id(_state(b, p, pre))
        if new != me:
            out[x, y, z] = new; changed += 1
    w.v[...] = out
    log(f"connections: {changed} of {len(xs)} panes/bars/fences/walls updated")
    return changed
