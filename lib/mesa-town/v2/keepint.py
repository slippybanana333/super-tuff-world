"""Keep interiors (the mayor's keep, x/z 287..313, floors y 42/49/56/63, roof 70).

  basement (floor 36, feet 37-40): prison block (north), guard room (SW), cellars (S), treasury with a
                                   6-lever combination lock (E)
  ground   (feet 43-48): entrance hall + hearth (S), kitchen (E, keeps the wind-charge spot clear),
                         servants' hall (N), cloakroom/guard bench (W)
  floor 1  (feet 50-55): mayor's bedroom + bath (NE), mayor's study (NW), nursery (SE), servants' quarters (SW)
  floor 2  (feet 57-62): library (W) + alchemist's laboratory (E)
  floor 3  (feet 64-69): war room with an item-frame map wall (W) + armory (E, loot pending the user's list)
Stairs: NW corner, flights alternate x 288-289 (going south) / x 290-291 (going north); basement flight x 288-289 z 297-302.
Must run AFTER arch.keep() and trial.build(): it never writes into the PROTECT boxes.
"""
from mc import stairs, slab
import arch as A
import furn as F
from furn import D, OPP

C, GY = 300, 42
FL = [42, 49, 56, 63]           # floor block y of each storey; roof slab at 70
X0, X1, Z0, Z1 = 288, 312, 288, 312   # interior
BASE = 36                       # basement floor block y (feet 37..40, ceiling 41)
CODE = [1, 0, 1, 1, 0, 1]       # treasury levers, west -> east (1 = lever up/on)
# saved redstone must be self-consistent (WorldEdit pastes without block updates): all levers start OFF, so the
# torches behind the code-ON levers are lit and feed the bus; each wire = 15 - distance to the nearest lit torch.
_src = [i for i, c in enumerate(CODE) if c]
BUS_POWER = [max(0, 15 - min(abs(i - j) for j in _src)) for i in range(len(CODE))]

PROTECT = [  # (x0,x1,y0,y1,z0,z1) inclusive
    (295, 306, 42, 47, 293, 304),       # chimney mass + hearth
    (294, 307, 48, 48, 292, 305),       # cornice ring
    (297, 303, 42, 48, 305, 305),       # hearth jambs, mantel, log piles
    (299, 301, 49, 69, 303, 304),       # flue
    (295, 303, -64, 41, 295, 303),      # spiral stair + its walls + core
    (296, 300, 30, 35, 270, 296),       # gallery tunnel (its ceiling y 36 = basement floor)
    (298, 298, 36, 36, 290, 290), (298, 298, 36, 36, 295, 295),   # the tunnel's ceiling lights
    (307, 310, 43, 44, 299, 301),       # wind-charge spot: button + the air in front of it
]

class PW:
    """World wrapper: ignores writes into protected boxes."""
    def __init__(self, w): self.w, self.be, self.ents = w, w.be, w.ents
    def prot(self, x, y, z):
        return any(a <= x <= b and c <= y <= d and e <= z <= f for a, b, c, d, e, f in PROTECT)
    def set(self, x, y, z, b):
        if not self.prot(x, y, z):
            self.w.set(x, y, z, b)
    def get(self, x, y, z): return self.w.get(x, y, z)

PLANK = "spruce_planks"
def wall_tex(x, y, z):
    return A.mix([("smooth_sandstone", 4), ("cut_sandstone", 2), ("sandstone", 1)], x, y, z, 91)

def partition(w, x0, z0, x1, z1, y0, y1, timber=True):
    """interior wall (straight line); timber frame: stripped log posts every 4, plaster between."""
    for x in range(x0, x1 + 1):
        for z in range(z0, z1 + 1):
            i = (x - x0) + (z - z0)
            for y in range(y0, y1 + 1):
                if timber and (i % 4 == 0 or y == y1):
                    w.set(x, y, z, "stripped_spruce_log[axis=y]" if y != y1 else
                          f"stripped_spruce_log[axis={'x' if z0 == z1 else 'z'}]")
                else:
                    w.set(x, y, z, wall_tex(x, y, z))

def doorway(w, x, y, z, facing, mat="spruce", hinge="left"):
    A.door(w, x, y, z, mat, facing, hinge)

