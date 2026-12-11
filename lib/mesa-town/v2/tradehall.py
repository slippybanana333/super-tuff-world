"""Merchants' Trading Hall (upper city), built the way SMP trading halls are built (researched: minecraft.wiki
Tutorial:Villager_trading_hall + 1.21 trading-hall guides):
 - every villager stands in its own sealed 1x1 cell (partitions left/right, wall behind, a block over its head);
 - its job-site block stands right in front of it. On Java a villager restocks (up to twice a day) only while it can
   reach its claimed workstation; it needs no bed to trade or restock;
 - a closed TOP-half trapdoor over the job block stops it jumping out. You trade through the gap over the job block;
 - a sign over every cell names the trade, and the aisles are 2 wide. One cell by the door is the zombie-curing booth
   (one cure gives a big permanent discount for the curing player).
Villagers are placed as novices of the cell's profession with Xp 0 and no trades yet. The game rolls the trades the first
time someone opens one, so librarians can still be re-rolled by breaking and replacing the lectern before the first trade.
PersistenceRequired so they never despawn. No beds -> they never spawn iron golems (and they are far from the iron farm).
"""
from nbtlib import tag
import furn as F

JOB = {   # profession -> job-site block; {f} = the direction the block faces (toward the aisle)
    "armorer": "blast_furnace[facing={f},lit=false]", "butcher": "smoker[facing={f},lit=false]",
    "cartographer": "cartography_table", "cleric": "brewing_stand[has_bottle_0=false,has_bottle_1=false,has_bottle_2=false]",
    "farmer": "composter[level=0]", "fisherman": "barrel[facing=up,open=false]", "fletcher": "fletching_table",
    "leatherworker": "cauldron", "librarian": "lectern[facing={f},has_book=false,powered=false]",
    "mason": "stonecutter[facing={f}]", "shepherd": "loom[facing={f}]", "toolsmith": "smithing_table",
    "weaponsmith": "grindstone[face=floor,facing={f}]"}
# 19 villagers: all 13 professions + extra librarians (enchanted books) and smiths (diamond gear)
ORDER = ["librarian", "armorer", "toolsmith", "weaponsmith", "librarian", "cleric", "farmer", "fletcher", "librarian",
         "mason", "cartographer", "shepherd", "librarian", "butcher", "leatherworker", "fisherman", "librarian",
         "armorer", "toolsmith"]
OPP = {"north": "south", "south": "north", "east": "west", "west": "east"}
YAW = {"south": 0.0, "west": 90.0, "north": 180.0, "east": -90.0}
FACE = {"east": (1, 0), "west": (-1, 0), "south": (0, 1), "north": (0, -1)}
PART = "stripped_dark_oak_log[axis=y]"

def villager(w, x, y, z, prof, facing):
    w.ents.append((x + 0.5, y, z + 0.5, "minecraft:villager", {
        "VillagerData": tag.Compound({"level": tag.Int(1), "profession": tag.String("minecraft:" + prof),
                                      "type": tag.String("minecraft:desert")}),
        "Xp": tag.Int(0), "PersistenceRequired": tag.Byte(1), "CanPickUpLoot": tag.Byte(0),
        "Rotation": tag.List[tag.Float]([tag.Float(YAW[facing]), tag.Float(0.0)])}))

def sign_on(w, x, y, z, facing, lines):
    """wall sign in front of the solid block (x, y, z), on its `facing` side, if that cell is free."""
    dx, dz = FACE[facing]
    if w.get(x + dx, y, z + dz) == "air":
        F.sign(w, x + dx, y, z + dz, facing, lines, "dark_oak")

