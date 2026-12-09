"""Furniture + container helpers for v2 interiors (all vanilla, 1.21.9 NBT: Items[{Slot,id,count,components}])."""
import random
from nbtlib import tag
from mc import stairs, slab

OPP = {"north": "south", "south": "north", "east": "west", "west": "east"}
D = {"north": (0, -1), "south": (0, 1), "east": (1, 0), "west": (-1, 0)}
FACING_ID = {"down": 0, "up": 1, "north": 2, "south": 3, "west": 4, "east": 5}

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

def item(idn, count=1, comp=None):
    d = {"id": tag.String("minecraft:" + idn), "count": tag.Int(count)}
    if comp:
        d["components"] = to_nbt(comp)
    return d

def book(title, author, pages):
    return item("written_book", 1, {"minecraft:written_book_content": {
        "title": {"raw": title}, "author": author, "pages": [{"raw": p} for p in pages]}})

def items_nbt(items, size=27, seed=0):
    rnd = random.Random(seed)
    slots = rnd.sample(range(size), min(len(items), size))
    out = []
    for s, it in zip(slots, items):
        it = it if isinstance(it, dict) else item(*it)
        out.append(tag.Compound({"Slot": tag.Byte(s), **it}))
    return tag.List[tag.Compound](out)

def chest(w, x, y, z, facing, items, seed=0, kind="chest", typ="single"):
    if kind == "barrel":
        w.set(x, y, z, f"barrel[facing={facing},open=false]")
    elif kind == "trapped_chest":
        w.set(x, y, z, f"trapped_chest[facing={facing},type={typ},waterlogged=false]")
    else:
        w.set(x, y, z, f"chest[facing={facing},type={typ},waterlogged=false]")
    w.be[(x, y, z)] = ("minecraft:" + ("barrel" if kind == "barrel" else kind), {"Items": items_nbt(items, 27, seed + x * 7 + z * 13 + y)})

def double_chest(w, x, y, z, facing, along, items_a, items_b, seed=0):
    """Two chests side by side: second one at (x,y,z)+D[along]. 'left/right' are as seen from the front."""
    dx, dz = D[along]
    # chest type: 'left' is the half on the viewer's left when facing the chest front
    right_of_viewer = {"north": "west", "south": "east", "east": "north", "west": "south"}[facing]
    a_t, b_t = ("right", "left") if along == right_of_viewer else ("left", "right")
    chest(w, x, y, z, facing, items_a, seed, typ=a_t)
    chest(w, x + dx, y, z + dz, facing, items_b, seed + 1, typ=b_t)

def bed(w, x, y, z, facing, color="red"):
    """foot at (x,y,z); head one block toward `facing`."""
    dx, dz = D[facing]
    w.set(x, y, z, f"{color}_bed[facing={facing},occupied=false,part=foot]")
    w.set(x + dx, y, z + dz, f"{color}_bed[facing={facing},occupied=false,part=head]")

def hang_lantern(w, x, y_ceil, z, chain=1, soul=False):
    """y_ceil = the full block the chain hangs from."""
    for i in range(1, chain + 1):
        w.set(x, y_ceil - i, z, "iron_chain[axis=y,waterlogged=false]")
    w.set(x, y_ceil - chain - 1, z, f"{'soul_' if soul else ''}lantern[hanging=true,waterlogged=false]")

def stand_lantern(w, x, y, z):
    w.set(x, y, z, "lantern[hanging=false,waterlogged=false]")

def chair(w, x, y, z, faces, mat="spruce"):
    """a stair seat; `faces` = the way someone sitting looks."""
    w.set(x, y, z, stairs(mat, OPP[faces]))

def table(w, x, y, z, top="spruce", leg="spruce_fence"):
    w.set(x, y, z, f"{top}_slab[type=top,waterlogged=false]" if top else leg)

def lectern(w, x, y, z, facing, bk):
    w.set(x, y, z, f"lectern[facing={facing},has_book=true,powered=false]")
    w.be[(x, y, z)] = ("minecraft:lectern", {"Book": tag.Compound(bk), "Page": tag.Int(0)})

def sign(w, x, y, z, facing, lines, wood="spruce", glow=False):
    """wall sign on the face of the block behind it (facing = away from that block)."""
    w.set(x, y, z, f"{wood}_wall_sign[facing={facing},waterlogged=false]")
    msgs = (list(lines) + ["", "", "", ""])[:4]
    face = tag.Compound({"messages": tag.List[tag.String]([tag.String(m) for m in msgs]),
                         "color": tag.String("black"), "has_glowing_text": tag.Byte(int(glow))})
    back = tag.Compound({"messages": tag.List[tag.String]([tag.String("")] * 4),
                         "color": tag.String("black"), "has_glowing_text": tag.Byte(0)})
    w.be[(x, y, z)] = ("minecraft:sign", {"front_text": face, "back_text": back, "is_waxed": tag.Byte(1)})