# ====================================================================== stairs
def stair_flight(w, base, xs, z_start, direction, n=7):
    """flight from floor block y=base (feet base+1) up n blocks; xs = the 2 columns; going `direction` (north/south)."""
    dz = 1 if direction == "south" else -1
    for i in range(n):
        z = z_start + i * dz
        ty = base + 1 + i
        for x in xs:
            for y in range(base + 1, ty):
                w.set(x, y, z, "stripped_spruce_wood[axis=y]" if y == ty - 1 else PLANK)
            w.set(x, ty, z, stairs("spruce", direction) if i < n - 1 else PLANK)
            for y in range(ty + 1, ty + 4):
                w.set(x, y, z, "air")

def basement_flight(w):
    """down from the ground floor: x 288-289, z 297..302, treads y 41..36."""
    for i in range(6):
        z, ty = 297 + i, GY - 1 - i
        for x in (288, 289):
            w.set(x, ty, z, stairs("stone_brick", "north") if i < 5 else "stone_bricks")
            for y in range(ty + 1, ty + 4):
                w.set(x, y, z, "air")
    for z in range(297, 303):                       # rail on the ground floor + basement side wall
        w.set(290, GY + 1, z, "spruce_fence[east=false,north=true,south=true,waterlogged=false,west=false]" if z < 300 else "air")
    for x in (288, 289):
        w.set(x, GY + 1, 300, "spruce_fence[east=true,north=false,south=false,waterlogged=false,west=true]")
    w.set(290, GY + 1, 297, "spruce_fence[east=false,north=false,south=true,waterlogged=false,west=false]")

def stairs_all(w):
    # F0 -> F1 : x 288-289 south from z 289 ; F1 -> F2 : x 290-291 north from z 295 ; F2 -> F3 like F0 ; F3 -> roof like F1
    stair_flight(w, FL[0], (288, 289), 289, "south")
    stair_flight(w, FL[1], (290, 291), 295, "north")
    stair_flight(w, FL[2], (288, 289), 289, "south")
    stair_flight(w, FL[3], (290, 291), 295, "north")
    # rails on the upper floors around the well (north side of the 288-289 hole, south side of the 290-291 hole)
    for f in (1, 3):     # arrival floors of the south-going flights: hole x 288-289, z 292..294
        y = FL[f] + 1
        for x in (288, 289):
            w.set(x, y, 291, "spruce_fence[east=true,north=false,south=false,waterlogged=false,west=true]")
    for f in (2,):       # arrival floor of the north-going flight: hole x 290-291, z 290..292
        y = FL[f] + 1
        for x in (290, 291):
            w.set(x, y, 293, "spruce_fence[east=true,north=false,south=false,waterlogged=false,west=true]")
        w.set(292, y, 290, "spruce_fence[east=false,north=true,south=true,waterlogged=false,west=false]")
        w.set(292, y, 291, "spruce_fence[east=false,north=true,south=true,waterlogged=false,west=false]")
        w.set(292, y, 292, "spruce_fence[east=false,north=true,south=true,waterlogged=false,west=false]")
    # roof hatch: the F3 flight ends in the roof slab (y 70) at x 290-291, z 289; trapdoor-free opening + parapet
    for x in (290, 291):                            # roof: rail round the hatch
        w.set(x, 71, 293, "spruce_fence[east=true,north=false,south=false,waterlogged=false,west=true]")
    for z in (290, 291, 292):
        w.set(292, 71, z, "spruce_fence[east=false,north=true,south=true,waterlogged=false,west=false]")
    basement_flight(w)
    # under-stair cupboards get a chest each (lived in)
    F.chest(w, 288, FL[0] + 1, 296, "north", F.pick("cellar", 6, 11))

