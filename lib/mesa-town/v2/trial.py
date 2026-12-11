"""Secret fireplace door in the keep + spiral stair (down to the real vanilla trial chamber, see design/castle_trials.py).

Everything here is survival-legit vanilla: trial spawners carry the exact vanilla configs (copied inline
from the game's data/minecraft/trial_spawner/*.json), vaults the vanilla reward configs.

Vanilla facts this design relies on (checked in the 26.4 server code):
  * a trial spawner only sees players with line of sight (ClipContext VISUAL: glass does NOT block it)
  * mobs spawn at spawner.y - 1 .. + 1, within spawn_range (4) horizontally, need line of sight from the
    spawner, free space and NO liquid in their hitbox. NO floor needed (Mob.checkMobSpawnRules skips the
    floor test when EntitySpawnReason.isSpawner) -> mobs spawn in mid-air over an open shaft and fall
  * rewards pop out of the spawner top and land back on it
"""
import json, os, sys
from nbtlib import tag
from mc import stairs, slab
import arch as A

OPP = {"north": "south", "south": "north", "east": "west", "west": "east"}
D = {"north": (0, -1), "south": (0, 1), "east": (1, 0), "west": (-1, 0)}
HERE = os.path.dirname(os.path.abspath(__file__))
def _vanilla_trial_configs():
    """the vanilla trial-spawner configs, read from the MC 1.21.11 server jar (tools/get_vanilla.py downloads it)"""
    import zipfile
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.realpath(__file__)), "..", "..", "..", "tools"))
    import get_vanilla
    z = zipfile.ZipFile(get_vanilla.jar_path())
    pre = "data/minecraft/trial_spawner/"
    return {n[len(pre):-5]: json.loads(z.read(n)) for n in z.namelist() if n.startswith(pre) and n.endswith(".json")}
CFG = _vanilla_trial_configs()

# ------------------------------------------------------------------ NBT helpers
def to_nbt(v):
    if isinstance(v, bool): return tag.Byte(int(v))
    if isinstance(v, int): return tag.Int(v)
    if isinstance(v, float): return tag.Float(v)
    if isinstance(v, str): return tag.String(v)
    if isinstance(v, dict): return tag.Compound({k: to_nbt(x) for k, x in v.items()})
    if isinstance(v, list):
        items = [to_nbt(x) for x in v]
        return tag.List[type(items[0])](items) if items else tag.List[tag.Compound]([])
    raise TypeError(v)

def trial_spawner(w, x, y, z, kind):
    """kind like 'melee/zombie' or 'breeze' -> vanilla normal + ominous configs, written inline."""
    w.set(x, y, z, "trial_spawner[ominous=false,trial_spawner_state=waiting_for_players]")
    w.be[(x, y, z)] = ("minecraft:trial_spawner", {
        "normal_config": to_nbt(CFG[f"trial_chamber/{kind}/normal"]),
        "ominous_config": to_nbt(CFG[f"trial_chamber/{kind}/ominous"]),
    })

def vault(w, x, y, z, facing, ominous=False):
    w.set(x, y, z, f"vault[facing={facing},ominous={'true' if ominous else 'false'},vault_state=inactive]")
    w.be[(x, y, z)] = ("minecraft:vault", {"config": to_nbt({
        "loot_table": "minecraft:chests/trial_chambers/reward" + ("_ominous" if ominous else ""),
        "key_item": {"id": "minecraft:" + ("ominous_" if ominous else "") + "trial_key", "count": 1}})})

# ------------------------------------------------------------------ redstone helpers
def rep(out, delay):      # diode 'facing' = the side its input comes from = opposite of its output
    return f"repeater[delay={delay},facing={OPP[out]},locked=false,powered=false]"
def comp(out):
    return f"comparator[facing={OPP[out]},mode=compare,powered=false]"
def dust(**c):            # c: east/north/south/west = 'side' | 'up'
    s = {d: c.get(d, "none") for d in ("east", "north", "south", "west")}
    return f"redstone_wire[east={s['east']},north={s['north']},power=0,south={s['south']},west={s['west']}]"
