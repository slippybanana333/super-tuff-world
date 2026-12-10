"""Writes the WorldPainter config (tools/wp_world.js input) for the world maps.
python3 world_config.py <height16.png> <biome8.raw> <zone8.raw> <out_dir> [shift_x shift_z w h] > config.json
"""
import json, sys
import layout as L

# biome: (WorldPainter biome id, terrain, frost, tree layer + density 0-15)
WP = {
    "plains":          (1,   "GRASS",      0, ("Deciduous", 1)),
    "forest":          (4,   "GRASS",      0, ("Deciduous", 10)),
    "birch_forest":    (27,  "GRASS",      0, ("Deciduous", 9)),
    "dark_forest":     (29,  "GRASS",      0, ("Deciduous", 15)),
    "taiga":           (5,   "PODZOL",     0, ("Pine", 10)),
    "snowy_taiga":     (30,  "GRASS",      1, ("Pine", 8)),
    "snowy_plains":    (12,  "GRASS",      1, None),
    "ice_spikes":      (140, "DEEP_SNOW",  1, None),
    "jagged_peaks":    (251, "STONE",      1, None),
    "frozen_peaks":    (249, "STONE",      1, None),
    "windswept_hills": (3,   "STONE_MIX",  0, ("Pine", 3)),
    "meadow":          (252, "GRASS",      0, ("Deciduous", 1)),
    "cherry_grove":    (246, "GRASS",      0, ("Deciduous", 4)),
    "savanna":         (35,  "GRASS",      0, ("Deciduous", 2)),
    "badlands":        (37,  "MESA",       0, None),
    "eroded_badlands": (165, "MESA",       0, None),
    "wooded_badlands": (38,  "MESA",       0, ("Deciduous", 3)),
    "desert":          (2,   "DESERT",     0, None),
    "swamp":           (6,   "GRASS",      0, ("Swamp", 8)),
    "mangrove_swamp":  (247, "MUD",        0, ("Swamp", 10)),
    "jungle":          (21,  "GRASS",      0, ("Jungle", 12)),
    "mushroom_fields": (14,  "MYCELIUM",   0, None),
    "ocean":           (0,   "GRAVEL",     0, None),
    "deep_ocean":      (24,  "GRAVEL",     0, None),
    "warm_ocean":      (44,  "SAND",       0, None),
    "river":           (7,   "SAND",       0, None),
    "beach":           (16,  "BEACHES",    0, None),
    "snowy_beach":     (26,  "BEACHES",    1, None),
}
assert list(WP) == L.NAMES, "biome table out of step with layout.NAMES"

def config(height, biome, zone, out, w=20000, h=20000, shift=(-10000, -10000), name="Super Tuff World"):
    return dict(height=height, biome_raw=biome, zone_raw=zone, w=w, h=h, out=out, name=name, shift=list(shift), water=62,
                platform="org.pepsoft.anvil.1.21.11",
                biomes=[dict(wp_id=v[0], terrain=v[1], frost=v[2], tree=list(v[3]) if v[3] else None) for v in WP.values()],
                caves={"Caves": 10, "Caverns": 6, "Chasms": 3}, resources=8)

if __name__ == "__main__":
    a = sys.argv[1:]
    sh = (int(a[4]), int(a[5])) if len(a) > 5 else (-10000, -10000)
    wh = (int(a[6]), int(a[7])) if len(a) > 7 else (20000, 20000)
    print(json.dumps(config(a[0], a[1], a[2], a[3], *wh, shift=sh), indent=1))
