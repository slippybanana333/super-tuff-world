"""City interiors: ladders between floors, furniture and lived-in chests for every building of city.BLD.

Rooms are found by flood fill (floor solid, feet + head air) inside each house level, so odd shapes
(courtyard villas, tower villas, jetties, pueblo step-backs) are handled the same way. Every piece of
furniture is only placed if the rest of the room stays connected to the door / ladder (walkability).
Shops: counters are EMPTY (real players run them); the stockroom behind holds trade goods.
"""
import random
from collections import deque
from mc import is_full, name, stairs, slab
import furn as F
from furn import item, book, pick

FACE = {"north": (0, -1), "south": (0, 1), "east": (1, 0), "west": (-1, 0)}
OPP = {"north": "south", "south": "north", "east": "west", "west": "east"}
DIRS = list(FACE.items())

# ------------------------------------------------------------------ extra item pools
P = F.POOLS
P.update({
    "meagre": [("bread", 2), ("rotten_flesh", 3), ("stick", 7), ("string", 2), ("bone", 2), ("potato", 4), ("poisonous_potato", 1),
               ("leather", 1), ("iron_nugget", 3), ("gold_nugget", 2), ("bowl", 1), ("wheat_seeds", 9), ("dirt", 12),
               ("cobblestone", 17), ("torch", 3), ("coal", 2), ("rabbit_hide", 2), ("flint", 3), ("beetroot_seeds", 5),
               ("sweet_berries", 6), ("dried_kelp", 5), ("wooden_pickaxe", 1), ("stone_axe", 1), ("fishing_rod", 1),
               ("leather_helmet", 1), ("paper", 1), ("brown_mushroom", 2), ("apple", 1), ("feather", 2)],
    "home": [("bread", 6), ("carrot", 11), ("potato", 14), ("cooked_cod", 3), ("apple", 5), ("wheat", 12), ("egg", 4),
             ("torch", 16), ("coal", 9), ("oak_planks", 23), ("stick", 8), ("string", 3), ("white_wool", 2), ("leather", 2),
             ("iron_ingot", 2), ("bucket", 1), ("shears", 1), ("stone_shovel", 1), ("candle", 3), ("paper", 4), ("emerald", 2),
             ("milk_bucket", 1), ("sugar", 5), ("beetroot_soup", 1), ("bowl", 3), ("flower_pot", 1), ("bone_meal", 4)],
    "study": [("book", 6), ("paper", 14), ("feather", 3), ("ink_sac", 4), ("writable_book", 1), ("map", 2), ("compass", 1),
              ("clock", 1), ("candle", 4), ("spyglass", 1), ("emerald", 9), ("gold_nugget", 14), ("name_tag", 1)],
    "barracks": [("arrow", 24), ("bread", 5), ("cooked_beef", 3), ("iron_sword", 1), ("bow", 1), ("shield", 1), ("leather_helmet", 1),
                 ("leather_chestplate", 1), ("chainmail_helmet", 1), ("torch", 9), ("string", 4), ("bone", 2), ("paper", 2),
                 ("iron_nugget", 7), ("crossbow", 1), ("stone_sword", 1), ("cooked_porkchop", 4), ("lead", 1)],
    "stable": [("wheat", 41), ("hay_block", 6), ("apple", 9), ("carrot", 14), ("golden_carrot", 2), ("saddle", 1), ("lead", 3),
               ("leather_horse_armor", 1), ("iron_horse_armor", 1), ("leather", 7), ("bucket", 1), ("sugar", 8), ("shears", 1)],
    "granary": [("wheat", 64), ("wheat", 64), ("hay_block", 16), ("potato", 52), ("carrot", 40), ("beetroot", 33), ("wheat_seeds", 48),
                ("pumpkin", 9), ("melon", 4), ("sugar_cane", 30), ("dried_kelp_block", 7), ("apple", 21)],
    "tavern": [("glass_bottle", 18), ("honey_bottle", 9), ("potion", 3, {"minecraft:potion_contents": {"potion": "minecraft:water"}}),
               ("bread", 14), ("cooked_mutton", 7), ("cooked_chicken", 6), ("baked_potato", 12), ("mushroom_stew", 2),
               ("rabbit_stew", 1), ("pumpkin_pie", 4), ("sweet_berries", 18), ("apple", 10), ("cake", 1), ("sugar", 9),
               ("wheat", 32), ("bowl", 8), ("cocoa_beans", 6), ("milk_bucket", 1), ("emerald", 6)],
    "church": [("candle", 14), ("white_candle", 9), ("book", 3), ("paper", 11), ("bread", 8), ("honey_bottle", 3),
               ("gold_nugget", 21), ("emerald", 3), ("white_wool", 6), ("yellow_banner", 1), ("bell", 1), ("feather", 2), ("ink_sac", 2)],
    "bath": [("white_wool", 18), ("white_carpet", 12), ("light_blue_wool", 6), ("sponge", 2), ("water_bucket", 2),
             ("bucket", 3), ("honeycomb", 4), ("sea_pickle", 5), ("kelp", 9), ("candle", 6), ("bone_meal", 7), ("lily_pad", 2)],
    "soup": [("bowl", 37), ("beetroot_soup", 6), ("mushroom_stew", 4), ("rabbit_stew", 1), ("bread", 22), ("potato", 46),
             ("carrot", 31), ("beetroot", 40), ("brown_mushroom", 14), ("red_mushroom", 12), ("wheat", 28), ("water_bucket", 1),
             ("dried_kelp", 27), ("baked_potato", 15)],
    "guild": [("paper", 41), ("book", 7), ("writable_book", 2), ("feather", 5), ("ink_sac", 6), ("emerald", 22), ("gold_ingot", 4),
              ("map", 3), ("name_tag", 2), ("red_wax" if False else "honeycomb", 9), ("candle", 8), ("clock", 1), ("compass", 1)],
    "workshop": [("iron_ingot", 21), ("coal", 38), ("iron_nugget", 30), ("stick", 24), ("iron_pickaxe", 1), ("iron_shovel", 1),
                 ("iron_axe", 1), ("chain" if False else "iron_chain", 6), ("bucket", 2), ("shears", 2), ("flint", 7), ("raw_iron", 16)],
})
TRADE = {
    "smithy": [("iron_ingot", 32), ("coal", 48), ("raw_iron", 19), ("iron_nugget", 40), ("stick", 30), ("iron_sword", 1), ("iron_axe", 1), ("iron_ingot", 17), ("lava_bucket", 1), ("gold_ingot", 3)],
    "bakery": [("wheat", 64), ("wheat", 52), ("sugar", 30), ("egg", 16), ("cocoa_beans", 18), ("bread", 24), ("cookie", 40), ("pumpkin", 8), ("milk_bucket", 2), ("cake", 1), ("pumpkin_pie", 6)],
    "tavern": [("glass_bottle", 30), ("honey_bottle", 14), ("sweet_berries", 40), ("apple", 26), ("sugar", 22), ("wheat", 48), ("bowl", 12), ("cooked_mutton", 10), ("bread", 16)],
    "apothecary": [("glass_bottle", 32), ("nether_wart", 28), ("glistering_melon_slice", 8), ("spider_eye", 9), ("sugar", 20), ("glowstone_dust", 12), ("redstone", 18), ("blaze_powder", 4),
                   ("potion", 3, {"minecraft:potion_contents": {"potion": "minecraft:healing"}}), ("potion", 2, {"minecraft:potion_contents": {"potion": "minecraft:regeneration"}})],
    "tailor": [("white_wool", 48), ("black_wool", 16), ("red_wool", 20), ("blue_wool", 14), ("string", 40), ("leather", 18), ("shears", 2), ("white_dye", 10), ("feather", 8)],
    "mapmaker": [("paper", 64), ("map", 18), ("compass", 4), ("glass_pane", 12), ("ink_sac", 10), ("feather", 9), ("item_frame", 6), ("spyglass", 1), ("book", 5)],
    "mason": [("stone_bricks", 64), ("bricks", 48), ("clay_ball", 40), ("stone", 64), ("chiseled_stone_bricks", 16), ("terracotta", 40), ("granite", 32), ("polished_andesite", 24), ("iron_pickaxe", 1)],
    "butcher": [("beef", 22), ("porkchop", 18), ("mutton", 15), ("chicken", 12), ("rabbit", 8), ("coal", 30), ("leather", 12), ("salt" if False else "bone_meal", 9), ("feather", 14), ("cooked_beef", 9)],
    "library": [("book", 48), ("bookshelf", 12), ("paper", 64), ("writable_book", 4), ("ink_sac", 12), ("feather", 10), ("candle", 8), ("lectern", 1),
                ("enchanted_book", 1, {"minecraft:stored_enchantments": {"minecraft:unbreaking": 2}}), ("enchanted_book", 1, {"minecraft:stored_enchantments": {"minecraft:efficiency": 3}})],
    "general store": [("torch", 64), ("bread", 20), ("rope" if False else "string", 24), ("bucket", 3), ("oak_planks", 64), ("cobblestone", 64), ("coal", 32), ("bowl", 10), ("shears", 2), ("lantern", 6), ("ladder", 20), ("flint_and_steel", 1)],
    "potter": [("clay_ball", 64), ("clay", 18), ("brick", 40), ("flower_pot", 16), ("decorated_pot", 4), ("terracotta", 32), ("orange_terracotta", 20), ("brush", 1)],
    "glassblower": [("sand", 64), ("glass", 48), ("glass_pane", 64), ("glass_bottle", 24), ("coal", 30), ("tinted_glass", 4), ("light_blue_stained_glass", 16), ("red_stained_glass", 16)],
    "weaver": [("white_wool", 64), ("string", 52), ("white_carpet", 32), ("red_carpet", 16), ("yellow_carpet", 16), ("white_banner", 4), ("shears", 2), ("loom", 1)],
    "cobbler": [("leather", 40), ("leather_boots", 5), ("rabbit_hide", 14), ("string", 20), ("iron_nugget", 18), ("chainmail_boots", 1)],
    "carpenter": [("oak_planks", 64), ("spruce_planks", 64), ("oak_log", 40), ("stick", 64), ("oak_stairs", 24), ("oak_slab", 30), ("iron_axe", 1), ("chest", 4), ("barrel", 3), ("oak_door", 4)],
    "jeweller": [("gold_ingot", 9), ("gold_nugget", 46), ("amethyst_shard", 22), ("emerald", 14), ("lapis_lazuli", 30), ("diamond", 2), ("quartz", 26), ("prismarine_crystals", 7), ("copper_ingot", 18)],
    "spice merchant": [("cocoa_beans", 40), ("sugar", 48), ("sweet_berries", 36), ("glow_berries", 18), ("nether_wart", 6), ("melon_seeds", 20), ("pumpkin_seeds", 20), ("dried_kelp", 40), ("honey_bottle", 6)],
    "candlemaker": [("candle", 48), ("white_candle", 24), ("red_candle", 12), ("yellow_candle", 12), ("honeycomb", 30), ("string", 40), ("honey_bottle", 6), ("lantern", 4)],
    "tannery": [("leather", 48), ("rabbit_hide", 24), ("rotten_flesh", 30), ("water_bucket", 1), ("leather_chestplate", 2), ("leather_leggings", 2), ("leather_horse_armor", 1)],
    "bookbinder": [("book", 32), ("leather", 30), ("paper", 64), ("writable_book", 6), ("string", 18), ("ink_sac", 9), ("feather", 6)],
    "cooper": [("barrel", 8), ("oak_planks", 64), ("spruce_slab", 40), ("iron_nugget", 30), ("stick", 32), ("composter", 2), ("bucket", 2)],
    "herbalist": [("sweet_berries", 30), ("glow_berries", 22), ("brown_mushroom", 18), ("red_mushroom", 16), ("fern", 12), ("dandelion", 14), ("poppy", 12), ("cornflower", 9), ("allium", 7), ("bone_meal", 30), ("moss_block", 6)],
    "bank": [("emerald", 64), ("emerald", 41), ("gold_ingot", 28), ("gold_nugget", 64), ("iron_ingot", 30), ("paper", 40), ("writable_book", 2), ("emerald_block", 3)],
    "guard post": [("arrow", 64), ("bow", 2), ("crossbow", 1), ("iron_sword", 2), ("shield", 2), ("leather_helmet", 3), ("bread", 12), ("torch", 32), ("lead", 3), ("iron_chestplate", 1)],
    "cartwright": [("oak_log", 48), ("spruce_planks", 64), ("stick", 40), ("iron_ingot", 12), ("iron_nugget", 24), ("minecart", 2), ("rail", 16), ("lead", 4)],
    "dyer": [("red_dye", 24), ("yellow_dye", 24), ("blue_dye", 18), ("green_dye", 16), ("white_dye", 20), ("black_dye", 12), ("ink_sac", 10), ("white_wool", 40), ("bone_meal", 24), ("lapis_lazuli", 12), ("cactus", 16), ("cocoa_beans", 10)],
}
WORKSTATION = {"smithy": "smithing_table", "bakery": "smoker[facing={f},lit=false]", "tavern": "barrel[facing=up,open=false]",
               "apothecary": "brewing_stand[has_bottle_0=false,has_bottle_1=false,has_bottle_2=false]", "tailor": "loom[facing={f}]",
               "mapmaker": "cartography_table", "mason": "stonecutter[facing={f}]", "butcher": "smoker[facing={f},lit=false]",
               "library": "lectern[facing={f},has_book=false,powered=false]", "general store": "crafting_table", "potter": "crafting_table",
               "glassblower": "blast_furnace[facing={f},lit=false]", "weaver": "loom[facing={f}]", "cobbler": "crafting_table",
               "carpenter": "crafting_table", "jeweller": "grindstone[face=floor,facing={f}]", "spice merchant": "composter[level=0]",
               "candlemaker": "crafting_table", "tannery": "cauldron", "bookbinder": "lectern[facing={f},has_book=false,powered=false]",
               "cooper": "fletching_table", "herbalist": "composter[level=0]", "bank": "crafting_table", "guard post": "fletching_table",
               "cartwright": "smithing_table", "dyer": "cauldron"}