BULB_ON = "waxed_copper_bulb[lit=true,powered=false]"
TD = lambda f, open_=True, half="bottom": f"spruce_trapdoor[facing={f},half={half},open={'true' if open_ else 'false'},powered=false,waterlogged=false]"
TUFF = [("tuff_bricks", 5), ("polished_tuff", 2), ("tuff", 1), ("chiseled_tuff_bricks", 0.3)]
COPPER = [("waxed_cut_copper", 3), ("waxed_exposed_cut_copper", 2), ("waxed_weathered_cut_copper", 1)]
def tuff(x, y, z): return A.mix(TUFF, x, y, z, 71)

# ================================================================== 1. the fireplace + its door circuit
def fireplace(w, C=300, gy=42):
    """Chimney mass x 295..306, z 293..304 in the middle of the keep's ground floor (keep floor = gy).
    Hearth on the south face; the door is the right half of the hearth's back wall."""
    X0, X1, Z0, Z1 = C - 5, C + 6, C - 7, C + 4
    brick = lambda x, y, z: A.mix([("red_sandstone", 4), ("cut_red_sandstone", 2), ("smooth_red_sandstone", 2),
                                   ("chiseled_red_sandstone", 0.25)], x, y, z, 5)
    solid = "polished_tuff"           # hidden interior fill
    for x in range(X0, X1 + 1):
        for z in range(Z0, Z1 + 1):
            for y in range(gy, gy + 7):
                face = x in (X0, X1) or z in (Z0, Z1)
                w.set(x, y, z, brick(x, y, z) if face and y > gy else solid)
            # pale string course + cornice on the visible faces
            if x in (X0, X1) or z in (Z0, Z1):
                w.set(x, gy + 4, z, A.mix(A.PALE, x, gy + 4, z))
    for x in range(X0, X1 + 1):            # cornice where the mass meets the ceiling
        for z in (Z0 - 1, Z1 + 1):
            w.set(x, gy + 6, z, stairs("red_sandstone", "south" if z < Z0 else "north", "top"))
    for z in range(Z0, Z1 + 1):
        for x in (X0 - 1, X1 + 1):
            w.set(x, gy + 6, z, stairs("red_sandstone", "east" if x < X0 else "west", "top"))
    # ---- hearth (x C-1..C+1): 3 tall at the front, lintel over the inner half
    hx = (C - 1, C, C + 1)
    for x in hx:
        for y in range(gy + 1, gy + 4):
            w.set(x, y, Z1, "air")
        for y in range(gy + 1, gy + 3):
            w.set(x, y, Z1 - 1, "air")
        w.set(x, gy + 3, Z1 - 1, "polished_blackstone_bricks")
        for y in range(gy + 1, gy + 4):
            w.set(x, y, Z1 - 2, "polished_blackstone_bricks")      # sooty back wall (x C+1, y 1-2 = the door)
        w.set(x, gy, Z1, "polished_blackstone"); w.set(x, gy, Z1 - 1, "polished_blackstone")
    for x in (C - 2, C + 2):                                         # jambs
        for y in range(gy + 1, gy + 4):
            w.set(x, y, Z1 + 1, "chiseled_red_sandstone" if y == gy + 3 else "cut_red_sandstone")
    for x in range(C - 2, C + 3):                                    # mantel shelf
        w.set(x, gy + 4, Z1 + 1, stairs("red_sandstone", "north", "top"))
    w.set(C - 1, gy + 5, Z1 + 1, "candle[candles=3,lit=true,waterlogged=false]")
    w.set(C + 1, gy + 5, Z1 + 1, "decorated_pot[cracked=false,facing=south,waterlogged=false]")
    w.set(C - 1, gy + 1, Z1 - 1, "campfire[facing=south,lit=true,signal_fire=false,waterlogged=false]")
    # andirons / log pile by the hearth
    w.set(C - 3, gy + 1, Z1 + 1, "stripped_oak_log[axis=z]"); w.set(C + 3, gy + 1, Z1 + 1, "stripped_oak_log[axis=z]")
    # ---- door: 2 sticky pistons pull the 2 back-wall blocks sideways into the mass
    DX, DZ = C + 1, Z1 - 2                                           # door column (301, 302)
    for y in (gy + 1, gy + 2):
        w.set(DX, y, DZ, "polished_blackstone_bricks")
        w.set(DX + 1, y, DZ, "piston_head[facing=west,short=false,type=sticky]")
        w.set(DX + 2, y, DZ, "sticky_piston[extended=true,facing=west]")
    w.set(DX + 3, gy + 1, DZ, "redstone_wall_torch[facing=west,lit=true]")   # T: on = door closed
    w.set(DX + 3, gy + 2, DZ, solid)                                  # strongly powered by T -> upper piston
    w.set(DX + 4, gy + 1, DZ, solid)                                  # A: T's attachment
    # ---- 6 s monostable: copper bulb toggled by the button, toggled back by a 6.0 s repeater loop
    y = gy + 1
    BX, BZ = DX + 4, DZ - 2                                           # bulb B (305,43,300)
    w.set(BX, y, BZ, "waxed_copper_bulb[lit=false,powered=false]")
    w.set(BX + 2, y, BZ, "oak_button[face=wall,facing=east,powered=false]")   # THE SPOT (east face of the mass)
    w.set(BX + 1, y, BZ, "chiseled_red_sandstone")                     # marker block behind the button
    w.set(BX, y, BZ + 1, comp("south"))                               # C2: bulb -> A
    w.set(BX, y, BZ - 1, comp("north"))                               # C1: bulb -> delay loop
    # loop path (y = gy+1), list of (x, z, out_dir) for repeaters, dust at turns
    path = [(BX, BZ - 2 - i, "north") for i in range(4)]                        # 305, 298..295
    path += [(BX - 1 - i, Z0 + 1, "west") for i in range(8)]                    # 304..297, 294
    path += [(X0 + 1, Z0 + 2 + i, "south") for i in range(3)]                   # 296, 295..297
    path += [(X0 + 2 + i, Z0 + 5, "east") for i in range(6)]                    # 297..302, 298
    delays = [3] * 15 + [2] * 7                                       # 22 repeaters, 59 rt + comparator 1 = 6.0 s
    for (x, z, o), d in zip(path, delays):
        w.set(x, y, z, rep(o, d))
    w.set(BX, y, Z0 + 1, dust(south="side", west="side"))            # corner 305,294
    w.set(X0 + 1, y, Z0 + 1, dust(east="side", south="side"))        # corner 296,294
    w.set(X0 + 1, y, Z0 + 5, dust(north="side", east="side"))        # corner 296,298
    w.set(X0 + 8, y, Z0 + 5, dust(west="side", south="side"))        # corner 303,298
    w.set(X0 + 8, y, Z0 + 6, dust(north="side", south="up"))         # L 303,299 climbs to U
    w.set(X0 + 8, y + 1, Z0 + 7, dust(north="side", east="side", west="side"))   # U 303,44,300
    w.set(X0 + 9, y + 1, Z0 + 7, rep("east", 1))                       # R_last -> block above the bulb
    w.set(X0 + 8, y + 1, Z0 + 6, "air")                               # lets the dust step up
    # re-open the top of the spiral (landing + first steps) that the mass fill covered
    for (x, y0, y1) in ((DX, gy + 1, gy + 2), (DX - 1, gy, gy + 2), (DX - 2, gy, gy + 1), (DX - 3, gy, gy)):
        for yy in range(y0, y1 + 1):
            w.set(x, yy, DZ - 1, "air")
    # inside exit button on the landing wall -> same bulb (merges into U)
    w.set(DX, gy + 2, DZ - 1, "oak_button[face=wall,facing=south,powered=false]")
    w.set(DX + 1, gy + 2, DZ - 2, rep("east", 1))
    # chimney flue up through the upper floors to the roof
    for yy in range(gy + 7, gy + 28):
        for x in hx:
            for z in (Z1 - 1, Z1):
                f = (yy - gy) % 7 == 0
                w.set(x, yy, z, brick(x, yy, z) if (x != C or z != Z1 - 1) or f else "air")
    return dict(button=(BX + 2, y, BZ), door=(DX, gy + 1, DZ), landing=(DX, gy + 1, DZ - 1),
                circuit_y=y, mass=(X0, Z0, X1, Z1))

