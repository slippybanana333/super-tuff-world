"""v2 working features (all vanilla survival mechanics, 1.21.x):
iron farm (3 villagers + 1 zombie, panic method), crop field with button water-flush harvest, observer/piston
sugar cane farm with a bouncing hopper minecart, orchard honey station, slum fighting pit, thieves' guild +
smugglers' tunnel to a hidden wild cave + a branch up into the inn cellar.

Run BEFORE cityint.build (so the interior furnisher avoids these cells).
Every redstone part is saved in its resting state (WorldEdit pastes without block updates).
"""
import math
from nbtlib import tag
from mc import stairs, slab
import furn as F
from furn import item, book, pick
import cityint as CI

AIR = "air"
LADDER = "ladder[facing={},waterlogged=false]"
INFO = {}

def box(w, x0, y0, z0, x1, y1, z1, b):
    w.box(x0, y0, z0, x1, y1, z1, b)

def hollow(w, x0, y0, z0, x1, y1, z1, shell, inner=AIR):
    box(w, x0, y0, z0, x1, y1, z1, shell)
    box(w, x0 + 1, y0 + 1, z0 + 1, x1 - 1, y1 - 1, z1 - 1, inner)

def wtorch(w, x, y, z, facing, soul=False):
    w.set(x, y, z, f"{'soul_' if soul else ''}wall_torch[facing={facing}]")

def wsign(w, x, y, z, facing, lines, wood="spruce"):
    F.sign(w, x, y, z, facing, lines, wood)

def villager(w, x, y, z, ptype="desert"):
    w.ents.append((x, y, z, "minecraft:villager", {
        "VillagerData": tag.Compound({"level": tag.Int(1), "profession": tag.String("minecraft:none"),
                                      "type": tag.String(f"minecraft:{ptype}")}),
        "PersistenceRequired": tag.Byte(1), "CanPickUpLoot": tag.Byte(0)}))