# ====================================================================== basement
def basement(w):
    y0, yc = BASE, BASE + 5
    floor = lambda x, z: "polished_tuff" if (x + z) % 3 else "tuff_bricks"
    def carve(xa, xb, za, zb):
        for x in range(xa, xb + 1):
            for z in range(za, zb + 1):
                w.set(x, y0, z, floor(x, z))
                for y in range(y0 + 1, yc):
                    w.set(x, y, z, "air")
                w.set(x, yc, z, "tuff_bricks")
    # shell: everything solid first (keeps the rock tidy), then carve
    for x in range(X0, X1 + 1):
        for z in range(Z0, Z1 + 1):
            for y in range(y0, yc + 1):
                w.set(x, y, z, "tuff_bricks" if y in (y0, yc) else "polished_tuff")
    carve(291, 312, 291, 294)            # prison corridor (north)
    carve(290, 294, 295, 302)            # west hall (stairs land here)
    carve(288, 294, 303, 312)            # guard room (SW)
    carve(295, 312, 304, 312)            # cellars (S)
    carve(304, 312, 303, 303)
    carve(304, 312, 296, 299)            # treasury vault (E), behind the 3-thick lock wall z 300..302
    # ---- 5 cells on the north side, x 291-293, 295-297, 299-301, 303-305, 307-309 ; front wall z = 291
    for k, cx0 in enumerate((291, 295, 299, 303, 307)):
        for x in range(cx0, cx0 + 3):
            for z in range(288, 291):
                w.set(x, y0, z, "cobblestone" if (x + z) % 2 else "mossy_cobblestone")
                for y in range(y0 + 1, yc):
                    w.set(x, y, z, "air")
        for z in range(288, 292):                     # side walls
            for y in range(y0 + 1, yc):
                w.set(cx0 - 1, y, z, "polished_tuff"); w.set(cx0 + 3, y, z, "polished_tuff")
        for x in range(cx0, cx0 + 3):                 # front: bars
            for y in range(y0 + 1, yc):
                w.set(x, y, 291, "iron_bars[east=true,north=false,south=false,waterlogged=false,west=true]")
        dx = cx0 + 1                                  # iron door, button outside only
        w.set(dx, y0 + 1, 291, "iron_door[facing=north,half=lower,hinge=left,open=false,powered=false]")
        w.set(dx, y0 + 2, 291, "iron_door[facing=north,half=upper,hinge=left,open=false,powered=false]")
        w.set(dx + 1, y0 + 2, 291, "polished_tuff")
        w.set(dx + 1, y0 + 2, 292, "stone_button[face=wall,facing=south,powered=false]")
        w.set(dx + 1, y0 + 1, 291, "polished_tuff")
        # cell contents: straw bed, bucket "toilet" cauldron, a chain on the wall, scratched tally sign
        w.set(cx0, y0 + 1, 288, "hay_block[axis=x]"); w.set(cx0 + 1, y0 + 1, 288, "white_carpet" if k % 2 else "brown_carpet")
        w.set(cx0 + 2, y0 + 1, 288, "cauldron")
        w.set(cx0 + 1, y0 + 4, 288, "iron_chain[axis=y,waterlogged=false]")
        w.set(cx0 + 1, y0 + 3, 288, "iron_chain[axis=y,waterlogged=false]")
        F.sign(w, cx0 + 2, y0 + 2, 288, "south", ["IIII IIII", "IIII II" if k % 2 else "IIII", "", "- " + ["Bram", "Old Tess", "the cook", "?", "Wil"][k]],
               wood="dark_oak")
        F.hang_lantern(w, cx0 + 1, yc, 293, 1) if k % 2 == 0 else None
    # corridor dressing: lanterns, a drain, a water trough
    for x in (293, 301, 309):
        F.hang_lantern(w, x, yc, 293, 1)
    w.set(312, y0 + 1, 292, "water_cauldron[level=3]")
    w.set(312, y0 + 1, 294, "barrel[facing=up,open=false]")
    w.be[(312, y0 + 1, 294)] = ("minecraft:barrel", {"Items": F.items_nbt(F.pick("confiscated", 5, 3), 27, 3)})
    # ---- guard room SW
    F.hang_lantern(w, 291, yc, 307, 1); F.hang_lantern(w, 291, yc, 311, 1)
    for z in (306, 307, 308):
        F.table(w, 291, y0 + 1, z, "dark_oak")
    F.chair(w, 290, y0 + 1, 307, "east", "dark_oak"); F.chair(w, 292, y0 + 1, 306, "west", "dark_oak")
    F.chair(w, 292, y0 + 1, 308, "west", "dark_oak")
    w.set(291, y0 + 2, 307, "candle[candles=2,lit=true,waterlogged=false]")
    F.double_chest(w, 288, y0 + 1, 310, "east", "south", F.pick("confiscated", 8, 21), F.pick("confiscated", 6, 22))
    F.chest(w, 294, y0 + 1, 312, "north", F.pick("guard", 7, 23))
    w.set(288, y0 + 1, 304, "grindstone[face=floor,facing=east]")
    w.set(288, y0 + 1, 305, "smithing_table")
    F.sign(w, 294, y0 + 2, 303, "west", ["CELL ROSTER", "1 Bram - theft", "2 Tess - debt", "5 Wil - brawl"], wood="dark_oak")
    w.set(293, y0 + 1, 303, "barrel[facing=up,open=false]")
    w.be[(293, y0 + 1, 303)] = ("minecraft:barrel", {"Items": F.items_nbt(F.pick("guard", 6, 24), 27, 24)})
    # ---- cellars S: barrel racks, wine, coal, firewood
    for x in range(296, 312, 2):
        for y in (y0 + 1, y0 + 2):
            F.chest(w, x, y, 312, "north", F.pick("cellar", 5, x * 3 + y), kind="barrel")
    for x in (297, 301, 305, 309):
        F.hang_lantern(w, x, yc, 308, 1)
    for x in range(296, 304):
        w.set(x, y0 + 1, 304, "spruce_log[axis=x]" if x % 3 else "coal_block")
    w.set(311, y0 + 1, 305, "composter[level=3]"); w.set(310, y0 + 1, 305, "cauldron")
    F.chest(w, 304, y0 + 1, 304, "south", F.pick("cellar", 7, 91))
    # ---- treasury: lock wall z 300 (bus) / 301 (cavity) / 302 (lever face), door at x 311
    treasury(w)