def item_frame(w, x, y, z, facing, it=None, glow=False):
    """frame in air cell (x,y,z) on the block behind it; facing = direction the frame looks."""
    dx, dz = D[facing] if facing in D else (0, 0)
    d = {"Facing": tag.Byte(FACING_ID[facing]), "block_pos": (x, y, z), "Fixed": tag.Byte(0),
         "Invisible": tag.Byte(0), "ItemRotation": tag.Byte(0), "ItemDropChance": tag.Float(1.0)}
    if it:
        d["Item"] = tag.Compound(it)
    w.ents.append((x + 0.5 - dx * 0.46875, y + 0.5, z + 0.5 - dz * 0.46875,
                   "minecraft:" + ("glow_item_frame" if glow else "item_frame"), d))

def armor_stand(w, x, y, z, yaw, gear):
    """gear: dict slot->item dict, slots head/chest/legs/feet/mainhand/offhand."""
    eq = {k: tag.Compound(v) for k, v in gear.items()}
    w.ents.append((x + 0.5, y, z + 0.5, "minecraft:armor_stand",
                   {"Rotation": tag.List[tag.Float]([float(yaw), 0.0]), "ShowArms": tag.Byte(1),
                    "equipment": tag.Compound(eq)}))

def flower_pot(w, x, y, z, plant):
    w.set(x, y, z, f"potted_{plant}" if plant else "flower_pot")

def carpet(w, x0, z0, x1, z1, y, color, border=None):
    for x in range(x0, x1 + 1):
        for z in range(z0, z1 + 1):
            edge = border and (x in (x0, x1) or z in (z0, z1))
            w.set(x, y, z, f"{border if edge else color}_carpet")