LETTERS = [
    ("Dear Mother", ["The rent went up again. The landlord says the mayor wants new walls, and walls cost. Send no more bread, we manage.", "Your loving son, Tomas"]),
    ("Shopping list", ["eggs x6\nflour\nlamp oil\nthread (red)\nask the cooper about the leaking barrel"]),
    ("Note", ["Meet me by the fountain after the bell. Don't tell your brother. - M"]),
    ("Debts", ["Owed to the baker: 3 emeralds\nOwed to Hal: 1 emerald\nOwed to me by Sef: 5 emeralds (he will never pay)"]),
    ("Diary", ["Rain again. Nothing grows in the slum gardens. I sold my good boots.", "Saw guards at the old drain by the wall. Something goes in and out of there at night."]),
    ("Recipe", ["Mesa stew: 2 potatoes, 1 carrot, a mushroom, a pinch of sugar, cook slowly. Grandmother's way."]),
    ("Invitation", ["The Mayor's household requests your presence at the harvest dinner. Formal dress. No weapons."]),
]

def letter(seed):
    t, pages = LETTERS[seed % len(LETTERS)]
    return book(t, ["Tomas", "Mira", "anon", "Hal", "Lena", "Oskar", "the Steward"][seed % 7], pages)

# ------------------------------------------------------------------ helpers
def solid(b):
    return b != "air" and not name(b).endswith(("_carpet",)) and "pressure_plate" not in b