def build(w, rect, gy, front):
    """Convert the (already built, 2-storey, 15 wide) house at rect into the hall. front = the side with the door.
    Across the hall (u, 13 cells): villager job | aisle aisle | job villager WALL villager job | aisle aisle | job villager
    Along the hall (v): 2 free rows at the door, then cell / partition / cell ..., 1 free row at the back (aisles loop)."""
    x0, z0, x1, z1 = rect
    if front in ("north", "south"):
        U = list(range(x0 + 1, x1)); V = list(range(z0 + 1, z1)) if front == "north" else list(range(z1 - 1, z0, -1))
        at = lambda u, v: (u, v); toward = lambda s: "east" if s > 0 else "west"
    else:
        U = list(range(z0 + 1, z1)); V = list(range(x0 + 1, x1)) if front == "west" else list(range(x1 - 1, x0, -1))
        at = lambda u, v: (v, u); toward = lambda s: "south" if s > 0 else "north"
    assert len(U) == 13 and len(V) >= 9, (rect, len(U), len(V))
    # one tall hall: remove the upper floor (the ceiling / roof base at gy+8 stays)
    for i, u in enumerate(U):
        for j, v in enumerate(V):
            x, z = at(u, v)
            w.set(x, gy, z, "polished_andesite" if (i + j) % 2 else "smooth_sandstone")
            for y in range(gy + 1, gy + 8):
                w.set(x, y, z, "air")
    # rows: (villager column index, job column index, +1 if the aisle is toward larger u)
    rows = [(0, 1, +1), (12, 11, -1), (5, 4, -1), (7, 8, +1)]
    vs = V[2:-1]
    if len(vs) % 2 == 0:
        vs = vs[:-1]                                       # end on a cell, not a loose partition
    cells = []
    for (iv, ij, sd) in rows:
        face = toward(sd)
        for i, v in enumerate(vs):
            vx, vz = at(U[iv], v); jx, jz = at(U[ij], v)
            if i % 2 == 1:
                for y in range(gy + 1, gy + 4):            # partition between two cells
                    w.set(vx, y, vz, PART)
                    w.set(jx, y, jz, PART)
                continue
            w.set(vx, gy + 3, vz, "shroomlight")           # over the villager's head (also lights the cell)
            w.set(jx, gy + 3, jz, "dark_oak_planks")       # over the trapdoor; the sign hangs on it
            cells.append((vx, vz, jx, jz, face))
    for v in vs:                                           # spine wall between the two island rows
        x, z = at(U[6], v)
        for y in range(gy + 1, gy + 4):
            w.set(x, y, z, "dark_oak_planks" if y < gy + 3 else "dark_oak_log[axis=y]")
    n_vill = 0
    for n, (vx, vz, jx, jz, face) in enumerate(cells):
        if n == 0:                                         # curing booth (first cell of the first wall row)
            w.set(jx, gy + 1, jz, "polished_andesite_slab[type=bottom,waterlogged=false]")
            w.set(jx, gy + 2, jz, f"iron_trapdoor[facing={OPP[face]},half=top,open=false,powered=false,waterlogged=false]")
            sign_on(w, jx, gy + 3, jz, face, ["~ Curing booth ~", "zombie villager:", "splash Weakness,", "then golden apple"])
            continue
        prof = ORDER[(n - 1) % len(ORDER)]
        w.set(jx, gy + 1, jz, JOB[prof].format(f=face))
        if prof == "fisherman":
            w.be[(jx, gy + 1, jz)] = ("minecraft:barrel", {})
        w.set(jx, gy + 2, jz, f"dark_oak_trapdoor[facing={OPP[face]},half=top,open=false,powered=false,waterlogged=false]")
        villager(w, vx, gy + 1, vz, prof, face)
        sign_on(w, jx, gy + 3, jz, face, ["", prof.capitalize(), "", ""])
        n_vill += 1
    # aisle lights: lanterns hanging on iron chains from the first solid block above
    lamps = 0
    for iu in (2, 10):
        for v in V[1::3]:
            x, z = at(U[iu], v)
            yc = gy + 6
            while yc < gy + 16 and w.get(x, yc, z) == "air":
                yc += 1
            if yc >= gy + 16:
                continue
            for y in range(gy + 6, yc):
                w.set(x, y, z, "iron_chain[axis=y,waterlogged=false]")
            w.set(x, gy + 5, z, "lantern[hanging=true,waterlogged=false]")
            lamps += 1
    return dict(cells=len(cells), villagers=n_vill, lamps=lamps, aisle=at(U[2], V[0]), gy=gy)