# ------------------------------------------------------------------ lived-in item pools
R = random.Random
POOLS = {
    "kitchen": [("bread", 9), ("wheat", 23), ("egg", 7), ("sugar", 12), ("cooked_mutton", 5), ("baked_potato", 11),
                ("carrot", 18), ("potato", 26), ("beetroot", 14), ("milk_bucket", 1), ("bowl", 6), ("pumpkin_pie", 3),
                ("cookie", 16), ("apple", 9), ("cocoa_beans", 8), ("honey_bottle", 2), ("salmon", 4), ("dried_kelp", 21),
                ("mushroom_stew", 1), ("cake", 1), ("sweet_berries", 15), ("cod", 6)],
    "pantry": [("wheat", 64), ("potato", 47), ("carrot", 38), ("beetroot", 29), ("apple", 18), ("sugar_cane", 22),
               ("pumpkin", 6), ("melon_slice", 31), ("brown_mushroom", 9), ("red_mushroom", 7), ("egg", 14),
               ("honeycomb", 5), ("sugar", 20), ("dried_kelp_block", 4), ("hay_block", 3)],
    "bedroom": [("white_wool", 3), ("book", 2), ("candle", 4), ("leather_boots", 1), ("paper", 7), ("feather", 2),
                ("string", 5), ("clock", 1), ("bread", 2), ("ink_sac", 1), ("flower_pot", 1), ("dandelion", 3),
                ("emerald", 4), ("gold_nugget", 11), ("leather", 3), ("white_dye", 2), ("bone_meal", 6)],
    "rich_bedroom": [("emerald", 12), ("gold_ingot", 3), ("amethyst_shard", 5), ("book", 4), ("writable_book", 1),
                     ("candle", 6), ("diamond", 1), ("golden_apple", 1), ("clock", 1), ("compass", 1),
                     ("purple_wool", 4), ("cyan_dye", 3), ("honey_bottle", 2), ("cake", 1), ("leather_chestplate", 1),
                     ("music_disc_cat", 1), ("spyglass", 1)],
    "servant": [("bread", 3), ("string", 4), ("white_wool", 2), ("leather_boots", 1), ("candle", 2), ("bone_meal", 3),
                ("paper", 2), ("iron_nugget", 5), ("stick", 6), ("bowl", 2), ("wooden_shovel", 1), ("shears", 1),
                ("brush", 1), ("sweet_berries", 9), ("feather", 4), ("charcoal", 3)],
    "nursery": [("white_wool", 6), ("pink_wool", 4), ("light_blue_wool", 4), ("stick", 5), ("cookie", 12),
                ("feather", 3), ("egg", 2), ("dandelion", 4), ("poppy", 3), ("snowball", 8), ("bone", 1),
                ("lead", 1), ("name_tag", 1), ("painting", 1), ("note_block", 1), ("slime_ball", 2),
                ("music_disc_mall", 1), ("glow_berries", 6)],
    "library": [("book", 19), ("paper", 34), ("feather", 7), ("ink_sac", 9), ("glow_ink_sac", 2), ("writable_book", 2),
                ("map", 3), ("compass", 1), ("candle", 8), ("leather", 6), ("enchanted_book", 1,
                 {"minecraft:stored_enchantments": {"minecraft:mending": 1}}), ("name_tag", 1), ("bookshelf", 2)],
    "alchemy": [("glass_bottle", 23), ("nether_wart", 37), ("blaze_powder", 9), ("redstone", 28), ("glowstone_dust", 19),
                ("sugar", 15), ("spider_eye", 7), ("fermented_spider_eye", 3), ("magma_cream", 4), ("ghast_tear", 1),
                ("glistering_melon_slice", 5), ("golden_carrot", 6), ("rabbit_foot", 2), ("pufferfish", 2),
                ("phantom_membrane", 3), ("gunpowder", 12), ("dragon_breath", 1), ("brown_mushroom", 8),
                ("potion", 1, {"minecraft:potion_contents": {"potion": "minecraft:strong_healing"}}),
                ("potion", 2, {"minecraft:potion_contents": {"potion": "minecraft:long_fire_resistance"}}),
                ("splash_potion", 1, {"minecraft:potion_contents": {"potion": "minecraft:strong_swiftness"}})],
    "guard": [("arrow", 37), ("bread", 6), ("cooked_beef", 4), ("iron_sword", 1), ("bow", 1), ("shield", 1),
              ("leather_helmet", 1), ("chainmail_boots", 1), ("torch", 14), ("iron_ingot", 3), ("string", 6),
              ("lead", 2), ("paper", 3)],
    "confiscated": [("tnt", 2), ("flint_and_steel", 1), ("iron_pickaxe", 1), ("lead", 1), ("emerald", 7),
                    ("gold_nugget", 18), ("shears", 1), ("ender_pearl", 2), ("crossbow", 1), ("stone_sword", 1),
                    ("fishing_rod", 1), ("bone", 4), ("rotten_flesh", 3), ("diamond", 1), ("suspicious_stew", 1),
                    ("name_tag", 1)],
    "cellar": [("coal", 47), ("charcoal", 22), ("cobblestone", 64), ("oak_log", 32), ("spruce_planks", 41),
               ("torch", 29), ("iron_ingot", 9), ("copper_ingot", 17), ("string", 13), ("leather", 8),
               ("wheat", 64), ("hay_block", 8), ("glass_bottle", 12), ("honey_bottle", 6), ("sweet_berries", 24),
               ("bucket", 2), ("water_bucket", 1), ("ladder", 9), ("rail", 7), ("redstone", 11), ("lantern", 3)],
    "treasury": [("gold_block", 12), ("gold_ingot", 64), ("gold_ingot", 41), ("emerald_block", 9), ("emerald", 64),
                 ("diamond", 23), ("raw_gold", 37), ("gold_nugget", 64), ("lapis_block", 6), ("amethyst_shard", 29),
                 ("enchanted_golden_apple", 1), ("golden_apple", 7), ("heart_of_the_sea", 1), ("echo_shard", 3),
                 ("netherite_scrap", 2), ("emerald", 52), ("diamond_block", 2), ("music_disc_pigstep", 1)],
    "war": [("map", 12), ("paper", 27), ("compass", 2), ("recovery_compass", 1), ("spyglass", 1), ("feather", 4),
            ("ink_sac", 3), ("writable_book", 1), ("arrow", 16), ("goat_horn", 1, {"minecraft:instrument": "minecraft:seek_goat_horn"}),
            ("red_banner", 2), ("yellow_banner", 2), ("candle", 6), ("cartography_table", 1)],
    "frames": [("item_frame", 24), ("glow_item_frame", 8), ("map", 16), ("paper", 32), ("compass", 2)],
}

def pick(kind, n, seed, extra=()):
    rnd = R(seed)
    pool = POOLS[kind]
    out = [it for it in rnd.sample(pool, min(n, len(pool)))]
    out = [(i[0], max(1, int(i[1] * rnd.uniform(0.4, 1.0)))) + tuple(i[2:]) if i[1] > 1 else i for i in out]
    return out + list(extra)
