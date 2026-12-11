"""Finish level.dat after the WorldPainter export.
python3 tools/finish_level.py <world_dir> [spawn_y]
 - world border: 20000 x 20000 centred on (0, 0) (the edge of the painted world)
 - overworld generator: flat with NO layers (nothing but air is ever generated past the edge), biome plains and the
   vanilla overworld structure sets as structure_overrides, so eyes of ender and /locate find the structures that
   design/vstruct wrote into the chunks (their positions follow SEED, written into WorldGenSettings.seed);
   the nether and the end stay vanilla
 - spawn (0, spawn_y, 0)
 - level.dat is marked as a 1.21 file (DataVersion 3953): WorldPainter writes the pre-1.21.9 fields (SpawnX.., Border..)
   but stamps them 4671, so 1.21.11 would skip its own LegacyWorldBorderFix / WorldSpawnDataFix and ignore them.
   With 3953 the game upgrades the fields itself on first load.
"""
import sys, os, nbtlib
SEED = 7346128054301977          # must equal design/vstruct/plan.py SEED (structure positions depend on it)
STRUCTURE_SETS = ["villages", "desert_pyramids", "igloos", "jungle_temples", "swamp_huts", "pillager_outposts",
                  "ocean_monuments", "woodland_mansions", "mineshafts", "ruined_portals", "shipwrecks", "ocean_ruins",
                  "buried_treasures", "strongholds", "trail_ruins", "trial_chambers"]
from nbtlib import Compound, Int, Double, Long, Byte, String, List

def finish(world, spawn_y=71, size=20000):
    p = os.path.join(world, "level.dat")
    f = nbtlib.load(p); D = f["Data"]
    D["DataVersion"] = Int(3953)
    D["Version"] = Compound({"Id": Int(3953), "Name": String("1.21"), "Snapshot": Byte(0), "Series": String("main")})
    D["SpawnX"], D["SpawnY"], D["SpawnZ"] = Int(0), Int(spawn_y), Int(0)
    D["SpawnAngle"] = nbtlib.Float(0.0)
    for k, v in dict(BorderCenterX=0.0, BorderCenterZ=0.0, BorderSize=float(size), BorderSizeLerpTarget=float(size),
                     BorderSafeZone=5.0, BorderDamagePerBlock=0.2, BorderWarningBlocks=5.0, BorderWarningTime=15.0).items():
        D[k] = Double(v)
    D["BorderSizeLerpTime"] = Long(0)
    ow = D["WorldGenSettings"]["dimensions"]["minecraft:overworld"]
    ow["generator"] = Compound({"type": String("minecraft:flat"), "settings": Compound({
        "biome": String("minecraft:plains"), "features": Byte(0), "lakes": Byte(0),
        "layers": List[Compound]([]), "structure_overrides": List[String]([String("minecraft:" + s) for s in STRUCTURE_SETS])})})
    D["WorldGenSettings"]["seed"] = Long(SEED)
    D["WorldGenSettings"]["generate_features"] = Byte(1)
    D["LevelName"] = String("Super Tuff World")
    f.save(p)
    return D

if __name__ == "__main__":
    D = finish(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 71)
    print("level.dat finished:", D["DataVersion"], "border", D["BorderSize"], "spawn", D["SpawnX"], D["SpawnY"], D["SpawnZ"],
          nbtlib.serialize_tag(D["WorldGenSettings"]["dimensions"]["minecraft:overworld"]["generator"]))