def treasury(w):
    y = BASE + 2                                     # lever height (38)
    levers = list(range(304, 310))                   # x 304..309
    # wall solid already (shell); levers on the south face at z 303 (cellar side)
    for i, x in enumerate(levers):
        w.set(x, y, 302, "polished_tuff")             # attachment block
        w.set(x, y, 303, "lever[face=wall,facing=south,powered=false]")
        if CODE[i]:
            # wanted ON: a torch behind it is lit (= wrong) while the lever is off
            w.set(x, y, 301, "redstone_wall_torch[facing=north,lit=true]")
        else:
            # wanted OFF: a repeater carries 'lever on' (= wrong) to the bus
            w.set(x, y, 301, "repeater[delay=1,facing=south,locked=false,powered=false]")
        w.set(x, y, 300, f"redstone_wire[east=side,north=none,power={BUS_POWER[i]},south=side,west=side]")
        w.set(x, y - 1, 300, "polished_tuff"); w.set(x, y - 1, 301, "polished_tuff")
    P = (310, y, 300)
    w.set(*P, "polished_tuff")                       # the bus powers P -> inverter torch off
    w.set(310, y, 301, "redstone_wall_torch[facing=south,lit=false]")   # T_out, attached to P (north of it)
    for yy in (BASE + 1, BASE + 2):                  # passage x 311, z 300..302 ; door in the middle
        w.set(311, yy, 300, "air"); w.set(311, yy, 302, "air")
    w.set(311, BASE + 1, 301, "iron_door[facing=north,half=lower,hinge=left,open=false,powered=false]")
    w.set(311, BASE + 2, 301, "iron_door[facing=north,half=upper,hinge=left,open=false,powered=false]")
    w.set(312, BASE + 2, 300, "polished_tuff")
    w.set(311, BASE + 2, 300, "stone_button[face=wall,facing=west,powered=false]")   # exit button inside
    # plaque
    F.sign(w, 312, BASE + 2, 303, "south", ["CITY TREASURY", "", "by order of", "the Mayor"], wood="dark_oak")
    # vault contents: chests + gold piles
    for (x, z, f) in ((304, 296, "south"), (306, 296, "south"), (308, 296, "south"), (310, 296, "south")):
        F.chest(w, x, BASE + 1, z, f, F.pick("treasury", 9, x), kind="chest")
    for x in (305, 307, 309):
        w.set(x, BASE + 1, 296, "gold_block")
    w.set(312, BASE + 1, 296, "raw_gold_block"); w.set(312, BASE + 1, 297, "emerald_block")
    w.set(304, BASE + 1, 299, "decorated_pot[cracked=false,facing=east,waterlogged=false]")
    F.hang_lantern(w, 308, BASE + 5, 298, 1)