# ================================================================== 2. spiral stair down through the rock
RING = [(4, 4), (3, 4), (2, 4), (1, 4), (0, 4), (0, 3), (0, 2), (0, 1), (0, 0), (1, 0), (2, 0), (3, 0), (4, 0),
        (4, 1), (4, 2), (4, 3)]                       # 5x5 ring from the SE corner, going west first

def spiral(w, C=300, gy=42, bottom_feet=3):
    sx, sz = C - 3, C - 3                             # 5x5 at 297..301
    steps = gy + 1 - bottom_feet                      # landing feet gy+1 ... last feet bottom_feet
    # solid core: post + ring + outer wall, from bottom to just under the keep floor
    for x in range(sx - 1, sx + 6):
        for z in range(sz - 1, sz + 6):
            for y in range(bottom_feet - 1, gy):
                w.set(x, y, z, tuff(x, y, z) if (x in (sx - 1, sx + 5) or z in (sz - 1, sz + 5)) else "polished_tuff")
    cells = []
    for k in range(0, steps + 1):
        rx, rz = RING[k % 16]
        x, z = sx + rx, sz + rz
        ys = gy - k                                    # tread block y
        px, pz = RING[(k - 1) % 16]
        travel = (rx - px, rz - pz)
        tdir = {(1, 0): "east", (-1, 0): "west", (0, 1): "south", (0, -1): "north"}.get(travel, "west")
        if k == 0 or k == steps:
            w.set(x, ys, z, "polished_tuff")
        else:
            w.set(x, ys, z, stairs("tuff_brick", OPP[tdir]))
        for h in range(1, 4 if k else 3):
            if ys + h < gy + 3:
                w.set(x, ys + h, z, "air")
        cells.append((x, ys + 1, z))
        if k % 4 == 2 and k < steps:                    # light in the central post at head height
            ix = x + (1 if rx == 0 else -1 if rx == 4 else 0); iz = z + (1 if rz == 0 else -1 if rz == 4 else 0)
            if (ix, iz) != (x, z):
                w.set(ix, ys + 2, iz, "ochre_froglight[axis=y]")
    return cells

