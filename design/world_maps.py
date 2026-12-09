"""Full-resolution (1 block/px) maps of the whole 20k x 20k world for WorldPainter.
  out/world/height16.png  16-bit grey, value = block y + 64 (top solid block)
  out/world/biome8.png    8-bit grey, index into layout.NAMES
  out/world/zone8.png     8-bit grey, 0 = normal, 1 = protected (no trees / caves: towns, spawn, maze centre, Hollowmere)
Pixel (0,0) = world (-10000, -10000). The maze square is run through maze_fix (walkable passages, sealed pockets filled).
Run: python3 world_maps.py   (~10-15 min on 4 cores, ~3 GB RAM)
"""
import os, sys, time, json, numpy as np
from multiprocessing import Pool
from PIL import Image
import layout as L
import maze_fix

Image.MAX_IMAGE_PIXELS = None
S = 20000; HALF = S // 2; T = 1000
OUT = os.path.join(L.OUT, "world")
HP, BP = os.path.join(OUT, ".h.i16"), os.path.join(OUT, ".b.u8")

def _tile(job):
    zi, xi = job
    xs = np.arange(xi, xi + T) - HALF + 0.5; zs = np.arange(zi, zi + T) - HALF + 0.5
    hh, bb = L.fine(xs, zs)                                  # [x, z]
    H = np.memmap(HP, np.int16, "r+", shape=(S, S)); B = np.memmap(BP, np.uint8, "r+", shape=(S, S))
    H[zi:zi + T, xi:xi + T] = np.floor(hh).astype(np.int16).T
    B[zi:zi + T, xi:xi + T] = bb.astype(np.uint8).T
    H.flush(); B.flush()
    return job

def zones():
    Z = np.zeros((S, S), np.uint8)
    def disc(x, z, r):
        x0, x1 = max(0, x + HALF - r), min(S, x + HALF + r); z0, z1 = max(0, z + HALF - r), min(S, z + HALF + r)
        zz, xx = np.mgrid[z0:z1, x0:x1]
        Z[z0:z1, x0:x1][np.hypot(xx - HALF - x + .5, zz - HALF - z + .5) < r] = 1
    sp = L.SPEC["spawn"]; disc(sp["x"], sp["z"], 48)
    for t in L.SPEC["towns"]:
        disc(t["x"], t["z"], t.get("flat_radius", t["size"] // 2) + 40)
    m = L.SPEC["maze"]; disc(m["x"], m["z"], m["sinkhole"]["cavern_r"] + 80)   # sinkhole + Hollowmere cavern
    return Z

def main():
    t0 = time.time(); os.makedirs(OUT, exist_ok=True)
    L.build(); print("layout built", round(time.time() - t0), flush=True)
    np.memmap(HP, np.int16, "w+", shape=(S, S)).flush(); np.memmap(BP, np.uint8, "w+", shape=(S, S)).flush()
    jobs = [(z, x) for z in range(0, S, T) for x in range(0, S, T)]
    with Pool(4) as p:
        for k, _ in enumerate(p.imap_unordered(_tile, jobs)):
            if k % 40 == 0: print(f"tiles {k}/{len(jobs)} {round(time.time() - t0)}s", flush=True)
    H = np.array(np.memmap(HP, np.int16, "r", shape=(S, S))); B = np.array(np.memmap(BP, np.uint8, "r", shape=(S, S)))
    m = L.SPEC["maze"]; R = m["rmax"] + 60
    x0, z0 = m["x"] - R, m["z"] - R
    a, b = max(0, z0 + HALF), min(S, z0 + HALF + 2 * R); c, d = max(0, x0 + HALF), min(S, x0 + HALF + 2 * R)
    fixed, st = maze_fix.fix(H[a:b, c:d], c - HALF, a - HALF)      # clamped to the world edge
    H[a:b, c:d] = fixed
    print("maze fixed", round(time.time() - t0), flush=True)
    Image.fromarray(np.clip(H.astype(np.int32) + 64, 0, 383).astype(np.uint16)).save(os.path.join(OUT, "height16.png"))
    Image.fromarray(B).save(os.path.join(OUT, "biome8.png")); B.tofile(os.path.join(OUT, "biome8.raw"))
    Zn = zones(); Image.fromarray(Zn).save(os.path.join(OUT, "zone8.png")); Zn.tofile(os.path.join(OUT, "zone8.raw"))
    json.dump(dict(size=S, origin=[-HALF, -HALF], names=L.NAMES, maze_fix=st, hmin=int(H.min()), hmax=int(H.max()),
                   secs=round(time.time() - t0)), open(os.path.join(OUT, "maps.json"), "w"), indent=1)
    os.remove(HP); os.remove(BP)
    print("done", round(time.time() - t0), "h", H.min(), H.max(), flush=True)

if __name__ == "__main__":
    main()
