# Super Tuff World: real world build, prep notes

Status: **prepared, not built**. Everything below has been checked in this container unless marked TODO.

## Target
- Minecraft Java **1.21.11** (DataVersion **4671**), world 20,000 x 20,000 blocks, spawn (0,0), heights -64..320.
- Delivered as a world folder (zipped, split into parts under 2 GB for a GitHub Release). No datapacks.
  (This world is a world folder, not a `.schem`: the user asked for "an actual world".)

## Setup in a fresh container
```bash
bash tools/setup.sh      # links /home/user/mesa-town -> lib/mesa-town, fetches the 1.21.11 jar, installs WorldPainter
```
- `tools/get_vanilla.py`: downloads the 1.21.11 server jar from Mojang (sha1-checked) into `~/.cache/super-tuff-world/1.21.11/`.
  Mojang's files stay out of the repo. Every script reads vanilla data (block names, ancient-city templates, trial-spawner configs) from it.
- `lib/mesa-town/`: Canyon City v1 + v2 code (was only in the container before). `blocknames.txt` = 1.21.11 block list.
- WorldPainter 2.27.1 (`/opt/wp-dl/worldpainter/wpscript`), run headless.

## Pipeline (planned)
1. **Layout** `design/layout.py` -> `design/out/height.npy`, `biome.npy` (2000x2000, 10 blocks per pixel, `[z, x]`).
2. **Terrain** with WorldPainter (headless `wpscript`): full-resolution heightmap + biomes, then vanilla-looking
   layers (ores, caves, trees, grass, rivers, beaches). Platform `org.pepsoft.anvil.1.21.11`, min height -64, max 320.
3. **Stamp the builds** into the exported region files with our own Python Anvil writer (TODO: `lib/anvil.py`):
   - Canyon City v2 (`lib/mesa-town/v2/pipeline.build_all()`, plus `layout.flatten_wild`) at centre (5200, 4800).
   - Red Spire maze walls (region 16, centre (7500, 6900)), the sinkhole and the cavern.
   - Hollowmere: `design/ancient_city_model.build()` (vanilla ancient-city layout seed 3, edited), Descent Tower, Warden Vault.
   - Block entities (chests, signs, spawners, vaults, lecterns), entities (villagers, zombie, item frames).
4. **Check**: block names vs 1.21.11, `checks2.py` (Canyon City), walk checks for the maze and Hollowmere,
   lighting/spawn-proofing, chunk round-trip read, renders from the region files.
5. **Package**: zip, split into parts under 2 GB, GitHub Release.

## Facts checked so far
- WorldPainter runs headless here: a 512x512 heightmap exported a 1.21.11 world (level.dat DataVersion 4671, `region/r.0.0.mca`).
  WP chunks: `Status=full`, `sections[*].block_states` palette + data, biomes per section, `yPos=-4`; WP writes chunk DataVersion 2860
  (the game upgrades chunks on load).
- Size: about 5.7 MB per region of bare terrain -> **about 9 GB for 20k x 20k** before trees and caves. Disk free: about 59 GB.
- The ancient-city jigsaw layout (seed 3, 88 pieces) is **identical** on the 1.21.11 jar and the 26.4 jar.
  The 1.21.11 structure files use `Name`/`Properties` in the palette (26.x uses `id`/`properties`); both are read.
- Trial-spawner configs in 1.21.11 are identical to the copies used for Canyon City v2 (28 files).
- All Hollowmere block names are valid in 1.21.11.

## Decisions (user, before the build)
- 20k x 20k pre-generated; past the edge the world ends (world border, nothing generates outside).
- WorldPainter layers for trees, caves, ores, grass.
- Every building furnished and fixed up as lived-in; Hollowmere ruins rebuilt whole; mob-proof lighting.

## Old open questions (answered above)
- Whole 20k x 20k pre-generated (about 9-20 GB download) or a smaller pre-generated core?
- Vegetation and caves through WorldPainter's layers (recommended) or bare terrain?
- Hollowmere review: ruin-shaped vanilla buildings (tall_ruin, medium_ruin) kept as they are, or rebuilt whole?

## Pipeline as built (session 2)
| step | script | notes |
|---|---|---|
| maps | `design/world_maps.py` | 1 block/px, 20000², ~8.5 min on 4 cores; includes the maze walk fix (`design/maze_fix.py`) |
| config | `design/world_config.py` | biome -> WorldPainter biome id, terrain, frost, tree layer |
| terrain | `tools/wp_world.js` + `tools/wphelper/stw/Paint.java` | heightmap import, per-pixel paint, export |
| builds | `design/world_stamp.py` | Canyon Cliff City + Hollowmere written into the region files |
| level.dat | `tools/finish_level.py` | 20k border, void generator outside, spawn (0, 71, 0) |
| all | `tools/build_world.sh [work_dir]` | |

Maze walk check: all passage floor in the maze ring and the centre clearing is reachable from outside (|step| <= 1);
228,658 blocks carved into ramps (max 14 deep), 254,578 sealed pocket cells filled solid.