# ================================================================== 3. the trial chamber complex
FARM_KINDS = ["melee/zombie", "ranged/skeleton", "melee/husk", "ranged/stray",     # no spiders: they climb
              "small_melee/baby_zombie", "ranged/poison_skeleton", "slow_ranged/skeleton", "slow_ranged/stray"]

def chamber(w, C=300, floor=2):
    """floor = floor block y of the corridors (feet floor+1)."""
    fy = floor + 1
    Fx, Fz = C, C - 34                                  # farm shaft centre (300, 266)
    info = {}
    # ---------- carve a big rock body first (tuff) so nothing touches raw stone
    def room(x0, z0, x1, z1, y0, y1, wall=tuff, floor_b=None, ceil=None):
        for x in range(x0 - 1, x1 + 2):
            for z in range(z0 - 1, z1 + 2):
                for y in range(y0 - 1, y1 + 2):
                    edge_ = x in (x0 - 1, x1 + 1) or z in (z0 - 1, z1 + 1) or y in (y0 - 1, y1 + 1)
                    if edge_:
                        if w.get(x, y, z) == "air":
                            continue
                        if y == y0 - 1 and floor_b: w.set(x, y, z, floor_b(x, y, z))
                        elif y == y1 + 1 and ceil: w.set(x, y, z, ceil(x, y, z))
                        else: w.set(x, y, z, wall(x, y, z))
                    else:
                        w.set(x, y, z, "air")
    chk = lambda x, y, z: "chiseled_tuff" if (x + z) % 4 == 0 else "polished_tuff"
    info.update(farm(w, Fx, Fz, floor))
    # ---------- main corridor from the spiral exit north to the storage room
    room(C - 4, Fz + 7, C - 2, C - 5, fy, fy + 2, floor_b=lambda x, y, z: "polished_tuff" if (x + z) % 2 else "tuff_bricks")
    for z in range(Fz + 8, C - 5, 4):                  # copper ribs + bulbs
        for x in (C - 5, C - 1):
            for y in range(fy, fy + 3):
                w.set(x, y, z, A.mix(COPPER, x, y, z))
        w.set(C - 3, fy + 3, z, BULB_ON)
    # ---------- vault room (east)
    room(C + 1, C - 17, C + 9, C - 9, fy, fy + 4, floor_b=chk)
    for y in (fy, fy + 1):
        w.set(C - 1, y, C - 13, "air"); w.set(C, y, C - 13, "air")
    for (vz, om) in ((C - 15, False), (C - 11, True)):
        w.set(C + 7, floor, vz, "waxed_oxidized_cut_copper")
        vault(w, C + 7, fy, vz, "west", om)
        w.set(C + 8, fy, vz, "waxed_copper_grate")
    for z in range(C - 17, C - 8, 2):
        w.set(C + 9, fy, z, "decorated_pot[cracked=false,facing=west,waterlogged=false]")
    for (x, z) in ((C + 2, C - 17), (C + 2, C - 9), (C + 9, C - 17), (C + 9, C - 9)):
        for y in range(fy, fy + 5):
            w.set(x, y, z, "waxed_copper_block" if y % 2 else "chiseled_tuff_bricks")
    w.set(C + 5, fy + 5, C - 13, BULB_ON)
    info["vaults"] = [(C + 7, fy, C - 15), (C + 7, fy, C - 11)]
    # ---------- breeze arena (west): fight them with a mace, they can't reach the main farm
    room(C - 19, C - 25, C - 7, C - 9, fy, fy + 9, floor_b=chk)
    for y in (fy, fy + 1):
        w.set(C - 5, y, C - 17, "air"); w.set(C - 6, y, C - 17, "air")
    trial_spawner(w, C - 13, fy, C - 17, "breeze")
    w.set(C - 13, floor, C - 17, "waxed_copper_block")
    for (x, z) in ((C - 17, C - 23), (C - 17, C - 11), (C - 9, C - 23), (C - 9, C - 11)):
        for y in range(fy, fy + 10):
            w.set(x, y, z, "chiseled_tuff" if y % 3 == 0 else "tuff_bricks")
        w.set(x, fy + 6, z, BULB_ON)
    for x in range(C - 19, C - 6, 3):
        w.set(x, fy + 10, C - 17, BULB_ON)
    info["breeze"] = (C - 13, fy, C - 17)
    # ---------- gallery tunnel: leaves the spiral at step 9 (feet gy-8 = 34) and runs north into the gallery
    gy_ = 42; tx, tf = C - 2, gy_ - 9                     # tunnel x 298, floor y 33 (= gallery slab y)
    for z in range(Fz + 10, C - 3):                       # z 276 .. 296 (through the spiral's outer wall)
        for x in (tx - 1, tx + 1):
            for y in range(tf, tf + 4):
                w.set(x, y, z, tuff(x, y, z))
        w.set(tx, tf, z, "polished_tuff" if z % 2 else "tuff_bricks")
        w.set(tx, tf + 1, z, "air"); w.set(tx, tf + 2, z, "air")
        w.set(tx, tf + 3, z, BULB_ON if z % 5 == 0 else tuff(tx, tf + 3, z))
    info["gallery_tunnel"] = (tx, tf + 1, C - 4)
    # door openings, carved last
    for (x, z) in ((C - 3, C - 4), (C - 4, Fz + 6), (C - 3, Fz + 6), (C - 2, Fz + 6)):
        for y in (fy, fy + 1):
            w.set(x, y, z, "air")
    return info

