# Super Tuff World - download

A 20,000 x 20,000 world for **Minecraft Java 1.21.11**, as 40 zip files (each under 100 MB).
Every zip is complete on its own: extracting all of them into the same place builds one `Super Tuff World/` folder.

## Server with "pull from URL" (e.g. PebbleHost file manager)
The repository must be **public** while the server downloads (the server can't log in to GitHub).
1. Stop the server.
2. In the file manager, go to the server's main folder.
3. For every link in **URLS.txt** (all 40): pull it from the URL, then right-click it -> **Unarchive / Extract**, then delete the zip.
4. Set `level-name=Super Tuff World` in `server.properties` and start the server.
5. Make the repository private again if you want.

## Single player
Download all 40 zips (or the whole branch: green Code button -> Download ZIP), extract them all into `.minecraft/saves/`.

## What's in it
- Spawn (0, 71, 0). Canyon Cliff City gate (5200, 5099). Red Spire Maze centre (7500, 6900); its sinkhole leads to Hollowmere (y -50).
- World border 20,000 centred on 0,0; nothing generates beyond it.

## Notes
- Not tested in a live game yet. If the border is missing: `/worldborder center 0 0` then `/worldborder set 20000`.
- The castle armory chests are empty on purpose.
- `SHA256SUMS.txt` lists checksums of every zip.
