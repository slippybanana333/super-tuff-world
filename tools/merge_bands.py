"""Merge WorldPainter band exports (tools/wp_world.js) into one world folder.
python3 tools/merge_bands.py <wp_out_dir> <world_dir>
Moves (not copies) region/entity files; band_00 supplies level.dat etc. Chunks in the first and last chunk row of
each band get isLightOn=0 so the game relights the seams (each band's light was computed without its neighbours).
"""
import os, sys, glob, shutil, re
sys.path.insert(0, os.path.join(os.path.dirname(os.path.realpath(__file__)), "..", "lib"))
import anvil as A
from nbtlib import tag

def main(src, dst):
    bands = sorted(glob.glob(os.path.join(src, "band_*")))
    assert bands and all(os.path.exists(os.path.join(b, "DONE")) for b in bands), "not all bands are DONE"
    os.makedirs(dst, exist_ok=True)
    first = glob.glob(os.path.join(bands[0], "*/"))[0]
    for f in os.listdir(first):
        p = os.path.join(first, f)
        if os.path.isfile(p) and not os.path.exists(os.path.join(dst, f)):
            shutil.copy2(p, os.path.join(dst, f))
    seam_rows = set()
    for b in bands:
        wd = glob.glob(os.path.join(b, "*/"))[0]
        rz = set()
        for kind in ("region", "entities"):
            os.makedirs(os.path.join(dst, kind), exist_ok=True)
            for f in glob.glob(os.path.join(wd, kind, "*.mca")):
                t = os.path.join(dst, kind, os.path.basename(f))
                assert not os.path.exists(t), f"overlap: {t}"
                shutil.move(f, t)
                if kind == "region": rz.add(int(re.match(r"r\.(-?\d+)\.(-?\d+)\.mca", os.path.basename(f)).group(2)))
        if rz:
            seam_rows |= {min(rz) * 32, max(rz) * 32 + 31}
    print("merged", len(bands), "bands; seam chunk rows", len(seam_rows), flush=True)
    W = A.AnvilWorld(dst); n = 0
    rows_by_region = {}
    for cz in seam_rows: rows_by_region.setdefault(cz >> 5, set()).add(cz & 31)
    for f in sorted(glob.glob(os.path.join(dst, "region", "*.mca"))):
        rx, rzz = map(int, re.match(r"r\.(-?\d+)\.(-?\d+)\.mca", os.path.basename(f)).groups())
        if rzz not in rows_by_region: continue
        R = W.region(rx, rzz)
        for lz in rows_by_region[rzz]:
            for lx in range(32):
                c = R.get(lx, lz)
                if c is None: continue
                c["isLightOn"] = tag.Byte(0); R.put(lx, lz, c); n += 1
        R.save(); W.regions.clear()
    print("seam chunks set to relight:", n)

if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