# ====================================================================== ground floor
def ground(w):
    y = FL[0] + 1; yc = FL[1]
    # entrance hall (south): runner carpet from the portal to the hearth, benches, banners, chandeliers
    F.carpet(w, 298, 306, 302, 312, y, "red", border="yellow")
    for z in (307, 310):
        for x in (291, 309):
            F.hang_lantern(w, x, yc, z, 2)
    for x in (289, 290, 291):
        F.chair(w, x, y, 312, "north", "dark_oak")
        F.chair(w, x + 20, y, 312, "north", "dark_oak")
    F.hang_lantern(w, 300, yc, 309, 3)
    for x in (292, 308):
        w.set(x, y, 305, "potted_cactus" if x < 300 else "potted_azalea_bush")
    F.armor_stand(w, 294, y, 311, 180, {"head": F.item("iron_helmet"), "chest": F.item("iron_chestplate"),
                                         "mainhand": F.item("iron_sword")})
    F.armor_stand(w, 306, y, 311, 180, {"head": F.item("iron_helmet"), "chest": F.item("iron_chestplate"),
                                         "mainhand": F.item("iron_sword")})
    # ---- kitchen (east aisle x 307..312, z 288..304); the spot at (307,43,300) stays clear
    for z in range(289, 299):
        w.set(312, y, z, "smoker[facing=west,lit=false]" if z in (290, 291) else
              "furnace[facing=west,lit=false]" if z == 292 else
              "barrel[facing=west,open=false]" if z in (294, 296) else "spruce_slab[type=top,waterlogged=false]")
    for z in (294, 296):
        w.be[(312, y, z)] = ("minecraft:barrel", {"Items": F.items_nbt(F.pick("pantry", 8, z), 27, z)})
    w.set(312, y, 293, "water_cauldron[level=3]")
    w.set(312, y + 1, 295, "potted_red_mushroom")
    F.chest(w, 312, y, 289, "west", F.pick("kitchen", 9, 31))
    for z in range(290, 298):                            # work table in the middle of the kitchen
        w.set(309, y, z, "stripped_spruce_wood[axis=y]" if z in (290, 297) else "spruce_slab[type=top,waterlogged=false]")
    w.set(309, y + 1, 292, "cake[bites=3]"); w.set(309, y + 1, 294, "flower_pot")
    w.set(309, y + 1, 296, "brown_mushroom")
    for z in (291, 294, 297):
        F.hang_lantern(w, 310, yc, z, 1)
    w.set(310, y, 288, "crafting_table"); w.set(311, y, 288, "composter[level=4]")
    F.chest(w, 308, y, 288, "south", F.pick("pantry", 8, 33))
    partition(w, 307, 303, 312, 303, y, yc - 1)          # kitchen / hall wall, with a door
    doorway(w, 310, y, 303, "north")
    # ---- servants' hall (north aisle z 288..292, x 292..306): long table + benches
    for x in range(294, 306):
        w.set(x, y, 290, "spruce_slab[type=top,waterlogged=false]" if x % 4 else "stripped_spruce_wood[axis=y]")
        if x % 4:
            F.chair(w, x, y, 289, "south"); F.chair(w, x, y, 291, "north")
    for x in (296, 300, 304):
        w.set(x, y + 1, 290, "candle[candles=3,lit=true,waterlogged=false]")
        F.hang_lantern(w, x, yc, 290, 2)
    F.chest(w, 306, y, 288, "south", F.pick("kitchen", 6, 37))
    # ---- west aisle (x 292..294): cloak room + guard bench
    for z in (296, 297, 298):
        F.chair(w, 294, y, z, "west", "dark_oak")
    F.chest(w, 292, y, 304, "east", F.pick("guard", 6, 41))
    w.set(292, y, 303, "barrel[facing=up,open=false]")
    w.be[(292, y, 303)] = ("minecraft:barrel", {"Items": F.items_nbt(F.pick("servant", 6, 42), 27, 42)})
    F.hang_lantern(w, 293, yc, 300, 2)
    F.hang_lantern(w, 291, yc, 292, 2)

