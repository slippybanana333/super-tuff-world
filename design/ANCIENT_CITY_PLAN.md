# Ancient city "Hollowmere" + sinkhole access: PLAN (approved with changes; 3D model in ancient_model.py)

Nothing is built. After approval: 3D model / renders only, no world build.

## Geometry
- The sinkhole (220 wide, rim y 71) keeps its two rim ledges. Its shaft (~176 wide) goes down through the rock
  and opens in the cavern roof as an **oculus** at about y 0-6.
- Cavern: 600 across, dome roof up to ~y 0 at the oculus, floor y -50, bedrock y -64.
- City: ~210 across (about the size of a vanilla ancient city; the Canyon City is 600). Low wall at r 104.
- The cavern gets the **deep_dark** biome. In vanilla, deep_dark has no natural mob spawns, so the city is safe to live in.

## Sinkhole access options (pick any)
- **A. Spiral cliff road.** 5 wide, cut into the shaft wall, with railings and lanterns. Walk or ride both ways.
  It ends on the Descent Tower bridge.
- **B. Descent Tower.** A free-standing tower from the city floor up to the oculus lip, with twin bubble-column lifts
  (soul sand up, magma down, about 10 s) and a stair inside.
- **C. Leap of Faith.** A diving board on the rim ledge, about a 100-block drop into the Leap Pool. Water cancels fall damage. Down only.
- **D. Stair in the rock.** An enclosed spiral stair from the surface town to the city gate, with iron doors.
- **E. Minecart spiral.** A rail tunnel with stations at both ends.
- **F. Mine headframe.** A timber tower with a scaffolding column. Rustic and slow.
- Recommended: **A + B + C**.

## City districts (see out/ac_site_plan.png)
- **Centre: THE SILENT GATE.** An original large portal frame of reinforced deepslate on a raised dais, with a reflecting
  moat and a plaza around it, under the oculus light. It cannot be lit (reinforced deepslate is not obsidian).
- **Layout.** A ring avenue plus 4 avenues. Paving is deepslate tiles, with soul-lantern posts.
- **Homes.** ~28 homes (NE + SW quarters), all furnished, with lived-in chests.
- **North-west.** The Archive of Echoes (lore books: the city's story, the Gate, the Warden), the Council House
  (elders, no king) and the Hall of Silence (a wool-hung temple).
- **South-east.** The Market hall (empty player stalls + stockrooms, same rule as Canyon City), the inn "The Muffled Bell",
  and the forge + workshops.
- **South-west.** Gardens: glow berries, moss/azalea, crops under froglight "sun lamps" (light 15) and fish ponds.
  The baths are fed by an aqueduct from a waterfall on the cavern wall.
- **South.** The watch post + arrival court at the foot of the Descent Tower.
- **Sculk is decoration only.** Small sculk and vein patches on old stonework. No sensors, shriekers or catalysts
  anywhere except in the vault.

## The Warden Vault (one working warden "spawner", vanilla mechanics)
- Vanilla has no spawner block for wardens. A warden is summoned by a **sculk shrieker with can_summon=true**, the same
  mechanism as in ancient cities.
- **How it gets triggered.** Either a player steps on the shrieker, or a sculk sensor within 8 blocks picks up a
  vibration a player caused.
- **What happens next.** Each shriek raises that player's warning level. On the 4th, a warden spawns near the shrieker.
  The warning level drops 1 step per 10 minutes without shrieks.
- **Layout.** The vault sits outside the wall to the NW and is reached by a carpeted causeway.
  - Core: a sealed 15x15x9 chamber (room for the warden) with 1 shrieker (can_summon) + 2 sculk sensors on a sculk dais.
  - Shell: 2 solid layers of wool, then deepslate. Wool blocks vibrations (minecraft:occludes_vibration_signals).
    Walking on wool or carpet makes no vibrations (minecraft:dampens_vibrations).
  - No door and no window (glass would let vibrations through). Warning signs and a lore book sit outside.
- **Safety.** It cannot go off by accident: the shrieker only responds to player-caused vibrations, and none reach it
  through the wool.
- **The future trigger.** A player who digs through the wool shell, or opens it up later, wakes it. Not on Peaceful.
- **Not recommended: a monster-spawner cage set to warden.** It is not obtainable in survival, and it spawns whenever a
  player is within 16 blocks. Wool cannot stop that.

## Palettes (out/ac_palettes.png)
1. Deepslate + cyan (classic)
2. Deepslate + copper (warmer)
3. Blackstone + pale oak/quartz (stark)

## Caveats
- **Deep_dark biome.** Placing it underground needs 3D biomes in the export. I have not yet checked whether WorldPainter
  can do this; if it can't, a post-processing step does it.
- **No live testing.** Nothing has been tested in a live game.

## Decisions (user)
- **Access:** only the bubble-column Descent Tower (soul sand up, magma down), running from the city floor (y -50) to the surface (y 71).
  A short bridge links it to the south rim. Roads, the leap of faith and other access options are dropped.
- **Warden room:** ONE sculk shrieker (can_summon) and no sensors. Without sensors it only fires if a player steps on it,
  or if a player brings a sculk sensor within 8 blocks and the wool doesn't block it.
- **Palette 2:** deepslate + copper. All copper is waxed so it stays the same colour. Roofs grade from verdigris at the eaves
  to bright copper at the ridge, with lightning-rod finials and copper lanterns.
- **Portal:** the vanilla ancient-city centrepiece (ancient_city/city_center/city_center_1), copied block for block from
  the game jar. Its one sculk sensor is replaced by chiseled deepslate. A moat ring with 4 bridges surrounds it.

## Revision: real vanilla layout (user: "take an ancient city and edit it, don't create a whole city")
- `design/ancient_jigsaw.py` rebuilds the city with the game's own jigsaw rules and templates (read from the server jar).
- `design/ancient_city_model.py` (seed 3, 88 pieces, same layout as the game) applies the edits:
  - the 16 ruined wall pieces are swapped for their intact twins (same size and joints);
  - no degradation, so the city is intact;
  - sensors and shriekers are removed, catalysts become chiseled deepslate, and ~1 in 12 sculk blocks is kept;
  - floating leftovers are removed;
  - furniture added in covered rooms: beds, chests, tables and crafting stations, plus carpets;
  - copper lanterns hang under roofs and copper lamp posts stand in the streets;
  - the Descent Tower stands in the oculus at (-68, 30), with a bridge to the south rim;
  - the Warden Vault sits outside the city.
- Renders: `out/acv_*.png`; `acv_raw.png` is the unedited vanilla layout for comparison.