# =========================================================================== IRON FARM
def iron_farm(w, cx=300, cz=134):
    """Chamber in the rock under the north avenue. Platform floor y=P=5 (golem feet 6), 18x18 cells x cx-9..cx+8,
    z cz-9..cz+8, water sources on the outer ring push golems to a 2x2 hole (x cx-1..cx, z cz-1..cz) -> they fall
    into a pit: lava at y=4 held by crimson wall signs at y=3, hoppers at y=1 -> chests at y=0 (collection room).
    Villager pod (beds at y=b=10) above the hole; zombie in its own cell; they see each other through a 1-high
    gap at eye level (y=12) that neither can walk through. Viewing gallery south (z cz+10..), out of the +-8
    golem spawn range."""
    P, b = 5, 10
    X0, X1, Z0, Z1 = cx - 9, cx + 8, cz - 9, cz + 8
    # rock shell + chamber
    box(w, X0 - 2, -2, Z0 - 2, X1 + 2, 16, Z1 + 2, "polished_andesite")
    box(w, X0 - 1, -1, Z0 - 1, X1 + 1, 15, Z1 + 1, "stone_bricks")
    box(w, X0, P, Z0, X1, P, Z1, "smooth_stone")                  # platform floor
    box(w, X0, P + 1, Z0, X1, 13, Z1, AIR)                        # chamber y 6..13
    box(w, X0, 14, Z0, X1, 14, Z1, "stone_bricks")                 # ceiling
    for x in range(X0 + 2, X1, 5):
        for z in range(Z0 + 2, Z1, 5):
            w.set(x, 14, z, "ochre_froglight[axis=y]")
    # water ring (sources) on the outer cells
    for x in range(X0, X1 + 1):
        for z in range(Z0, Z1 + 1):
            if x in (X0, X1) or z in (Z0, Z1):
                w.set(x, P + 1, z, "water[level=0]")
    hx, hz = cx - 1, cz - 1
    # collection room below the pit: floor y=-1, air y 0..1, ceiling y=2
    box(w, hx - 4, -1, hz - 2, hx + 5, 2, hz + 14, "stone_bricks")
    box(w, hx - 3, 0, hz - 1, hx + 4, 1, hz + 13, AIR)
    # the kill pit under the 2x2 hole: hoppers y=1, golem feet y=2, crimson wall signs y=3, lava y=4, hole y=5
    box(w, hx - 1, 1, hz - 1, hx + 2, P, hz + 2, "stone_bricks")
    box(w, hx, 2, hz, hx + 1, P, hz + 1, AIR)
    box(w, hx - 1, P, hz - 1, hx + 2, P, hz + 2, "stone_bricks"); box(w, hx, P, hz, hx + 1, P, hz + 1, AIR)
    for (x, z) in ((hx, hz), (hx + 1, hz), (hx, hz + 1), (hx + 1, hz + 1)):
        w.set(x, 1, z, "hopper[enabled=true,facing=down]")
        w.be[(x, 1, z)] = ("minecraft:hopper", {"Items": tag.List[tag.Compound]([]), "TransferCooldown": tag.Int(0)})
        w.set(x, 4, z, "lava[level=0]")
        F.sign(w, x, 3, z, "south" if z == hz else "north", ["", "", "", ""], "crimson")   # on the pit's N / S wall
        # signs in the hole itself (y=P) keep the platform water at y=P+1 out of the pit (water can't enter a sign),
        # golems fall straight through them (no collision)
        F.sign(w, x, P, z, "south" if z == hz else "north", ["", "", "", ""], "crimson")
    F.double_chest(w, hx, 0, hz, "north", "east", [], [], 0)
    F.double_chest(w, hx, 0, hz + 1, "south", "east", [], [], 1)
    for (x, z) in ((hx - 2, hz + 3), (hx + 3, hz + 3), (hx - 2, hz + 9), (hx + 3, hz + 9)):
        F.hang_lantern(w, x, 2, z, chain=0)
    wsign(w, hx + 2, 1, hz + 13, "north", ["IRON WORKS", "collection", "iron + poppies", "empty me often"])
    # villager pod (beds y=b, floor y=b-1 glass), separator column at x=cx, zombie cell at x=cx+1
    G = "glass"
    box(w, cx - 3, b - 1, cz - 2, cx + 2, b + 3, cz + 2, G)
    box(w, cx - 2, b, cz - 1, cx - 1, b + 2, cz + 1, AIR)         # villager space
    for z in (cz - 1, cz, cz + 1):
        F.bed(w, cx - 2, b, z, "east", "white")
        villager(w, cx - 1 + 0.5, b + 0.5625, z + 0.5, ["desert", "plains", "savanna"][z - cz + 1])
        w.set(cx, b + 2, z, AIR)                                   # the eye-level gap (1 high: nobody fits)
    w.set(cx + 1, b + 1, cz, AIR); w.set(cx + 1, b + 2, cz, AIR)  # zombie cell (floor y=b glass)
    w.ents.append((cx + 1.5, b + 1, cz + 0.5, "minecraft:zombie", {
        "CustomName": tag.String("Grumbles"), "CustomNameVisible": tag.Byte(1), "PersistenceRequired": tag.Byte(1),
        "IsBaby": tag.Byte(0), "CanPickUpLoot": tag.Byte(0), "CanBreakDoors": tag.Byte(0)}))
    # viewing gallery (feet y=6) behind a glass wall at z=Z1+1, out of golem range (z >= cz+10)
    gz0, gz1 = Z1 + 2, Z1 + 4
    box(w, cx - 9, P - 1, gz0 - 1, cx + 9, P + 5, gz1 + 1, "stone_bricks")
    box(w, cx - 8, P + 1, gz0, cx + 8, P + 3, gz1, AIR)
    box(w, cx - 8, P, gz0, cx + 8, P, gz1, "polished_andesite")
    for x in range(cx - 7, cx + 8):
        for y in (P + 1, P + 2, P + 3):
            w.set(x, y, Z1 + 1, "glass")
    for x in range(cx - 6, cx + 7, 4):
        F.hang_lantern(w, x, P + 4, gz1, chain=0)
    F.chair(w, cx - 3, P + 1, gz1, "north", "spruce"); F.chair(w, cx - 2, P + 1, gz1, "north", "spruce")
    F.chair(w, cx + 2, P + 1, gz1, "north", "spruce"); F.chair(w, cx + 3, P + 1, gz1, "north", "spruce")
    wsign(w, cx, P + 2, gz1 + 1, "north", ["MESA IRON WORKS", "3 villagers + Grumbles", "golems -> lava -> chests", "do NOT free the zombie"])
    # ladder gallery -> collection room (5 down) at the gallery's west end, corridor east into the room
    lx, lz = cx - 8, gz1
    box(w, lx, 0, lz, hx - 4, 1, lz, AIR)
    box(w, lx, -1, lz, hx - 4, -1, lz, "polished_andesite")
    for y in range(0, P + 2):
        w.set(lx, y, lz, LADDER.format("north"))                   # backed by the rock / wall at z = lz+1
    for y in range(-1, P + 3):
        if w.get(lx, y, lz + 1) == AIR:
            w.set(lx, y, lz + 1, "stone_bricks")
    # staircase from the gallery's east end (feet y=6) straight up east to the street (feet y=21), z = gz0..gz0+1
    sz0, sz1 = gz0, gz0 + 1
    for i in range(16):
        x = cx + 9 + i                                             # step i at feet y = 6 + i
        fy = P + 1 + i
        for z in (sz0, sz1):
            box(w, x, fy, z, x, fy + 3, z, AIR)
            w.set(x, fy - 1, z, stairs("stone_brick", "east") if i > 0 else "polished_andesite")
            if fy + 4 < 20:
                w.set(x, fy + 4, z, "stone_bricks")
        for z in (sz0 - 1, sz1 + 1):
            for y in range(fy - 1, min(fy + 4, 20)):
                w.set(x, y, z, "stone_bricks")
        if i % 4 == 2 and fy + 2 < 20:
            wtorch(w, x, fy + 2, sz0, "south")
        if fy + 3 >= 21:                                           # open trench at the top: rails on the sides
            for z in (sz0 - 1, sz1 + 1):
                if w.get(x, 21, z) == AIR:
                    w.set(x, 21, z, "stone_brick_wall[east=low,north=none,south=none,up=true,waterlogged=false,west=low]")
    # street kiosk at the top: arch + sign + roof
    xt = cx + 9 + 15
    for z in (sz0 - 1, sz1 + 1):
        for y in range(21, 25):
            w.set(xt + 1, y, z, "chiseled_stone_bricks" if y == 24 else "stone_bricks")
    for z in range(sz0 - 1, sz1 + 2):
        w.set(xt + 1, 25, z, slab("stone_brick"))
        w.set(xt - 1, 24, z, "stone_bricks"); w.set(xt, 24, z, "stone_bricks")
    INFO["iron_farm"] = dict(centre=(cx, cz), platform_y=P, beds_y=b, entrance=(xt, 21, (sz0 + sz1) // 2),
                             gallery=(cx, P + 1, gz0), chests=(hx, 0, hz))

# =========================================================================== CROP FLUSH + SUGAR CANE
CROPS = ["wheat[age=7]", "carrots[age=7]", "potatoes[age=7]", "beetroots[age=3]"]
def farms(w, rect, gy):
    """Farms plot [238,137,259,149]: crop field x 238..252 (button flush), sugar cane x 254..258."""
    x0, z0, x1, z1 = rect
    fx1 = x0 + 14                                       # 252: east curb of the crop field
    box(w, x0, gy + 1, z0, x1, gy + 8, z1, AIR)
    box(w, x0, gy, z0, x1, gy, z1, "coarse_dirt")
    # ---- crop field: dispensers north (z0) and south (z1) rows, hoppers z0+6, embedded water z0+3 / z0+9
    zh = z0 + 6
    for x in range(x0, fx1 + 1):
        for z in range(z0, z1 + 1):
            edge = x in (x0, fx1) or z in (z0, z1)
            if edge:
                w.set(x, gy, z, "stripped_spruce_log[axis=x]" if z in (z0, z1) else "stripped_spruce_log[axis=z]")
                if x in (x0, fx1):
                    w.set(x, gy + 1, z, "stripped_spruce_log[axis=z]")
                continue
            if z == zh:
                w.set(x, gy, z, "hopper[enabled=true,facing=west]")
                w.be[(x, gy, z)] = ("minecraft:hopper", {"Items": tag.List[tag.Compound]([]), "TransferCooldown": tag.Int(0)})
            elif z in (z0 + 3, z0 + 9):
                w.set(x, gy, z, "water[level=0]")
            else:
                w.set(x, gy, z, "farmland[moisture=7]")
                w.set(x, gy + 1, z, CROPS[(z - z0) // 3 % 4])
    for zr, fac, zb in ((z0, "south", z0 - 1), (z1, "north", z1 + 1)):
        for x in range(x0 + 1, fx1):
            w.set(x, gy + 1, zr, f"dispenser[facing={fac},triggered=false]")
            w.be[(x, gy + 1, zr)] = ("minecraft:dispenser", {"Items": F.items_nbt([("water_bucket", 1)], 9, 0)})
            ew = "side"
            w.set(x, gy + 2, zr, f"redstone_wire[east={'side' if x < fx1 - 1 else 'none'},north={'side' if (x == (x0 + fx1) // 2 and zr == z0) else 'none'},"
                                 f"power=0,south={'side' if (x == (x0 + fx1) // 2 and zr == z1) else 'none'},west={'side' if x > x0 + 1 else 'none'}]")
        bx = (x0 + fx1) // 2
        w.set(bx, gy + 1, zb, "stone_bricks"); w.set(bx, gy + 2, zb, "stone_bricks")
        bz = zb - 1 if zr == z0 else zb + 1
        w.set(bx, gy + 2, bz, f"stone_button[face=wall,facing={'north' if zr == z0 else 'south'},powered=false]")
        F.sign(w, bx + 1, gy + 2, bz, "north" if zr == z0 else "south", ["HARVEST", "press: flush", "press again:", "water back"])
        w.set(bx + 1, gy + 1, bz, "stone_bricks"); w.set(bx + 1, gy + 2, zb, "stone_bricks")
    # hopper line (west) -> through the curb -> barrel outside the field
    w.set(x0, gy, zh, "hopper[enabled=true,facing=west]")
    w.be[(x0, gy, zh)] = ("minecraft:hopper", {"Items": tag.List[tag.Compound]([]), "TransferCooldown": tag.Int(0)})
    F.chest(w, x0 - 1, gy, zh, "up", [], kind="barrel")
    w.set(x0 - 1, gy + 1, zh, AIR)
    F.chest(w, x0 - 1, gy + 1, z0 + 2, "west", [("wheat_seeds", 40), ("carrot", 24), ("potato", 24), ("beetroot_seeds", 30),
                                                 ("bone_meal", 32), ("stone_hoe", 1), ("iron_hoe", 1)], kind="barrel")
    # ---- sugar cane (rows along z): water x=254, cane x=255 on dirt (raised: rail tunnel under it), pistons x=256
    W_, Cx, Px = fx1 + 2, fx1 + 3, fx1 + 4          # 254, 255, 256
    za, zb_ = z0 + 1, z1 - 1                       # cane z 138..148
    L = gy + 2                                     # soil level
    for z in range(z0, z1 + 1):
        box(w, W_ - 1, gy + 1, z, Px + 1, gy + 1, z, "stone_bricks")
        w.set(W_ - 1, L, z, "stone_bricks"); w.set(W_ - 1, L + 1, z, "stone_bricks"); w.set(W_, L, z, "water[level=0]" if za <= z <= zb_ else "stone_bricks")
        w.set(Cx, L, z, "dirt" if za <= z <= zb_ else "stone_bricks")
        w.set(Px, L, z, "stone_bricks"); w.set(Px + 1, L, z, "stone_bricks")
        if za <= z <= zb_:
            w.set(Cx, L + 1, z, "sugar_cane[age=0]"); w.set(Cx, L + 2, z, "sugar_cane[age=0]")
            w.set(Px, L + 1, z, "stone_bricks")
            w.set(Px, L + 2, z, "piston[extended=false,facing=west]")
            w.set(Px, L + 3, z, "stone_bricks")
            w.set(Px, L + 4, z, f"redstone_wire[east=none,north={'side' if z > za else 'none'},power=0,south={'side' if z < zb_ else 'none'},west=up]")
            w.set(Cx, L + 4, z, "observer[facing=down,powered=false]")
            w.set(Cx, L + 5, z, f"redstone_wire[east=side,north={'side' if z > za else 'none'},power=0,south={'side' if z < zb_ else 'none'},west=none]")
    # rail tunnel under the dirt (x=Cx, y gy+1), stops at both ends, powered rails on redstone blocks
    for z in range(za - 1, zb_ + 2):
        w.set(Cx, gy + 1, z, AIR); w.set(Cx, gy, z, "stone_bricks")
    w.set(Cx, gy + 1, za - 1, "stone_bricks"); w.set(Cx, gy + 1, zb_ + 1, "stone_bricks")
    for z in range(za, zb_ + 1):
        end = z in (za, zb_)
        w.set(Cx, gy, z, "redstone_block" if end else "stone_bricks")
        w.set(Cx, gy + 1, z, "powered_rail[powered=true,shape=north_south,waterlogged=false]" if end else "rail[shape=north_south,waterlogged=false]")
    zm = (za + zb_) // 2
    w.set(Cx, gy, zm, "hopper[enabled=true,facing=east]")
    w.be[(Cx, gy, zm)] = ("minecraft:hopper", {"Items": tag.List[tag.Compound]([]), "TransferCooldown": tag.Int(0)})
    w.set(Px, gy, zm, "hopper[enabled=true,facing=east]")
    w.be[(Px, gy, zm)] = ("minecraft:hopper", {"Items": tag.List[tag.Compound]([]), "TransferCooldown": tag.Int(0)})
    F.chest(w, Px + 1, gy, zm, "up", [], kind="barrel")
    w.set(Px + 1, gy + 1, zm, AIR); w.set(Px + 1, L, zm, "stone_bricks")
    w.ents.append((Cx + 0.5, gy + 1.0625, za + 0.5, "minecraft:hopper_minecart", {"Enabled": tag.Byte(1), "Items": tag.List[tag.Compound]([])}))
    F.sign(w, Px + 2, gy + 2, zm, "east", ["SUGAR CANE", "automatic", "collects in", "the barrel below"])
    INFO["farms"] = dict(buttons=[((x0 + fx1) // 2, gy + 2, z0 - 2), ((x0 + fx1) // 2, gy + 2, z1 + 2)], crop_barrel=(x0 - 1, gy, zh),
                         cane_barrel=(Px + 1, gy, zm), cart=(Cx, gy + 1, za))

# =========================================================================== ORCHARD HONEY STATION
def honey(w, rect, gy):
    x0, z0, x1, z1 = rect
    hives = []
    for i in range(3):
        x, z = x0 + 2 + 5 * i, z0 + 1
        w.set(x, gy, z, "campfire[facing=south,lit=true,signal_fire=false,waterlogged=false]")
        lvl = 5 if i != 1 else 3
        w.set(x, gy + 1, z, f"beehive[facing=south,honey_level={lvl}]")
        bees = [tag.Compound({"entity_data": tag.Compound({"id": tag.String("minecraft:bee")}),
                              "ticks_in_hive": tag.Int(0), "min_ticks_in_hive": tag.Int(600)}) for _ in range(2)]
        w.be[(x, gy + 1, z)] = ("minecraft:beehive", {"bees": tag.List[tag.Compound](bees)})
        hives.append((x, gy + 1, z))
    # flowers on the free grass
    fl = ["poppy", "dandelion", "cornflower", "oxeye_daisy", "azure_bluet", "allium"]
    for x in range(x0 + 1, x1):
        for z in range(z0 + 2, z1):
            if w.get(x, gy, z).startswith("grass_block") and w.get(x, gy + 1, z) == AIR and (x * 7 + z * 3) % 4 == 0:
                w.set(x, gy + 1, z, fl[(x + z) % len(fl)])
    # station: counter + chest + dispenser bottler on the middle hive (button)
    sx, sz = x0, z0 + 3
    F.chest(w, x0 + 1, gy + 1, z1 - 1, "east", [("glass_bottle", 32), ("shears", 2), ("honey_bottle", 3), ("honeycomb", 7),
                                                 ("campfire", 1), ("candle", 6)], kind="chest")
    w.set(x0, gy + 1, z1 - 1, "stripped_acacia_log[axis=y]"); w.set(x0, gy + 2, z1 - 1, "stripped_acacia_log[axis=y]")
    F.sign(w, x0 + 1, gy + 2, z1 - 1, "east", ["HONEY STATION", "bottles + shears", "in the chest", "campfires calm bees"])
    INFO["honey"] = dict(hives=hives)

# =========================================================================== FIGHTING PIT
def free_spot(w, cands, wx, wz, h=5):
    """first candidate (x0, z0) whose wx*wz footprint is open ground (solid y0, air y1..h)."""
    for (x0, z0) in cands:
        if all(w.get(x, 0, z) != AIR and w.get(x, 0, z) not in ("water[level=0]",) and all(w.get(x, y, z) == AIR for y in range(1, h + 1))
               for x in range(x0, x0 + wx) for z in range(z0, z0 + wz)):
            return (x0, z0)
    return None

UPHILL = {(0, -1): "north", (0, 1): "south", (1, 0): "east", (-1, 0): "west"}

def fight_pit(w, cx=209, cz=95):
    """Sunken 15x15 sand pit (feet y=-2, 3 below the street), rim fence, 3 tiers of benches (rings 9-11),
    4 flat aisles, red (NW) + blue (SE) corner rooms under the stands with lever-operated iron doors."""
    x0, z0, x1, z1 = cx - 7, cz - 7, cx + 7, cz + 7
    box(w, cx - 12, 1, cz - 12, cx + 12, 8, cz + 12, AIR)
    box(w, cx - 12, -4, cz - 12, cx + 12, -1, cz + 12, "red_sandstone")
    box(w, cx - 12, 0, cz - 12, cx + 12, 0, cz + 12, "packed_mud")
    box(w, x0 - 1, -3, z0 - 1, x1 + 1, 0, z1 + 1, "mud_bricks")           # pit walls (ring 8)
    box(w, x0, -2, z0, x1, 0, z1, AIR)
    box(w, x0, -3, z0, x1, -3, z1, "sand")
    for x in range(x0 - 1, x1 + 2):
        for z in range(z0 - 1, z1 + 2):
            if max(abs(x - cx), abs(z - cz)) == 8:
                w.set(x, 1, z, "spruce_fence[east=false,north=false,south=false,west=false,waterlogged=false]")
    for t in range(3):                                                    # benches: ring 9 + t, seat at y = t + 1
        ring = 9 + t
        for x in range(cx - ring, cx + ring + 1):
            for z in range(cz - ring, cz + ring + 1):
                if max(abs(x - cx), abs(z - cz)) != ring:
                    continue
                for y in range(0, t + 1):
                    w.set(x, y, z, "mud_bricks")
                corner = abs(x - cx) == ring and abs(z - cz) == ring
                back = "north" if z < cz - 8 else "south" if z > cz + 8 else "west" if x < cx else "east"
                w.set(x, t + 1, z, slab("mud_brick") if corner else stairs("spruce", back))   # backrest away from the pit
    for (dx, dz) in UPHILL:                                               # flat aisles to the rim
        for k in range(9, 13):
            x, z = cx + dx * k, cz + dz * k
            for side in (-1, 0, 1):
                xx, zz = x + side * dz, z + side * dx
                box(w, xx, 1, zz, xx, 5, zz, AIR); w.set(xx, 0, zz, "packed_mud")
    for (dx, dz) in UPHILL:                                               # gap in the rim fence at each aisle
        w.set(cx + dx * 8, 1, cz + dz * 8, AIR)
    rooms = []
    for (col, s_) in (("red", -1), ("blue", 1)):
        # room interior 5x5 at feet -2..-1 (floor -3), offset diagonally from the pit corner
        rx = x0 - 6 if s_ < 0 else x1 + 2
        rz = z0 - 6 if s_ < 0 else z1 + 2
        hollow(w, rx - 1, -4, rz - 1, rx + 5, 0, rz + 5, "mud_bricks")
        box(w, rx, -3, rz, rx + 4, -3, rz + 4, "packed_mud")
        F.carpet(w, rx + 1, rz + 1, rx + 3, rz + 3, -2, col)
        # door in the pit wall + L passage: pit wall at x = x0-1 (red) / x1+1 (blue)
        if s_ < 0:
            dx_, dz_, df, tx = x0 - 1, z0 + 1, "west", x0 - 2
        else:
            dx_, dz_, df, tx = x1 + 1, z1 - 1, "east", x1 + 2
        cells = [(tx, z) for z in range(min(rz + 2, dz_), max(rz + 2, dz_) + 1)] + \
                [(x, rz + 2) for x in range(min(tx, rx + 2), max(tx, rx + 2) + 1)]
        for (x, z) in cells:
            w.set(x, -3, z, "packed_mud"); w.set(x, -2, z, AIR); w.set(x, -1, z, AIR)
        w.set(dx_, -2, dz_, f"iron_door[facing={df},half=lower,hinge=left,open=false,powered=false]")
        w.set(dx_, -1, dz_, f"iron_door[facing={df},half=upper,hinge=left,open=false,powered=false]")
        # levers on both faces of the wall block beside the door's upper half (either lever opens it)
        lz = dz_ + (1 if s_ < 0 else -1)
        w.set(dx_, -1, lz, "mud_bricks")
        out = -1 if s_ < 0 else 1                                       # room side in x
        w.set(dx_ + out, -1, lz, f"lever[face=wall,facing={'west' if s_ < 0 else 'east'},powered=false]")
        w.set(dx_ - out, -1, lz, f"lever[face=wall,facing={'east' if s_ < 0 else 'west'},powered=false]")
        if w.get(dx_ + out, -2, lz) == AIR:
            w.set(dx_ + out, -2, lz, "mud_bricks")
        # weapon rack (armour stand) + chest + grindstone + light
        far = rz + 4 if s_ < 0 else rz
        F.armor_stand(w, rx + 1, -2, far, 0.0 if s_ < 0 else 180.0, {"mainhand": item("iron_sword"), "offhand": item("shield"),
                      "chest": item("leather_chestplate", 1, {"minecraft:dyed_color": 0xB02E26 if col == "red" else 0x3C44AA})})
        F.chest(w, rx + 3, -2, far, "north" if s_ < 0 else "south",
                [("wooden_sword", 2), ("stone_sword", 2), ("iron_sword", 1), ("shield", 2), ("bread", 8), ("leather_helmet", 2),
                 ("potion", 2, {"minecraft:potion_contents": {"potion": "minecraft:healing"}}), (f"{col}_banner", 1), ("cooked_beef", 5)])
        w.set(rx + 4, -2, far, "grindstone[face=floor,facing=north]")
        F.hang_lantern(w, rx + 2, 0, rz + 2, chain=0)
        # stair up to the street on the room's outer side (3 steps + landing)
        step = -1 if s_ < 0 else 1
        ux = rx + 2; zw = rz - 1 if s_ < 0 else rz + 5                  # the room's outer wall row
        for k in range(4):
            z = zw + step * k
            fy = -2 + k                                                   # feet y on this step
            box(w, ux, fy, z, ux, fy + 3, z, AIR)
            w.set(ux, fy - 1, z, stairs("mud_brick", UPHILL[(0, step)]) if k < 3 else "packed_mud")
            for xx in (ux - 1, ux + 1):
                for y in range(fy - 1, fy + 2):
                    if y <= 0:
                        w.set(xx, y, z, "mud_bricks")
        rooms.append((col, rx, rz))
    # bookmaker booth: nearest open 7x5 spot just outside the stands, on the junk-market (south-east) side
    cands = [(cx + dx, cz + dz) for d in range(13, 24) for (dx, dz) in ((d, 3), (d, -7), (3, d), (-9, d), (-d - 6, 3), (3, -d - 4))]
    spot = free_spot(w, cands, 7, 5)
    booth = None
    if spot:
        bx0, bz0 = spot
        hollow(w, bx0, 0, bz0, bx0 + 6, 4, bz0 + 4, "spruce_planks")
        box(w, bx0 + 1, 0, bz0 + 1, bx0 + 5, 0, bz0 + 3, "spruce_planks")
        for x in range(bx0 + 1, bx0 + 6):
            w.set(x, 2, bz0, AIR)                                         # serving hatch over a counter
            w.set(x, 1, bz0, "spruce_slab[type=top,waterlogged=false]")
        w.set(bx0 + 3, 1, bz0 + 4, "spruce_door[facing=south,half=lower,hinge=left,open=false,powered=false]")
        w.set(bx0 + 3, 2, bz0 + 4, "spruce_door[facing=south,half=upper,hinge=left,open=false,powered=false]")
        F.chest(w, bx0 + 1, 1, bz0 + 3, "north", [("emerald", 37), ("gold_nugget", 52), ("paper", 30), ("writable_book", 1),
                book("Bets", "the Bookie", ["Red: Big Hal (2 to 1)\nBlue: the Mule (3 to 1)\n\nNo refunds.",
                                             "Owed: Sef 4 em.\nOwed: Tomas 1 em.\nNEVER take bets from the guards."])])
        w.set(bx0 + 5, 1, bz0 + 3, "crafting_table")
        F.hang_lantern(w, bx0 + 3, 4, bz0 + 2, chain=0)
        board = [["FIGHT NIGHT", "every Saturday", "", ""], ["RED CORNER", "Big Hal", "odds 2 : 1", ""],
                 ["BLUE CORNER", "the Mule", "odds 3 : 1", ""], ["RULES", "no potions", "no bows", "loser pays"]]
        for i, ln in enumerate(board):                                    # betting board above the hatch
            F.sign(w, bx0 + 1 + i + (i > 1), 3, bz0 - 1, "north", ln)
        booth = (bx0 + 3, 1, bz0 + 5)
    INFO["fight_pit"] = dict(centre=(cx, -2, cz), rooms=rooms, booth=booth)

# =========================================================================== THIEVES' GUILD + TUNNELS
def tunnel(w, path, y=-3, every=7):
    """2-high tunnel (feet y, head y+1) through waypoints (axis-aligned legs). Floor y-1, ceiling y+2 made solid
    and non-falling. A wall torch at head height every `every` cells (on a solid side wall)."""
    cells = []
    for (a, b) in zip(path, path[1:]):
        (xa, za), (xb, zb) = a, b
        dx = (xb > xa) - (xb < xa); dz = (zb > za) - (zb < za)
        x, z = xa, za
        while True:
            if not cells or cells[-1] != (x, z):
                cells.append((x, z))
            if (x, z) == (xb, zb):
                break
            x += dx; z += dz
    for (x, z) in cells:
        if w.get(x, y - 1, z) == AIR:
            w.set(x, y - 1, z, "packed_mud")
        w.set(x, y, z, AIR); w.set(x, y + 1, z, AIR)
        if w.get(x, y + 2, z).split("[")[0] in ("air", "sand", "red_sand", "gravel", "water"):
            w.set(x, y + 2, z, "red_sandstone")
    for i, (x, z) in enumerate(cells):
        if i % every != every // 2:
            continue
        for d, (ox, oz) in (("west", (1, 0)), ("east", (-1, 0)), ("north", (0, 1)), ("south", (0, -1))):
            if (x + ox, z + oz) not in cells and w.get(x + ox, y + 1, z + oz) not in (AIR,):
                w.set(x, y + 1, z, f"wall_torch[facing={d}]")
                break
    return cells

def guild(w, city):
    """Under a slum shack near the inn's angle. 2-high rooms at y -3..-2 (ceiling y=-1 sandstone, so the sand surface
    never falls). Entrance: a closed spruce trapdoor in the shack floor between barrels ('the barrel lid'), ladder down."""
    C = 300
    inn = next(b for b in city.BLD if b.get("label", "").startswith("Inn") and b["parts"])
    ix0, iz0, ix1, iz1 = inn["parts"][0]["rect"]
    a_inn = math.atan2((iz0 + iz1) / 2 - C, (ix0 + ix1) / 2 - C)
    best = None
    for b in city.BLD:
        if b["kind"] != "slum" or "stilt" in b["label"] or "lean" in b["label"]:
            continue
        x0, z0, x1, z1 = b["rect"]
        cxx, czz = (x0 + x1) / 2, (z0 + z1) / 2
        r = math.hypot(cxx - C, czz - C); a = math.atan2(czz - C, cxx - C)
        if 188 < r < 202 and x1 - x0 >= 4 and z1 - z0 >= 4:
            sc = abs(a - a_inn) * 200 + r
            if best is None or sc < best[0]:
                best = (sc, b)
    sh = best[1]
    sx0, sz0, sx1, sz1 = sh["rect"]; gy = sh["parts"][0]["gy"]
    door = CI.edge_mid(sh["rect"], sh["front"])
    corners = [(sx0 + 1, sz0 + 1), (sx1 - 1, sz0 + 1), (sx0 + 1, sz1 - 1), (sx1 - 1, sz1 - 1)]
    tx, tz = max(corners, key=lambda c: abs(c[0] - door[0]) + abs(c[1] - door[1]))
    gx0, gz0 = tx - 6, tz - 4
    gx1, gz1 = gx0 + 12, gz0 + 8
    box(w, gx0 - 1, -4, gz0 - 1, gx1 + 1, -1, gz1 + 1, "red_sandstone")
    box(w, gx0, -4, gz0, gx1, -4, gz1, "spruce_planks")
    box(w, gx0, -3, gz0, gx1, -2, gz1, AIR)
    # entrance: trapdoor (shack floor) + ladder on a sandstone pillar east of it
    w.set(tx, gy, tz, "spruce_trapdoor[facing=north,half=top,open=false,powered=false,waterlogged=false]")
    for y in range(-3, gy):
        w.set(tx, y, tz, LADDER.format("west"))
        w.set(tx + 1, y, tz, "red_sandstone")
    for (bx, bz) in ((tx, tz + (1 if tz == sz0 + 1 else -1)), (tx + (1 if tx == sx0 + 1 else -1), tz)):
        if w.get(bx, gy + 1, bz) == AIR:
            F.chest(w, bx, gy + 1, bz, "up", pick("meagre", 3, bx * 7 + bz), kind="barrel")
    # meeting table
    mx, mz = gx0 + 4, gz0 + 4
    for x in range(mx - 1, mx + 2):
        w.set(x, -3, mz, "dark_oak_fence[east=false,north=false,south=false,west=false,waterlogged=false]")
        w.set(x, -2, mz, "dark_oak_pressure_plate[powered=false]")
        F.chair(w, x, -3, mz - 1, "south", "dark_oak"); F.chair(w, x, -3, mz + 1, "north", "dark_oak")
    F.chair(w, mx - 2, -3, mz, "east", "dark_oak")
    F.lectern(w, gx0, -3, mz + 2, "east", book("Ledger", "the Fox", [
        "Inn job: Thursday. The cellar wall panels open from our side. Close both panels and crouch through.",
        "Fence takes 30 percent.\nDo NOT touch the mayor's treasury. Six levers, and nobody knows the order. Yet.",
        "The cave past the slums is ours. Boats leave at new moon."]))
    # the fence: counter of top slabs, chest of fenced goods behind it, sign on the west wall
    for z in range(gz0, gz0 + 3):
        w.set(gx0 + 1, -3, z, "spruce_slab[type=top,waterlogged=false]")
    F.chest(w, gx0, -3, gz0 + 1, "east", [("gold_ingot", 6), ("emerald", 23), ("diamond", 2), ("golden_apple", 1), ("clock", 2),
                                          ("compass", 1), ("amethyst_shard", 9), ("name_tag", 2), ("saddle", 1), ("spyglass", 1)])
    F.sign(w, gx0, -2, gz0 + 2, "east", ["THE FENCE", "no questions", "30 percent", ""])
    # bunks along the south wall
    for i, x in enumerate(range(gx0 + 6, gx1 - 1, 2)):
        F.bed(w, x, -3, gz1 - 1, "south", ["black", "gray", "brown"][i % 3])
        F.chest(w, x + 1, -3, gz1, "north", pick("meagre", 4, x), kind="barrel")
    # training: targets + hay dummies on the east wall, a leather-clad dummy
    for z in range(gz0 + 1, gz0 + 5, 2):
        w.set(gx1, -2, z, "target[power=0]"); w.set(gx1, -3, z, "hay_block[axis=y]")
    F.armor_stand(w, gx1 - 1, -3, gz0 + 6, 90.0, {"head": item("leather_helmet"), "chest": item("leather_chestplate")})
    # loot room north of the hall
    lx0, lz0 = gx0 + 1, gz0 - 5
    hollow(w, lx0 - 1, -4, lz0 - 1, lx0 + 6, -1, lz0 + 4, "red_sandstone")
    box(w, lx0, -4, lz0, lx0 + 5, -4, lz0 + 3, "spruce_planks")
    w.set(lx0 + 2, -3, gz0 - 1, "spruce_door[facing=south,half=lower,hinge=left,open=false,powered=false]")
    w.set(lx0 + 2, -2, gz0 - 1, "spruce_door[facing=south,half=upper,hinge=left,open=false,powered=false]")
    loot = [[("emerald", 41), ("gold_ingot", 17), ("gold_nugget", 64), ("diamond", 4), ("amethyst_shard", 14)],
            [("golden_carrot", 12), ("golden_apple", 2), ("clock", 3), ("compass", 2), ("music_disc_otherside", 1)],
            [("enchanted_book", 1, {"minecraft:stored_enchantments": {"minecraft:silk_touch": 1}}), ("diamond_pickaxe", 1), ("iron_ingot", 22), ("saddle", 2), ("lead", 4)],
            [("candle", 12), ("white_candle", 8), ("gold_block", 1), ("emerald_block", 1), ("nautilus_shell", 2), ("lapis_lazuli", 30)]]
    for i, it in enumerate(loot):
        x = lx0 + (i % 2) * 5; z = lz0 + (i // 2) * 3
        F.chest(w, x, -3, z, "east" if x == lx0 else "west", it)
    w.set(lx0 + 2, -2, lz0, "wall_torch[facing=south]")
    for x in (gx0 + 5, gx0 + 9):
        w.set(x, -2, gz0, "wall_torch[facing=south]")
    w.set(gx0 + 3, -2, gz1, "wall_torch[facing=north]")
    INFO["guild"] = dict(shack=sh["label"], shack_rect=sh["rect"], trapdoor=(tx, gy, tz), hall=(gx0, gz0, gx1, gz1))
    return (gx0, gz0, gx1, gz1), inn

def smugglers(w, city, hall, inn):
    gx0, gz0, gx1, gz1 = hall
    C = 300
    hx, hz = (gx0 + gx1) // 2, (gz0 + gz1) // 2
    a = math.atan2(hz - C, hx - C)
    tgt = None
    for r in range(262, 299):
        x, z = round(C + r * math.cos(a)), round(C + r * math.sin(a))
        if 5 < x < 594 and 5 < z < 594 and all(city.H[x + dx, z + dz] >= 16 for dx in range(-4, 5) for dz in range(-4, 5)):
            tgt = (x, z); break
    if tgt is None:                                   # no ridge there: raise a rocky knoll for the cave
        x, z = round(C + 272 * math.cos(a)), round(C + 272 * math.sin(a))
        for dx in range(-8, 9):
            for dz in range(-8, 9):
                for y in range(1, 9 - int(math.hypot(dx, dz) * 0.8) + 1):
                    w.set(x + dx, y, z + dz, ["terracotta", "orange_terracotta", "red_terracotta"][(y + dx) % 3])
        tgt = (x, z)
    cx, cz = tgt
    # tunnel: leave the hall from its outward side, go out along x, then along z to the cave centre
    start = (gx1 + 1 if cx > hx else gx0 - 1, hz)
    w.set(start[0], -3, start[1], AIR); w.set(start[0], -2, start[1], AIR)
    cells = tunnel(w, [start, (cx, start[1]), (cx, cz)])
    # cave room inside the hill: floor y=0, air 1..4
    box(w, cx - 3, 1, cz - 3, cx + 3, 4, cz + 3, AIR)
    for x in range(cx - 3, cx + 4):
        for z in range(cz - 3, cz + 4):
            w.set(x, 0, z, "coarse_dirt" if (x + z) % 3 else "packed_mud")
    # ladder from the tunnel end up into the cave, backed on the side away from the tunnel
    px, pz = cells[-2] if len(cells) > 1 else (cx, cz + 1)
    bx, bz = cx - (px - cx), cz - (pz - cz)                     # backing cell, opposite the approach
    lf = {(1, 0): "west", (-1, 0): "east", (0, 1): "north", (0, -1): "south"}[(bx - cx, bz - cz)]
    for y in range(-3, 2):
        w.set(cx, y, cz, LADDER.format(lf))
        if y < 1:
            w.set(bx, y, bz, "red_sandstone" if y < 0 else "packed_mud")
    w.set(bx, 1, bz, "barrel[facing=up,open=false]")
    # contraband + camp
    F.chest(w, cx - 3, 1, cz - 2, "east", [("emerald", 18), ("gunpowder", 14), ("tnt", 3), ("ender_pearl", 4), ("blaze_rod", 3), ("spider_eye", 6)])
    F.chest(w, cx - 3, 1, cz, "east", [("sugar", 40), ("cocoa_beans", 22), ("honey_bottle", 8), ("glass_bottle", 12), ("nether_wart", 9)], kind="barrel")
    F.chest(w, cx + 3, 1, cz - 2, "west", [("leather", 20), ("rabbit_hide", 12), ("string", 30), ("saddle", 1), ("name_tag", 3), ("lead", 5)], kind="barrel")
    F.chest(w, cx + 3, 1, cz + 2, "west", [("gold_ingot", 9), ("diamond", 1), ("map", 2), book("Tide table", "the Fox", ["Boats at new moon.\nTwo lanterns = safe.\nOne lantern = guards."])])
    w.set(cx - 1, 1, cz + 3, "brown_bed[facing=west,occupied=false,part=head]"); w.set(cx, 1, cz + 3, "brown_bed[facing=west,occupied=false,part=foot]")
    w.set(cx + 2, 1, cz - 3, "campfire[facing=south,lit=false,signal_fire=false,waterlogged=false]")
    F.hang_lantern(w, cx - 1, 5, cz - 1, chain=1)
    w.ents.append((cx + 1.5, 1.0, cz + 1.5, "minecraft:oak_boat", {"Rotation": tag.List[tag.Float]([90.0, 0.0])}))
    # hidden exit: shortest straight dig (any side but the tunnel's) that reaches open air at y 1..2
    best = None
    for (ox, oz) in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        if (cx + ox, cz + oz) == (px, pz) or (ox, oz) == (bx - cx, bz - cz):
            continue
        for k in range(4, 45):
            x, z = cx + ox * k, cz + oz * k
            if not (2 < x < 597 and 2 < z < 597):
                break
            if w.get(x, 1, z) == AIR and w.get(x, 2, z) == AIR and w.get(x, 0, z) != AIR and \
                    all(w.get(x + ox * j, 1, z + oz * j) == AIR for j in (1, 2)):
                if best is None or k < best[0]:
                    best = (k, ox, oz)
                break
    mouth = None
    if best:
        k0, ox, oz = best
        for k in range(4, k0):
            x, z = cx + ox * k, cz + oz * k
            w.set(x, 1, z, AIR); w.set(x, 2, z, AIR)
            if w.get(x, 0, z) == AIR:
                w.set(x, 0, z, "coarse_dirt")
            if w.get(x, 3, z).split("[")[0] in ("air", "sand", "red_sand", "gravel"):
                w.set(x, 3, z, "terracotta")
            mouth = (x, z)
    if mouth:
        mx, mz = mouth
        w.set(mx, 2, mz, "hanging_roots[waterlogged=false]")
        w.set(mx, 1, mz, "dead_bush")
    INFO["cave"] = dict(centre=(cx, 1, cz), exit=mouth and (mouth[0], 1, mouth[1]))
    # ---- branch to the inn cellar (cellar under the inn, 2-high, antechamber + fake wall to the east)
    ix0, iz0, ix1, iz1 = inn["parts"][0]["rect"]
    gyi = inn["parts"][0]["gy"]
    cy = gyi - 4                                                  # cellar floor y=16, feet 17..18, ceiling 19
    c0x, c0z, c1x, c1z = ix0 + 1, iz0 + 1, ix1 - 1, iz1 - 1
    box(w, c0x - 1, cy - 1, c0z - 1, c1x + 1, gyi - 1, c1z + 1, "stone_bricks")
    box(w, c0x, cy, c0z, c1x, cy, c1z, "spruce_planks")
    box(w, c0x, cy + 1, c0z, c1x, gyi - 2, c1z, AIR)
    ax, az = c1x + 2, (c0z + c1z) // 2
    box(w, ax - 1, cy - 1, az - 2, ax + 2, gyi - 1, az + 2, "stone_bricks")
    box(w, ax, cy + 1, az - 1, ax + 1, gyi - 2, az + 1, AIR)
    box(w, ax, cy, az - 1, ax + 1, cy, az + 1, "packed_mud")
    # fake wall: two OPEN spruce trapdoors in the doorway x = c1x+1 (panels flush with the cellar wall face)
    w.set(c1x + 1, cy + 1, az, "spruce_trapdoor[facing=east,half=bottom,open=true,powered=false,waterlogged=false]")
    w.set(c1x + 1, cy + 2, az, "spruce_trapdoor[facing=east,half=top,open=true,powered=false,waterlogged=false]")
    sx_, sz_ = ax + 1, az + 1
    # tunnel from the hall to the bottom of the shaft (carved first), then the ladder shaft
    hs = gz0 - 1 if sz_ < gz0 else gz1 + 1
    start = (gx1 - 2, hs)                                         # east of the loot room (x gx0..gx0+7)
    w.set(start[0], -3, start[1], AIR); w.set(start[0], -2, start[1], AIR)
    stp = 1 if sz_ < hs else -1
    tunnel(w, [start, (start[0], sz_ + stp), (sx_, sz_ + stp)])
    for y in range(-3, cy + 2):
        w.set(sx_, y, sz_, LADDER.format("west"))
        if w.get(sx_ + 1, y, sz_) == AIR or y < cy:
            w.set(sx_ + 1, y, sz_, "stone_bricks")
    # cellar furnishing: contraband crates + wine barrels
    for i in range(4):
        F.chest(w, c0x + 1 + 2 * i, cy + 1, c0z, "south", [("honey_bottle", 6 + i), ("glass_bottle", 10), ("sweet_berries", 20 + i),
                                                           ("potion", 2, {"minecraft:potion_contents": {"potion": "minecraft:water"}})], kind="barrel")
    for i in range(3):
        F.chest(w, c0x + 3 + 2 * i, cy + 1, c1z, "north", [("gunpowder", 8 + i), ("emerald", 4 + 3 * i), ("ender_pearl", 1),
                                                            ("sugar", 20), ("tnt", 1), ("spider_eye", 3)], kind="chest")
    for z in range(c0z + 1, c1z):
        if abs(z - az) > 1:
            w.set(c0x, cy + 1, z, "barrel[facing=east,open=false]"); w.set(c0x, cy + 2, z, "barrel[facing=east,open=false]")
    F.hang_lantern(w, (c0x + c1x) // 2, gyi - 1, az, chain=0)
    F.hang_lantern(w, ax, gyi - 1, az - 1, chain=0)
    # inn -> cellar: trapdoor + ladder in the inn's back corner (ladder backed by a barrel stack)
    tx, tz = c0x + 1, c1z - 1
    w.set(tx, gyi, tz, "spruce_trapdoor[facing=north,half=top,open=false,powered=false,waterlogged=false]")
    for y in range(cy + 1, gyi):
        w.set(tx, y, tz, LADDER.format("east"))
        w.set(tx - 1, y, tz, "barrel[facing=east,open=false]" if y < gyi - 1 else "stone_bricks")
    INFO["inn_cellar"] = dict(cellar=(c0x, cy + 1, c0z, c1x, c1z), fake_wall=(c1x + 1, cy + 1, az), trapdoor=(tx, gyi, tz), shaft=(sx_, sz_))

def canyon_pass(w, city):
    """the main road leaves the map through the southern mesa: cut a 5-wide pass at road level (feet y=1)."""
    for z in range(575, 600):
        if w.get(300, 0, z) not in (AIR,) and all(w.get(300, y, z) == AIR for y in (1, 2, 3)):
            continue                                   # already open road
        for x in range(298, 303):
            box(w, x, 1, z, x, 40, z, AIR)
            w.set(x, 0, z, "dirt_path" if 299 <= x <= 301 else "coarse_dirt")
    for z in range(575, 600):                          # no sand/gravel overhangs left hanging over the cut
        for x in (297, 303):
            for y in range(1, 40):
                if w.get(x, y, z).split("[")[0] in ("sand", "red_sand", "gravel"):
                    w.set(x, y, z, "red_sandstone")
    INFO["entrance"] = (300, 1, 599)

def build(w, city):
    canyon_pass(w, city)
    iron_farm(w)
    fb = next(b for b in city.BLD if b.get("label", "").startswith("Farms"))
    farms(w, fb["rect"], fb["gy"])
    ob = next(b for b in city.BLD if b.get("label", "").startswith("Orchard"))
    honey(w, ob["rect"], ob["gy"])
    fight_pit(w)
    hall, inn = guild(w, city)
    smugglers(w, city, hall, inn)
    return INFO