# ====================================================================== floor 1: mayor, nursery, servants
def floor1(w):
    b = FL[1]; y = b + 1; yc = FL[2]
    # partitions: x 300 splits W/E (z 293..312), z 300 splits N/S on both sides (x 292..312)
    partition(w, 300, 288, 300, 312, y, yc - 1)
    partition(w, 292, 300, 312, 300, y, yc - 1)
    partition(w, 292, 288, 292, 299, y, yc - 1)       # wall of the stair hall (west strip x 288..291)
    doorway(w, 300, y, 294, "east"); doorway(w, 292, y, 296, "west")     # study <-> bedroom, hall -> study
    doorway(w, 306, y, 300, "south"); doorway(w, 296, y, 300, "south")   # bedroom -> nursery, study -> servants
    # ---- mayor's bedroom (NE x 301..312, z 288..299)
    F.bed(w, 311, y, 293, "north", "purple")
    F.bed(w, 310, y, 293, "north", "purple")
    F.carpet(w, 305, 295, 309, 298, y, "purple", border="magenta")
    F.chest(w, 312, y, 291, "west", F.pick("rich_bedroom", 9, 51, extra=[
        F.book("Household Accounts", "Mayor Ilse Varga", [
            "Grain 40 sacks\nCandles 12 doz\nWages paid\n\nThe new lock works. Steward keeps forgetting it.",
            "For the steward, so he stops asking:\n\nLeft to right, as you face the vault:\n\nUP, down, UP, UP, down, UP",
            "Burn this page.\n(I did not.)"])]))
    F.chest(w, 309, y, 288, "south", F.pick("rich_bedroom", 7, 52))
    w.set(312, y, 296, "bookshelf"); w.set(312, y, 297, "bookshelf"); w.set(312, y + 1, 296, "potted_blue_orchid")
    w.set(301, y, 288, "water_cauldron[level=3]"); w.set(302, y, 288, "water_cauldron[level=3]")   # the bath
    w.set(303, y, 288, "barrel[facing=up,open=false]")
    w.be[(303, y, 288)] = ("minecraft:barrel", {"Items": F.items_nbt([("white_wool", 6), ("sponge", 1), ("honey_bottle", 2)], 27, 5)})
    w.set(306, y, 288, "loom[facing=south]"); w.set(312, y, 299, "potted_flowering_azalea_bush")
    F.hang_lantern(w, 307, yc, 294, 2)
    # ---- mayor's study (NW x 293..299, z 288..299)
    for x in range(294, 299):
        w.set(x, y, 288, "bookshelf"); w.set(x, y + 1, 288, "chiseled_bookshelf[facing=south,slot_0_occupied=true,slot_1_occupied=false,slot_2_occupied=true,slot_3_occupied=true,slot_4_occupied=false,slot_5_occupied=true]")
    for x in (295, 296, 297):
        w.set(x, y, 292, "dark_oak_slab[type=top,waterlogged=false]")
    F.chair(w, 296, y, 291, "south", "dark_oak")
    F.lectern(w, 298, y, 293, "west", F.book("Minutes of the Council", "Town Clerk", [
        "Item 1: the slum wells. Approved, 3 more.\nItem 2: market tax stays at 1 emerald a stall.",
        "Item 3: thieves seen near the old drain again.\nThe guard captain says it is nothing.\n(It is not nothing.)"]))
    w.set(295, y + 1, 292, "candle[candles=4,lit=true,waterlogged=false]"); w.set(297, y + 1, 292, "potted_fern")
    F.chest(w, 293, y, 299, "east", F.pick("library", 6, 55))
    F.hang_lantern(w, 296, yc, 295, 2)
    F.carpet(w, 294, 294, 298, 298, y, "green", border="lime")
    # ---- nursery (SE x 301..312, z 301..312)
    for (x, z, c) in ((303, 311, "light_blue"), (306, 311, "pink"), (309, 311, "yellow")):
        F.bed(w, x, y, z - 1, "south", c)
    F.carpet(w, 302, 302, 311, 308, y, "light_blue", border="white")
    F.chest(w, 312, y, 304, "west", F.pick("nursery", 9, 61))
    F.chest(w, 312, y, 307, "west", F.pick("nursery", 7, 62))
    w.set(301, y, 312, "jukebox[has_record=false]"); w.set(302, y, 312, "note_block[instrument=harp,note=12,powered=false]")
    w.set(312, y, 302, "potted_cornflower"); w.set(312, y, 311, "potted_oxeye_daisy")
    for x in (304, 309):
        F.hang_lantern(w, x, yc, 305, 2)
    F.armor_stand(w, 301, y, 302, 135, {"head": F.item("carved_pumpkin")})   # the scarecrow toy
    # ---- servants' quarters (SW x 288..299, z 301..312): bunk row along the south wall
    for i, x in enumerate((289, 292, 295)):
        F.bed(w, x, y, 311, "north", ["white", "brown", "gray"][i])
        F.chest(w, x + 1, y, 312, "north", F.pick("servant", 6, 70 + i))
    for z in (303, 306):
        F.bed(w, 288, y, z, "south", "light_gray")
    w.set(299, y, 312, "crafting_table"); w.set(299, y, 301, "water_cauldron[level=2]")
    F.chest(w, 288, y, 309, "east", F.pick("servant", 7, 75))
    for x in (291, 296):
        F.hang_lantern(w, x, yc, 306, 2)
    # stair hall strip x 288..291 z 288..299 stays open (fenced well)