def farm(w, Fx, Fz, floor=2):
    """Drop-shaft farm (vanilla: trial-spawner mobs need NO floor, they may spawn in mid-air).
    8 spawners hang at the rim of an open 9x9 shaft (ring 4, y=S). Every spawn spot within reach is either
    open shaft (the mob falls ~24 blocks and dies) or blocked (rock, slab, glass, carpet).
    Bottom: soul campfires on hoppers finish off armoured ominous mobs; hoppers -> 9 barrels in the
    ceiling of the storage room. Player stands on the reward gallery (ring 5..9) next to the spawners."""
    CF = floor + 5                                      # campfire y (7); hoppers y 6; barrels y 5; room feet 3..4
    S = CF + 25                                         # spawner y (32): min fall 31 -> 7.44 = 23.6 blocks = 21 dmg
    G = S + 1                                           # gallery slab y (33), feet 33.5
    TOP = G + 4                                         # roof y (37)
    R = lambda x, z: max(abs(x - Fx), abs(z - Fz))
    info = {}
    for x in range(Fx - 12, Fx + 13):                   # rock body
        for z in range(Fz - 12, Fz + 13):
            for y in range(floor - 1, TOP + 2):
                w.set(x, y, z, tuff(x, y, z))
    # ---- storage room (ring <= 5), 9 barrels in the ceiling under the hopper spine x = Fx
    for x in range(Fx - 5, Fx + 6):
        for z in range(Fz - 5, Fz + 6):
            w.set(x, floor, z, "polished_tuff" if (x + z) % 2 else "tuff_bricks")
            for y in (floor + 1, floor + 2):
                w.set(x, y, z, "air")
            w.set(x, floor + 3, z, "barrel[facing=down,open=false]" if x == Fx and R(x, z) <= 4 else "polished_tuff")
    for (x, z) in ((Fx - 5, Fz - 5), (Fx + 5, Fz - 5), (Fx - 5, Fz + 5), (Fx + 5, Fz + 5), (Fx - 3, Fz), (Fx + 3, Fz)):
        w.set(x, floor + 3, z, BULB_ON)
    for (x, z) in ((Fx - 5, Fz - 2), (Fx - 5, Fz + 2), (Fx + 5, Fz - 2), (Fx + 5, Fz + 2)):   # spare chests
        w.set(x, floor + 1, z, f"chest[facing={'east' if x < Fx else 'west'},type=single,waterlogged=false]")
    # ---- kill floor: hoppers (rows feed the centre spine, spine drops into the barrels) + soul campfires
    for x in range(Fx - 4, Fx + 5):
        for z in range(Fz - 4, Fz + 5):
            f = "down" if x == Fx else ("east" if x < Fx else "west")
            w.set(x, CF - 1, z, f"hopper[enabled=true,facing={f}]")
            w.set(x, CF, z, "soul_campfire[facing=north,lit=true,signal_fire=false,waterlogged=false]")
            for y in range(CF + 1, TOP):
                w.set(x, y, z, "air")
    # shaft wall lights
    for y in range(CF + 4, S - 2, 6):
        for (x, z) in ((Fx, Fz - 5), (Fx, Fz + 5), (Fx - 5, Fz), (Fx + 5, Fz)):
            w.set(x, y, z, BULB_ON)
    # ---- reward gallery: slab walkway ring 5..9 at y=G, wall ring 10, roof at TOP
    for x in range(Fx - 10, Fx + 11):
        for z in range(Fz - 10, Fz + 11):
            r = R(x, z)
            if 5 <= r <= 9:
                w.set(x, G, z, slab("polished_tuff"))
                for y in range(G + 1, TOP):
                    w.set(x, y, z, "air")
            elif r == 10:
                for y in range(G, TOP + 1):
                    w.set(x, y, z, tuff(x, y, z))
            if r == 4:                                    # glass rail 2 high: blocks spawns + stops falls
                w.set(x, G, z, "glass"); w.set(x, G + 1, z, "glass")
            if 5 <= r <= 10:
                w.set(x, TOP, z, BULB_ON if r == 7 and (x + z) % 3 == 0 else tuff(x, TOP, z))
    for x in range(Fx - 4, Fx + 5):                       # roof of the shaft: copper with bulbs
        for z in range(Fz - 4, Fz + 5):
            w.set(x, TOP, z, BULB_ON if (x - Fx) % 4 == 0 and (z - Fz) % 4 == 0 else A.mix(COPPER, x, TOP, z))
    # ---- 8 spawners on the shaft rim, each on a copper corbel, carpet on top (no mob can spawn
    #      on the spawner; the reward pops onto the carpet right next to the gallery)
    spawners = []
    k = 0
    for side, (ox, oz) in (("north", (0, -1)), ("east", (1, 0)), ("south", (0, 1)), ("west", (-1, 0))):
        for c in (-2, 2):
            x = Fx + ox * 4 + (c if ox == 0 else 0); z = Fz + oz * 4 + (c if oz == 0 else 0)
            trial_spawner(w, x, S, z, FARM_KINDS[k])
            w.set(x, G, z, "light_gray_carpet")
            w.set(x + ox, S, z + oz, "waxed_copper_block")          # corbel in the shaft wall
            spawners.append((x, S, z, FARM_KINDS[k])); k += 1
    info["spawners"] = spawners
    info["gallery_y"] = G
    info["kill_floor"] = CF
    return info

def build(w, C=300, gy=42):
    """Fireplace door + the spiral stair down to the bottom of the city box. The trial chamber itself is a REAL vanilla
    one (built from the game's own pieces) deep under the keep, stamped into the world by design/castle_trials.py, which
    also continues this spiral down to it. (The old drop-shaft farm, chamber() + farm() below, is no longer built: the
    user found floating spawners not vanilla-looking.)"""
    s = spiral(w, C, gy, bottom_feet=w.ymin + 1)
    f = fireplace(w, C, gy)
    return dict(fireplace=f, spiral=s)
