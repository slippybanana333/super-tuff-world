"""Build + check + export the v2 city. python3 export2.py
-> ../out/v2/canyon_city_v2.schem (whole map) + ../out/v2/tiles/tile_<row A-E><col 1-5>.schem (120x120 each),
all with the same paste origin: the player's feet at the south end of the main road (300, 1, 599)."""
import sys, os, time, zipfile
sys.path.insert(0, "/home/user/mesa-town"); sys.path.insert(0, "/home/user/mesa-town/v2")
import pipeline, checks2 as C2

OUT = "/home/user/mesa-town/out/v2/"
ORIGIN = (300, 1, 599)

def main():
    t = time.time()
    city, info, rooms = pipeline.build_all()
    fails, _ = C2.run(city, info, rooms)
    if any(not k.startswith("info") for k in fails):
        sys.exit("checker failed - not exporting")
    w = city.w
    os.makedirs(OUT + "tiles", exist_ok=True)
    w.export(OUT + "canyon_city_v2.schem", origin=ORIGIN, data_version=4554)
    names = []
    for r in range(5):
        for c in range(5):
            x0, z0 = c * 120, r * 120
            nm = f"tile_{'ABCDE'[r]}{c + 1}.schem"
            w.export(OUT + "tiles/" + nm, x0=x0, z0=z0, x1=x0 + 119, z1=z0 + 119, origin=ORIGIN, data_version=4554)
            names.append(nm)
    with zipfile.ZipFile(OUT + "canyon_city_v2_tiles.zip", "w", zipfile.ZIP_DEFLATED) as z:
        for nm in names:
            z.write(OUT + "tiles/" + nm, nm)
    print("exported in", round(time.time() - t, 1), "s;", len(w.be), "block entities,", len(w.ents), "entities")

if __name__ == "__main__":
    main()