# ====================================================================== floor 2: library + alchemist
def floor2(w):
    b = FL[2]; y = b + 1; yc = FL[3]
    partition(w, 302, 288, 302, 312, y, yc - 1)
    partition(w, 292, 288, 292, 299, y, yc - 1)
    doorway(w, 302, y, 300, "east"); doorway(w, 292, y, 298, "west")
    # ---- library (x 293..301 and the south-west, z 288..312)
    for z in range(301, 313):
        for yy in range(y, y + 4):
            w.set(288, yy, z, "bookshelf" if yy < y + 3 else "chiseled_bookshelf[facing=east,slot_0_occupied=true,slot_1_occupied=true,slot_2_occupied=false,slot_3_occupied=true,slot_4_occupied=true,slot_5_occupied=false]")
    for x in range(293, 302):
        for yy in range(y, y + 3):
            if x not in (297,):
                w.set(x, yy, 288, "bookshelf")
    for z in (302, 305, 308, 311):                     # shelving stacks with reading nooks between
        for x in range(290, 297):
            if x in (293,):
                continue
            for yy in range(y, y + 3):
                w.set(x, yy, z, "bookshelf")
    for (x, z) in ((298, 306), (298, 309), (298, 311)):
        w.set(x, y, z, "spruce_slab[type=top,waterlogged=false]"); w.set(x, y + 1, z, "candle[candles=1,lit=true,waterlogged=false]")
        F.chair(w, 299, y, z, "west")
    F.lectern(w, 300, y, 293, "south", F.book("A History of the Canyon", "Archivist Pell", [
        "Before the city there was only the river and the red rock.",
        "The first settlers cut homes into the cliffs. The upper families built the plateau walls later.",
        "The keep was raised by the first Mayor. Some say there is more below it than cellars."]))
    F.lectern(w, 295, y, 293, "south", F.book("On Copper and Wind", "Unknown", [
        "Wind does strange things to old stone.\nA gust in the right place opens what a hand cannot.",
        "The east face of the great hearth is older than the rest. Look for the carved block."]))
    w.set(297, y, 288, "enchanting_table")
    F.chest(w, 301, y, 288, "south", F.pick("library", 8, 81))
    F.chest(w, 293, y, 312, "north", F.pick("library", 7, 82))
    for (x, z) in ((296, 296), (296, 306), (300, 310)):
        F.hang_lantern(w, x, yc, z, 2)
    w.set(301, y, 299, "cartography_table")
    # ---- alchemist (x 303..312)
    for z in (289, 292, 295):
        w.set(312, y, z, "brewing_stand[has_bottle_0=true,has_bottle_1=false,has_bottle_2=true]")
        w.set(311, y, z, "spruce_slab[type=top,waterlogged=false]")
    for z in range(296, 312):
        if z % 3 == 0:
            w.set(312, y, z, "water_cauldron[level=3]" if z % 2 else "cauldron")
        else:
            w.set(312, y, z, "barrel[facing=west,open=false]")
            w.be[(312, y, z)] = ("minecraft:barrel", {"Items": F.items_nbt(F.pick("alchemy", 7, z), 27, z)})
    for x in range(305, 311):                          # lab bench with pots and bottles
        w.set(x, y, 304, "dark_oak_slab[type=top,waterlogged=false]")
    for x, p in ((305, "potted_crimson_fungus"), (307, "potted_warped_fungus"), (309, "potted_wither_rose")):
        w.set(x, y + 1, 304, p)
    w.set(306, y + 1, 304, "brewing_stand[has_bottle_0=true,has_bottle_1=true,has_bottle_2=false]")
    w.set(308, y + 1, 304, "decorated_pot[cracked=false,facing=north,waterlogged=false]")
    F.chest(w, 303, y, 312, "north", F.pick("alchemy", 10, 91))
    F.chest(w, 306, y, 312, "north", F.pick("alchemy", 9, 92))
    w.set(309, y, 312, "magma_block"); w.set(310, y, 312, "soul_sand"); w.set(311, y, 312, "nether_wart_block")
    w.set(304, y, 288, "end_rod[facing=up]"); w.set(305, y, 288, "amethyst_cluster[facing=up,waterlogged=false]")
    for (x, z) in ((307, 292), (307, 300), (307, 308)):
        F.hang_lantern(w, x, yc, z, 2, soul=(z == 300))