def floor_ok(b):
    n = name(b)
    return b != "air" and "water" not in n and "lava" not in n and "door" not in n and "ladder" not in n and "carpet" not in n \
        and "pane" not in n and "fence" not in n

def flood(w, y, x0, z0, x1, z1, seeds):
    """walkable cells at feet level y (floor y-1 solid, y and y+1 air) inside the box, reachable from seeds."""
    ok = lambda x, z: x0 <= x <= x1 and z0 <= z <= z1 and w.get(x, y, z) == "air" and w.get(x, y + 1, z) == "air" \
        and floor_ok(w.get(x, y - 1, z))
    out = set(); q = deque(s for s in seeds if ok(*s))
    out.update(q)
    while q:
        x, z = q.popleft()
        for _, (dx, dz) in DIRS:
            n = (x + dx, z + dz)
            if n not in out and ok(*n):
                out.add(n); q.append(n)
    return out

def connected(cells, start):
    if not cells:
        return True
    start = start if start in cells else next(iter(cells))
    seen = {start}; q = deque([start])
    while q:
        x, z = q.popleft()
        for _, (dx, dz) in DIRS:
            n = (x + dx, z + dz)
            if n in cells and n not in seen:
                seen.add(n); q.append(n)
    return len(seen) == len(cells)

class Room:
    def __init__(self, w, cells, y, kind, seed, anchors, keep):
        self.w, self.free, self.y, self.kind, self.seed = w, set(cells), y, kind, seed
        self.anchor = anchors[0] if anchors else (next(iter(cells)) if cells else None)
        self.keep = set(keep)            # cells that must stay free (in front of doors, ladders)
        self.rnd = random.Random(seed)
        self.nchest = 0
        self.zone = None                 # optional: restrict new furniture to these cells
    def wall_dir(self, c):
        """direction of a solid wall next to c (at feet AND head height), or None."""
        x, z = c
        for d, (dx, dz) in DIRS:
            if (x + dx, z + dz) in self.free:
                continue
            b0, b1 = self.w.get(x + dx, self.y, z + dz), self.w.get(x + dx, self.y + 1, z + dz)
            if solid(b0) and solid(b1) and "door" not in b0 and "ladder" not in b0:
                return d
        return None
    def wall_cells(self):
        cs = [c for c in self.free if c not in self.keep and (self.zone is None or c in self.zone) and self.wall_dir(c)]
        self.rnd.shuffle(cs)
        return cs
    def can_take(self, cs):
        if any(c not in self.free or c in self.keep for c in cs):
            return False
        rest = self.free - set(cs)
        return connected(rest, self.anchor if self.anchor not in cs else None)
    def take(self, cs):
        self.free -= set(cs)
    # ---------------------------------------------------------- placements
    def put(self, block, items=None, kind="chest", n=1, lamp=False):
        """put a wall item; block may be a callable(facing) -> blockstate. Returns cell or None."""
        for c in self.wall_cells():
            if not self.can_take([c]):
                continue
            d = self.wall_dir(c); f = OPP[d]
            x, z = c
            if items is not None:
                F.chest(self.w, x, self.y, z, f, items, seed=self.seed + self.nchest, kind=kind)
                self.nchest += 1
            else:
                self.w.set(x, self.y, z, block(f) if callable(block) else block)
            if lamp and self.w.get(x, self.y + 1, z) == "air":
                F.stand_lantern(self.w, x, self.y + 1, z)
            self.take([c])
            return c
        return None
    def bed(self, color):
        for c in self.wall_cells():
            d = self.wall_dir(c)
            for along in ((d in ("north", "south")) and ("east", "west") or ("north", "south")):
                dx, dz = FACE[along]
                c2 = (c[0] + dx, c[1] + dz)
                if self.wall_dir(c2) == d and self.can_take([c, c2]):
                    F.bed(self.w, c[0], self.y, c[1], along, color)
                    self.take([c, c2])
                    return True
        return False
    def counter(self, cells, block):
        if cells and self.can_take(cells):
            for x, z in cells:
                self.w.set(x, self.y, z, block)
            self.take(cells)
            return True
        return False
    def centre_table(self, wood="spruce", chairs=2):
        inner = [c for c in self.free if c not in self.keep and not self.wall_dir(c)
                 and all((c[0] + dx, c[1] + dz) in self.free for _, (dx, dz) in DIRS)]
        self.rnd.shuffle(inner)
        for c in inner[:12]:
            seats = [(d, (c[0] + dx, c[1] + dz)) for d, (dx, dz) in DIRS][:4]
            self.rnd.shuffle(seats)
            seats = [s for s in seats if s[1] not in self.keep][:chairs]
            if self.can_take([c] + [s for _, s in seats]):
                self.w.set(c[0], self.y, c[1], f"{wood}_fence[east=false,north=false,south=false,west=false,waterlogged=false]")
                self.w.set(c[0], self.y + 1, c[1], f"{wood}_pressure_plate[powered=false]")
                for d, (sx, sz) in seats:
                    F.chair(self.w, sx, self.y, sz, OPP[d], wood)          # faces the table
                self.take([c] + [s for _, s in seats])
                return True
        return False
    def rug(self, color, border=None):
        inner = [c for c in self.free if not self.wall_dir(c)]
        for x, z in inner:
            if self.w.get(x, self.y, z) == "air":
                edge = border and any((x + dx, z + dz) not in inner for _, (dx, dz) in DIRS)
                self.w.set(x, self.y, z, f"{border if edge else color}_carpet")
    def light(self, per=18):
        n = max(1, len(self.free) // per)
        for _ in range(n):
            if not self.put("barrel[facing=up,open=false]", lamp=True):
                break

# ------------------------------------------------------------------ room furnishing recipes
WOOD = {"adobe": "spruce", "timber": "dark_oak", "townhouse": "jungle", "rich": "cherry", "shack": "oak"}
BEDC = ["red", "blue", "green", "yellow", "white", "light_blue", "orange", "brown", "cyan", "lime"]

def furnish(room, kind, style="townhouse", front="south", trade=None, rich=False):
    r, s = room, room.seed
    wood = WOOD.get(style, "spruce")
    col = BEDC[s % len(BEDC)]
    if not r.free:
        return
    if kind == "shack":
        r.bed(["brown", "gray", "light_gray", "white"][s % 4])
        r.put(None, pick("meagre", 4 + s % 4, s), kind="barrel" if s % 2 else "chest")
        if s % 3 == 0:
            r.put("crafting_table")
        if s % 4 == 1:
            r.put(lambda f: f"furnace[facing={f},lit=false]")
        if s % 5 == 2:
            r.put(None, [letter(s)] + pick("meagre", 2, s + 1), kind="chest")
        r.put("barrel[facing=up,open=false]", lamp=True) if s % 2 else r.put("cauldron")
        if len(r.free) > 6:
            r.light(30)
    elif kind == "tent":
        pass
    elif kind == "home":             # ground floor of an ordinary house: kitchen + living room
        r.put(lambda f: f"furnace[facing={f},lit=false]")
        r.put(None, pick("kitchen", 6 + s % 5, s), kind="barrel")
        r.put("crafting_table")
        r.put(None, pick("home", 6 + s % 6, s + 3) + ([letter(s)] if s % 4 == 0 else []))
        if s % 2: r.put(lambda f: f"smoker[facing={f},lit=false]")
        if s % 3 == 0: r.put("cauldron")
        r.put(lambda f: f"potted_{['red_tulip', 'cactus', 'fern', 'oxeye_daisy'][s % 4]}")
        r.centre_table(wood, 2 + s % 2)
        r.light()
    elif kind == "bedroom":
        r.bed(col)
        if len(r.free) > 14 and s % 2:
            r.bed(BEDC[(s + 3) % len(BEDC)])
        r.put(None, pick("bedroom", 5 + s % 5, s))
        r.put("bookshelf") if s % 3 else r.put(lambda f: f"{wood}_trapdoor[facing={f},half=top,open=false,powered=false,waterlogged=false]")
        r.put(lambda f: f"potted_{['azure_bluet', 'poppy', 'dandelion', 'blue_orchid'][s % 4]}")
        if s % 2: r.put(None, pick("home", 4, s + 9), kind="barrel")
        r.rug(["white", "light_gray", "brown", "red", "cyan"][s % 5])
        r.light()
    elif kind == "storage":
        for i in range(2 + s % 3):
            r.put(None, pick("pantry" if i % 2 else "cellar", 7, s + i), kind="barrel" if i % 2 else "chest")
        r.put("hay_block[axis=y]"); r.light()
    elif kind == "rich_hall":
        r.put(lambda f: f"furnace[facing={f},lit=false]"); r.put(lambda f: f"smoker[facing={f},lit=false]")
        r.put(None, pick("kitchen", 10, s), kind="barrel"); r.put(None, pick("pantry", 9, s + 1))
        r.put("bookshelf"); r.put("bookshelf"); r.put("jukebox"); r.put(lambda f: "potted_orange_tulip")
        r.centre_table("dark_oak", 4); r.centre_table("dark_oak", 3)
        r.rug("red", "yellow"); r.light(14)
    elif kind == "rich_bedroom":
        r.bed(["purple", "red", "blue", "magenta"][s % 4])
        r.put(None, pick("rich_bedroom", 8, s)); r.put(None, pick("bedroom", 6, s + 4) + ([letter(s)] if s % 3 == 0 else []))
        r.put("bookshelf"); r.put(lambda f: f"potted_{['allium', 'blue_orchid', 'pink_tulip'][s % 3]}")
        r.put(lambda f: f"{['white', 'purple', 'cyan'][s % 3]}_glazed_terracotta[facing={f}]")
        if len(r.free) > 20: r.bed("pink")
        r.rug(["purple", "blue", "red"][s % 3], "yellow"); r.light(14)
    elif kind == "study":
        for _ in range(4): r.put("bookshelf")
        r.put(lambda f: f"lectern[facing={f},has_book=false,powered=false]")
        r.put(None, pick("study", 7, s) + [letter(s + 2)])
        r.put("enchanting_table") if s % 3 == 0 else r.put("cartography_table")
        r.centre_table("dark_oak", 1); r.rug("green", "yellow"); r.light(14)
    elif kind == "shop":
        shop_floor(r, trade, front, wood)
    elif kind == "barracks":
        for i in range(8):
            if not r.bed(["red", "red", "yellow"][i % 3]):
                break
        for i in range(4): r.put(None, pick("barracks", 5, s + i))
        r.put("fletching_table"); r.put("smithing_table"); r.light(14)
    elif kind == "mess":
        r.put(lambda f: f"furnace[facing={f},lit=false]"); r.put(lambda f: f"smoker[facing={f},lit=false]")
        r.put(None, pick("kitchen", 9, s), kind="barrel"); r.put(None, pick("barracks", 6, s + 1))
        for _ in range(3): r.centre_table("spruce", 4)
        r.light(14)
    elif kind == "stable":
        for i in range(4): r.put("hay_block[axis=y]")
        r.put(None, pick("stable", 7, s)); r.put(None, pick("stable", 6, s + 1), kind="barrel")
        r.put("composter[level=0]"); r.put("cauldron"); r.light(20)
    elif kind == "granary":
        for i in range(6): r.put(None, pick("granary", 6, s + i), kind="barrel" if i % 2 else "chest")
        for i in range(4): r.put("hay_block[axis=y]")
        r.light(20)
    elif kind == "workshop":
        r.put("smithing_table"); r.put("anvil[facing=north]"); r.put("grindstone[face=floor,facing=north]")
        r.put(lambda f: f"blast_furnace[facing={f},lit=false]"); r.put(None, pick("workshop", 8, s)); r.light(16)
    elif kind == "tavern":
        tavern_floor(r, front)
    elif kind == "guest":
        for i in range(3):
            if not r.bed(BEDC[(s + i) % 10]): break
            r.put(None, pick("bedroom", 3, s + i * 5))
        r.light(14)
    elif kind == "church":
        church_floor(r, front)
    elif kind == "guild":
        r.put(lambda f: f"lectern[facing={f},has_book=false,powered=false]")
        for i in range(3): r.put(None, pick("guild", 7, s + i))
        for _ in range(4): r.put("bookshelf")
        for _ in range(3): r.centre_table("dark_oak", 4)
        r.rug("blue", "yellow"); r.light(14)
    elif kind == "bath":
        bath_floor(r)
    elif kind == "soup":
        for _ in range(3): r.put(lambda f: f"smoker[facing={f},lit=false]")
        r.put("cauldron"); r.put("cauldron")
        for i in range(3): r.put(None, pick("soup", 8, s + i), kind="barrel" if i % 2 else "chest")
        for _ in range(4): r.centre_table("spruce", 4)
        r.light(14)
    elif kind == "chapel_room":
        r.put(None, pick("church", 6, s)); r.put("bookshelf"); r.light()

def shop_floor(r, trade, front, wood):
    """counter across the shop (EMPTY for the players who run it), stockroom behind with trade goods."""
    w, y, s = r.w, r.y, r.seed
    fx, fz = FACE[front]
    depth = lambda c: -(c[0] * fx + c[1] * fz)          # bigger = further from the front
    ds = sorted({depth(c) for c in r.free})
    if len(ds) >= 5:
        row_d = ds[2]
        row = sorted([c for c in r.free if depth(c) == row_d])
        gap = row[0] if s % 2 else row[-1]
        cells = [c for c in row if c != gap and c not in r.keep]
        top = {"dark_oak": "dark_oak", "spruce": "spruce", "jungle": "jungle", "cherry": "cherry", "oak": "oak"}[wood]
        r.counter(cells, f"stripped_{top}_log[axis={'x' if front in ('north', 'south') else 'z'}]"
                  if top not in ("cherry",) else "stripped_cherry_log[axis=y]")
        r.zone = {c for c in r.free if depth(c) > row_d}      # stockroom behind the counter
        r.keep |= {gap} & r.free
        pool = TRADE.get(trade, P["home"])
        for i in range(3):
            items = [pool[(s + i * 3 + j) % len(pool)] for j in range(6)]
            r.put(None, items, kind="barrel" if i == 1 else "chest")
        ws = WORKSTATION.get(trade, "crafting_table")
        r.put(lambda f: ws.format(f=f))
        r.put("barrel[facing=up,open=false]", lamp=True)
        r.zone = None
    else:
        pool = TRADE.get(trade, P["home"])
        r.put(None, [pool[(s + j) % len(pool)] for j in range(6)])
        r.put(lambda f: WORKSTATION.get(trade, "crafting_table").format(f=f))
    r.light(30)

def tavern_floor(r, front):
    s = r.seed
    for _ in range(5): r.put("barrel[facing=up,open=false]")
    r.put(None, pick("tavern", 10, s), kind="barrel"); r.put(None, pick("tavern", 10, s + 1))
    r.put(lambda f: f"smoker[facing={f},lit=false]"); r.put("cauldron"); r.put("jukebox")
    for _ in range(4): r.centre_table("spruce", 4)
    r.light(12)

def church_floor(r, front):
    """pews in rows facing the altar (altar at the far end from the front door)."""
    w, y, s = r.w, r.y, r.seed
    fx, fz = FACE[front]
    depth = lambda c: -(c[0] * fx + c[1] * fz)
    ds = sorted({depth(c) for c in r.free})
    if not ds:
        return
    far = ds[-1]
    altar_row = sorted(c for c in r.free if depth(c) == far)
    mid = altar_row[len(altar_row) // 2]
    if r.can_take([mid]):
        w.set(mid[0], y, mid[1], "chiseled_sandstone"); w.set(mid[0], y + 1, mid[1], "gold_block" if len(ds) > 20 else "candle[candles=3,lit=false,waterlogged=false]")
        r.take([mid])
    lect = sorted(c for c in r.free if depth(c) == far - 2)
    if lect:
        c = lect[len(lect) // 2]
        if r.can_take([c]):
            F.lectern(w, c[0], y, c[1], front, book("Hymns of the Sun", "the Abbot",
                      ["I. Morning\nThe sun climbs the red cliffs, and we climb with it.", "II. Noon\nGive water to the thirsty and shade to the tired.",
                       "III. Evening\nThe canyon keeps the warmth of the day; keep the warmth of your neighbour."]))
            r.take([c])
    lat = lambda c: c[0] * fz + c[1] * fx if False else (c[1] if front in ("east", "west") else c[0])
    aisle = lat(r.anchor) if r.anchor else None
    d = far - 2
    while d > ds[0] + 1:
        row = sorted((c for c in r.free if depth(c) == d), key=lat)
        if len(row) >= 4:
            pew = [c for c in row if aisle is None or abs(lat(c) - aisle) > 1]
            for trim in (pew, [c for c in pew if r.wall_dir(c) is None]):
                if trim and r.can_take(trim):
                    for x, z in trim:
                        w.set(x, y, z, stairs("spruce" if len(ds) < 20 else "dark_oak", front))
                    r.take(trim)
                    break
        d -= 2
    r.put(None, pick("church", 7, s)); r.put(None, pick("church", 6, s + 1), kind="barrel")
    r.light(25)

def bath_floor(r):
    w, y = r.w, r.y
    inner = sorted(c for c in r.free if r.wall_dir(c) is None)
    # a sunken pool: water source blocks in the floor of the inner area (one ring of walkway kept)
    core = [c for c in inner if all((c[0] + dx, c[1] + dz) in inner for _, (dx, dz) in DIRS)]
    for x, z in core:
        w.set(x, y - 1, z, "water[level=0]")
        w.set(x, y - 2, z, "prismarine_bricks")
    r.take(core)
    for _ in range(3): r.put(None, pick("bath", 6, r.seed + _), kind="barrel")
    r.put("cauldron"); r.put("cauldron")
    r.light(14)

# ------------------------------------------------------------------ ladders between storeys
def ladder_link(w, part, front):
    lv, gy = part["lv"], part["gy"]
    if len(lv) < 2:
        return None
    I = None
    for r in lv:
        cs = {(x, z) for x in range(r[0] + 1, r[2]) for z in range(r[1] + 1, r[3])}
        I = cs if I is None else I & cs
    fx, fz = FACE[front]
    door = edge_mid(lv[0], front)
    def ok(c, k):
        yk = gy + 4 * k
        if any(w.get(c[0], y, c[1]) != "air" for y in range(yk + 1, yk + 4)):
            return False
        return floor_ok(w.get(c[0], yk, c[1]))
    cands = []
    for col in I:
        for d, (dx, dz) in DIRS:
            lad = (col[0] + dx, col[1] + dz); ex = (lad[0] + dx, lad[1] + dz)
            if lad in I and ex in I and all(ok(c, k) for c in (col, lad, ex) for k in range(len(lv))):
                dist = abs(lad[0] - door[0]) + abs(lad[1] - door[1])
                cands.append((-dist, col, lad, ex, d))
    if not cands:
        return None
    cands.sort()
    _, col, lad, ex, d = cands[0]
    ytop = gy + 4 * (len(lv) - 1)
    log = {"timber": "dark_oak_log", "adobe": "spruce_log", "rich": "stripped_birch_log"}.get(part["style"], "spruce_log")
    for y in range(gy + 1, ytop + 3):
        w.set(col[0], y, col[1], f"{log}[axis=y]")
    for y in range(gy + 1, ytop + 2):
        w.set(lad[0], y, lad[1], f"ladder[facing={d},waterlogged=false]")
    return col, lad, ex

def edge_mid(r, d):
    x0, z0, x1, z1 = r
    if d in ("north", "south"):
        cells = [(x, z0 if d == "north" else z1) for x in range(x0, x1 + 1)]
    else:
        cells = [(x0 if d == "west" else x1, z) for z in range(z0, z1 + 1)]
    return cells[len(cells) // 2]

def doors_in(w, r, y):
    """door blocks in the perimeter of rect r at feet height y -> list of (door cell, inside cell)."""
    x0, z0, x1, z1 = r; out = []
    for x in range(x0, x1 + 1):
        for z in range(z0, z1 + 1):
            if (x in (x0, x1) or z in (z0, z1)) and (("door" in w.get(x, y, z) and "trapdoor" not in w.get(x, y, z))
                    or (w.get(x, y, z) == "air" and w.get(x, y + 1, z) == "air" and w.get(x, y - 1, z) != "air")):
                for _, (dx, dz) in DIRS:
                    i = (x + dx, z + dz)
                    if x0 < i[0] < x1 and z0 < i[1] < z1:
                        out.append(((x, z), i))
    return out

# ------------------------------------------------------------------ per-building plan
def level_kinds(b, part, n):
    k, lab = b["kind"], b.get("label", "")
    if k == "villa":
        return (["rich_hall", "rich_bedroom", "study", "rich_bedroom", "rich_bedroom"] * 2)[:n]
    if k == "mid":
        if b.get("shop"):
            return ["shop"] + (["home", "bedroom", "bedroom"] if n > 2 else ["bedroom"])[:n - 1]
        return ["home", "bedroom", "bedroom" if n < 3 else "storage", "bedroom"][:n]
    if k == "slum":
        return ["shack"]
    if k == "hall":
        return {"Guild": ["guild", "study"], "Bathhouse": ["bath", "storage"], "Soup": ["soup", "storage"]}[lab.split()[0]][:n]
    if k == "plaza":
        if "Inn" in lab:
            return ["tavern", "guest", "guest"][:n]
        return ["mess", "barracks", "barracks"][:n]
    if k == "castle_bld":
        return {"Castle barracks": ["mess", "barracks"], "Castle stables": ["stable"], "Castle smithy": ["workshop"],
                "Castle granary": ["granary", "granary"]}.get(lab, ["storage"] * n)[:n]
    return ["storage"] * n

STATS = {"rooms": 0, "chests": 0, "ladders": 0, "noladder": [], "empty": []}

def _open_space(w, x, y, z, limit=40, rad=12):
    """count standable cells (air feet+head, solid below) reachable from (x,z) at feet y, within rad."""
    def st(cx, cz):
        a, b_ = w.get(cx, y, cz), w.get(cx, y + 1, cz)
        return (a == "air" or (a.endswith("]") and name(a).endswith("_door") and "trapdoor" not in a)) and \
            (b_ == "air" or (name(b_).endswith("_door") and "trapdoor" not in b_) or ("trapdoor" in b_ and "open=true" in b_)) \
            and w.get(cx, y - 1, cz) != "air"
    if not st(x, z):
        return 0
    seen = {(x, z)}; stack = [(x, z)]
    while stack and len(seen) < limit:
        cx, cz = stack.pop()
        for _, (dx, dz) in DIRS:
            n = (cx + dx, cz + dz)
            if n not in seen and abs(n[0] - x) + abs(n[1] - z) <= rad and st(*n):
                seen.add(n); stack.append(n)
    return len(seen)

CLUTTER = ("barrel", "composter", "campfire", "cauldron", "hay_block", "flower_pot", "crafting_table", "chest", "lantern",
           "decorated_pot", "grindstone", "smoker", "anvil", "chipped_anvil", "scaffolding", "target")

def door_steps(w, BLD):
    """make every building's front door usable from outside:
    stilt doors get stairs (or a ladder), clutter in front is cleared, a fence in front becomes a gate,
    and a door that opens into a sealed nook or a wall is moved to the wall with the most open space."""
    n = moved = 0
    for b in BLD:
        for pi, p in enumerate(b.get("parts", [])):
            if not p.get("front") or not p.get("rect"):
                continue
            f = p["front"]; fx, fz = FACE[f]; gy = p["gy"]
            dx, dz = edge_mid(p["rect"], f)
            if w.get(dx, gy + 1, dz) != "air" and "door" not in w.get(dx, gy + 1, dz):
                continue
            ox, oz = dx + fx, dz + fz
            fb = w.get(ox, gy + 1, oz); fn = name(fb)
            if fn.endswith("_fence"):
                w.set(ox, gy + 1, oz, f"{fn}_gate[facing={f},in_wall=false,open=false,powered=false]")
            elif fn in CLUTTER and w.get(ox, gy + 2, oz) == "air":
                w.set(ox, gy + 1, oz, "air")
            if w.get(ox, gy + 1, oz) not in ("air",) and not name(w.get(ox, gy + 1, oz)).endswith("fence_gate"):
                pass
            yy = gy
            while yy > gy - 6 and (w.get(ox, yy, oz) == "air" or name(w.get(ox, yy, oz)).endswith("_fence")):
                yy -= 1
            drop = gy - yy
            if 0 < drop <= 4:
                cells = [(dx + fx * k, gy - (k - 1), dz + fz * k) for k in range(1, drop + 1)]
                def freeish(b):
                    return b == "air" or name(b).endswith(("_fence", "_slab", "_carpet"))
                if all(all(freeish(w.get(x, y2, z)) for y2 in range(y, y + 4)) for (x, y, z) in cells):
                    for (x, y, z) in cells:
                        for y2 in range(y + 1, y + 4):
                            if w.get(x, y2, z) != "air":
                                w.set(x, y2, z, "air")
                        w.set(x, y, z, f"spruce_stairs[facing={OPP[f]},half=bottom,shape=straight,waterlogged=false]")
                else:                      # ladder up the front, backed by a post under the threshold
                    for y in range(yy + 1, gy + 1):
                        if w.get(dx, y, dz) == "air":
                            w.set(dx, y, dz, "stripped_spruce_log[axis=y]")
                        w.set(ox, y, oz, f"ladder[facing={f},waterlogged=false]")
                n += 1
                continue
            if drop == 0 and _open_space(w, ox, gy + 1, oz) >= 25:
                continue
            if drop != 0 or w.get(ox, gy, oz) == "air":
                continue
            # door blocked or opening into a nook: find a better wall cell
            x0, z0, x1, z1 = p["rect"]; best = None
            for d, (ddx, ddz) in DIRS:
                if d == f and _open_space(w, ox, gy + 1, oz) > 0:
                    pass
                cs = ([(x, z0 if d == "north" else z1) for x in range(x0 + 1, x1)] if d in ("north", "south")
                      else [(x0 if d == "west" else x1, z) for z in range(z0 + 1, z1)])
                for (cx, cz) in cs:
                    ix, iz = cx - ddx, cz - ddz
                    if not (w.get(ix, gy + 1, iz) == "air" and w.get(ix, gy + 2, iz) == "air"):
                        continue
                    if name(w.get(cx, gy + 1, cz)) in ("air",) or "door" in w.get(cx, gy + 1, cz):
                        continue
                    sp = _open_space(w, cx + ddx, gy + 1, cz + ddz)
                    if sp and (best is None or sp > best[0]):
                        best = (sp, cx, cz, d)
            if best and best[0] >= 25:
                _, cx, cz, d = best
                w.set(cx, gy + 1, cz, f"spruce_door[facing={OPP[d]},half=lower,hinge=left,open=false,powered=false]")
                w.set(cx, gy + 2, cz, f"spruce_door[facing={OPP[d]},half=upper,hinge=left,open=false,powered=false]")
                if not is_full(w.get(cx, gy, cz)):
                    w.set(cx, gy, cz, "spruce_planks")
                p["front2"] = (cx, cz, d); moved += 1
    STATS["steps"] = n; STATS["doors_moved"] = moved

def fix_wall_decor(w):
    """wall banners that lost their wall: turn them to a wall that exists, else remove them."""
    import numpy as np
    ids = [i for i, b in enumerate(w.pal) if name(b).endswith("_wall_banner")]
    if not ids:
        return 0
    xs, ys, zs = np.nonzero(np.isin(w.v, ids)); n = 0
    for x, y, z in zip(xs.tolist(), ys.tolist(), zs.tolist()):
        y += w.ymin; b = w.get(x, y, z); f = b[b.index("facing=") + 7:].rstrip("]")
        fx, fz = FACE[f]
        if is_full(w.get(x - fx, y, z - fz)):
            continue
        for d, (dx, dz) in DIRS:
            if is_full(w.get(x - dx, y, z - dz)):
                w.set(x, y, z, f"{name(b)}[facing={d}]"); break
        else:
            w.set(x, y, z, "air")
        n += 1
    return n

def close_wall_gaps(w, BLD):
    """bug #1: a 1-high air slot in a building's outer wall (between wall blocks, e.g. the ring between the
    top floor's walls and the roof) is filled with the wall block below it."""
    n = 0
    for b in BLD:
        for p in b.get("parts", []):
            if not p.get("lv") or not p.get("rect"):
                continue
            gy = p["gy"]
            per = set()
            for (x0, z0, x1, z1) in {tuple(p["rect"])} | {tuple(r) for r in p["lv"]}:     # jettied levels too
                per |= {(x, z) for x in range(x0, x1 + 1) for z in (z0, z1)} | {(x, z) for z in range(z0 + 1, z1) for x in (x0, x1)}
            for (x, z) in sorted(per):
                for y in range(gy + 4, gy + 4 * len(p["lv"]) + 1, 4):        # floor/ceiling bands only
                    if w.get(x, y, z) != "air":
                        continue
                    a, c = w.get(x, y - 1, z), w.get(x, y + 1, z)
                    if a != "air" and c != "air" and "door" not in a and "door" not in c and "ladder" not in a:
                        mat = next((m for m in (a, c, w.get(x, y - 2, z), w.get(x, y + 2, z)) if is_full(m)), "cut_red_sandstone")
                        w.set(x, y, z, mat); n += 1
    return n

def build(w, BLD):
    rooms = []
    STATS["wall_gaps_closed"] = close_wall_gaps(w, BLD)
    door_steps(w, BLD)
    STATS["banners_fixed"] = fix_wall_decor(w)
    for bi, b in enumerate(BLD):
        k = b["kind"]
        if k == "church" or b.get("label") == "Castle chapel":
            x0, z0, x1, z1 = b["rect"] if "rect" in b else (274, 274, 283, 291)
            gy = b["gy"]; front = b.get("front") or "east"
            door = [(x, z) for x in range(x0 - 1, x1 + 2) for z in range(z0 - 1, z1 + 2) if "door" in w.get(x, gy + 1, z)]
            seeds = [(x, z) for x in range(x0, x1 + 1) for z in range(z0, z1 + 1)]
            cells = flood(w, gy + 1, x0, z0, x1, z1, seeds)
            # the biggest connected area = the nave
            ins = [(dx_ + dx, dz_ + dz) for dx_, dz_ in door for _, (dx, dz) in DIRS if (dx_ + dx, dz_ + dz) in cells]
            if ins:
                cells, carved = link_components(w, cells, gy + 1, ins[0])
                STATS.setdefault("carved", []).extend((b.get("label"), c) for c in carved)
            r = Room(w, cells, gy + 1, "church", bi * 101, ins[:1], [])
            keep = set()
            for dx_, dz_ in door:
                for _, (dx, dz) in DIRS:
                    keep.add((dx_ + dx, dz_ + dz))
            r.keep = keep & cells
            church_floor(r, front)
            rooms.append((b, r)); continue
        if k == "trading_hall":                     # built complete by tradehall.py; only record the aisle as a room
            (ax, az), gy = b["hall"]["aisle"], b["hall"]["gy"]
            cells = flood(w, gy + 1, *b["rect"], [(ax, az)])
            rooms.append((b, Room(w, cells, gy + 1, "trading_hall", bi * 101, [(ax, az)], [])))
            continue
        if k == "tent":
            x0, z0, x1, z1 = b["rect"]; gy = b["gy"]
            F.bed(w, x0 + 1, gy + 1, z0, "south", ["brown", "light_gray", "white"][bi % 3])
            F.chest(w, x0 + 1, gy + 1, z1, "north", pick("meagre", 4, bi), kind="barrel")
            continue
        LADS = []
        for part in b.get("parts", []):
            lad = ladder_link(w, part, part["front"])
            LADS.append(lad)
            if len(part["lv"]) > 1:
                if lad: STATS["ladders"] += 1
                else: STATS["noladder"].append(b.get("label"))
        bkeep = set()
        for lad in LADS:
            if lad:
                bkeep |= {lad[1], lad[2]} | {(lad[2][0] + dx, lad[2][1] + dz) for _, (dx, dz) in DIRS}
        for pi, part in enumerate(b.get("parts", [])):
            front = part["front"]; gy = part["gy"]; lad = LADS[pi]
            kinds = level_kinds(b, part, len(part["lv"]))
            lh = 4
            for li, r in enumerate(part["lv"]):
                y = gy + lh * li + 1
                seeds = [(x, z) for x in range(r[0] + 1, r[2]) for z in range(r[1] + 1, r[3])]
                cells = flood(w, y, r[0] + 1, r[1] + 1, r[2] - 1, r[3] - 1, seeds)
                if li < len(part["lv"]) - 1:    # open courtyards (no ceiling) are not rooms
                    cells = {c for c in cells if w.get(c[0], gy + lh * (li + 1), c[1]) != "air"}
                keep = set(); anchors = []
                if li == 0:
                    fdx, fdz = FACE[front]; em = edge_mid(r, front)
                    fin = (em[0] - fdx, em[1] - fdz)                   # inside the front doorway (open or doored)
                    if fin in cells:
                        keep.add(fin); anchors.append(fin)
                        for _, (dx, dz) in DIRS:
                            keep.add((fin[0] + dx, fin[1] + dz))
                    for dcell, inside in doors_in(w, r, y):
                        keep.add(inside); anchors.append(inside)
                        for _, (dx, dz) in DIRS:
                            keep.add((inside[0] + dx, inside[1] + dz))
                if lad:
                    col, ld, ex = lad
                    keep |= {ld, ex}; anchors.append(ex)
                    for _, (dx, dz) in DIRS:
                        keep.add((ex[0] + dx, ex[1] + dz))
                keep = (keep | bkeep) & cells
                if not cells:
                    STATS["empty"].append((b.get("label"), li)); continue
                # rooms: connected components (a level may be split by walls); furnish the main one
                kind = kinds[li] if li < len(kinds) else "storage"
                rm = Room(w, cells, y, kind, bi * 1000 + pi * 10 + li, anchors, keep)
                if rm.anchor and not connected(cells, rm.anchor):
                    joined, carved = link_components(w, cells, y, rm.anchor)
                    STATS.setdefault("carved", []).extend((b.get("label"), c) for c in carved)
                    rm.free = joined
                furnish(rm, kind, part["style"], front, trade=b.get("label") if b.get("shop") else part.get("shop"))
                rooms.append((b, rm))
    STATS["rooms"] = len(rooms)
    STATS["chests"] = sum(1 for v in w.be.values() if v[0] in ("minecraft:chest", "minecraft:barrel"))
    return rooms

def link_components(w, cells, y, start, minsize=3):
    """open 1x2 doorways through single internal walls until every component (>= minsize cells) joins the start one.
    Returns (all joined cells, list of carved wall cells)."""
    main = comp(cells, start); rest = set(cells) - main; carved = []
    comps = []
    while rest:
        c = comp(rest, next(iter(rest))); rest -= c
        if len(c) >= minsize:
            comps.append(c)
    changed = True
    while comps and changed:
        changed = False
        for c in list(comps):
            best = None
            for (x, z) in c:
                for _, (dx, dz) in DIRS:
                    m, o = (x + dx, z + dz), (x + 2 * dx, z + 2 * dz)
                    if o in main and m not in cells and solid(w.get(m[0], y, m[1])) and solid(w.get(m[0], y + 1, m[1])) \
                            and "door" not in w.get(m[0], y, m[1]) and floor_ok(w.get(m[0], y - 1, m[1])) \
                            and solid(w.get(m[0], y + 2, m[1])):
                        # prefer the middle of a wall run: count solid neighbours along the wall
                        along = [(dz, dx), (-dz, -dx)]
                        score = sum(solid(w.get(m[0] + a * k, y, m[1] + b * k)) for a, b in along for k in (1, 2))
                        if best is None or score > best[0]:
                            best = (score, m)
            if best:
                m = best[1]
                w.set(m[0], y, m[1], "air"); w.set(m[0], y + 1, m[1], "air")
                carved.append(m); main |= c | {m}; comps.remove(c); changed = True
    return main, carved

def comp(cells, start):
    seen = {start}; q = deque([start])
    while q:
        x, z = q.popleft()
        for _, (dx, dz) in DIRS:
            n = (x + dx, z + dz)
            if n in cells and n not in seen:
                seen.add(n); q.append(n)
    return seen
