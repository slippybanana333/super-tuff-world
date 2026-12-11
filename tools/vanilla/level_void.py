"""After the real vanilla pre-generation: make the overworld END at the world border.

python3 tools/vanilla/level_void.py <world_dir>

The overworld keeps its vanilla generator type, biome source and seed. Only its noise settings are replaced by an inline
copy of the vanilla minecraft:overworld settings (read from the 1.21.11 server jar at run time) where the terrain density
is constant -1 (pure air), with no aquifers, ore veins or sea. So:
 - every chunk inside the 20k border is already generated (by Minecraft itself) and is kept as is;
 - a chunk past the border, if one is ever loaded, generates as empty void;
 - biomes and structure placement still come from the same seed and the same biome source, so eyes of ender and /locate
   point at the real strongholds / villages that were generated (the workflow checks /locate before and after).
"""
import json, os, sys, zipfile
import nbtlib
from nbtlib import tag
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import get_vanilla

def to_nbt(v):
    if isinstance(v, bool): return tag.Byte(int(v))
    if isinstance(v, int): return tag.Int(v) if -2**31 <= v < 2**31 else tag.Long(v)
    if isinstance(v, float): return tag.Double(v)
    if isinstance(v, str): return tag.String(v)
    if isinstance(v, dict): return tag.Compound({k: to_nbt(x) for k, x in v.items()})
    if isinstance(v, list):
        items = [to_nbt(x) for x in v]
        if not items: return tag.List[tag.Compound]([])
        t = type(items[0])
        if any(type(i) is not t for i in items):          # NBT lists are homogeneous: numbers -> all Double
            if all(isinstance(x, (int, float)) and not isinstance(x, bool) for x in v):
                return tag.List[tag.Double]([tag.Double(float(x)) for x in v])
            raise ValueError(f"mixed list {v[:4]}")
        return tag.List[t](items)
    raise TypeError(type(v))

def void_settings():
    z = zipfile.ZipFile(get_vanilla.jar_path())
    s = json.loads(z.read("data/minecraft/worldgen/noise_settings/overworld.json"))
    s["noise_router"]["final_density"] = -1.0          # air everywhere
    s["aquifers_enabled"] = False
    s["ore_veins_enabled"] = False
    s["sea_level"] = -64                                 # no sea, and no lava sheet (that sits below min(-54, sea level))
    s["default_fluid"] = {"Name": "minecraft:air"}
    return s

def main(world):
    p = os.path.join(world, "level.dat")
    f = nbtlib.load(p); D = f["Data"]
    ow = D["WorldGenSettings"]["dimensions"]["minecraft:overworld"]
    g = ow["generator"]
    assert str(g["type"]) == "minecraft:noise", f"overworld generator is {g['type']}, expected minecraft:noise"
    print("before:", str(g["settings"])[:80], "| biome source:", nbtlib.serialize_tag(g["biome_source"])[:120])
    g["settings"] = to_nbt(void_settings())
    f.save(p)
    print("overworld noise settings replaced by the inline void copy (final_density -1); seed",
          int(D["WorldGenSettings"]["seed"]), "| spawn", nbtlib.serialize_tag(D.get("spawn", tag.Compound())),
          "| world_border", nbtlib.serialize_tag(D.get("world_border", tag.Compound()))[:160])

if __name__ == "__main__":
    main(sys.argv[1])