# ====================================================================== floor 3: war room + armory
def floor3(w):
    b = FL[3]; y = b + 1; yc = 70
    partition(w, 300, 288, 300, 312, y, yc - 1)
    partition(w, 292, 288, 292, 299, y, yc - 1)
    doorway(w, 300, y, 310, "east"); doorway(w, 292, y, 298, "west")
    # ---- war room (x 293..299 + SW): map wall = item frames on the partition's west face, 6 x 3
    for z in range(294, 300):
        for yy in (y + 1, y + 2, y + 3):
            F.item_frame(w, 299, yy, z, "west")
    for z in range(293, 301):                          # dark backing (the frames hang on the partition x=300)
        for yy in range(y, y + 5):
            w.set(300, yy, z, "dark_oak_planks")
    # big campaign table in the middle: 3 x 5 of cartography tables + map-strewn slabs
    for x in range(294, 297):
        for z in range(302, 307):
            w.set(x, y, z, "cartography_table" if (x + z) % 2 else "spruce_slab[type=top,waterlogged=false]")
    for (x, z, f) in ((293, 303, "east"), (293, 305, "east"), (297, 303, "west"), (297, 305, "west"),
                      (295, 301, "south"), (295, 307, "north")):
        F.chair(w, x, y, z, f, "dark_oak")
    w.set(295, y + 1, 302, "candle[candles=2,lit=true,waterlogged=false]")
    w.set(296, y + 1, 306, "candle[candles=3,lit=true,waterlogged=false]")
    F.chest(w, 299, y, 312, "north", F.pick("war", 9, 101))
    F.chest(w, 299, y, 300, "west", F.pick("frames", 5, 102))          # spare frames + blank maps
    F.lectern(w, 293, y, 312, "north", F.book("Watch Orders", "Captain Rook", [
        "North wall: 2 men, dusk till dawn.\nGate: 4 men.\nSlums: patrols in pairs ONLY.",
        "Hang every new map on the war wall, row by row from the top left.",
        "Nobody goes below the keep without the Mayor's word."]))
    for (x, z) in ((295, 296), (295, 304), (296, 310)):
        F.hang_lantern(w, x, yc, z, 2)
    w.set(293, y, 289, "red_banner[rotation=8]"); w.set(298, y, 289, "yellow_banner[rotation=8]")
    # ---- armory (x 301..312): racks + stands; loot is placeholder until the user's requirements arrive
    for z in range(289, 312, 3):
        w.set(312, y, z, "barrel[facing=west,open=false]")
        w.be[(312, y, z)] = ("minecraft:barrel", {"Items": F.items_nbt([], 27, z)})        # empty: the user stocks the armory
        w.set(312, y + 1, z, "grindstone[face=floor,facing=west]") if z % 2 else None
    for i, z in enumerate(range(290, 311, 4)):
        F.armor_stand(w, 304 if i % 2 else 308, y, z, 90, {"head": F.item("iron_helmet"), "chest": F.item("iron_chestplate"),
                                                            "legs": F.item("iron_leggings"), "feet": F.item("iron_boots")})
    w.set(301, y, 288, "smithing_table"); w.set(302, y, 288, "anvil[facing=east]"); w.set(303, y, 288, "grindstone[face=floor,facing=south]")
    for x in (305, 306, 307, 308):                     # empty chests: the user stocks the armory
        F.chest(w, x, y, 288, "south", [])
    for (x, z) in ((306, 294), (306, 302), (306, 309)):
        F.hang_lantern(w, x, yc, z, 2)

def build(w0):
    w = PW(w0)
    basement(w)
    stairs_all(w)
    ground(w)
    floor1(w)
    floor2(w)
    floor3(w)
    return dict(treasury_code=CODE)
