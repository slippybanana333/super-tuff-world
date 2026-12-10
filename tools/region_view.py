"""Render a box of the FINISHED world straight from its region files (proof that the stamped builds are in the save).
python3 tools/region_view.py <world_dir> <out.png> x0 z0 x1 z1 ymin ymax [az el] [title]
"""
import os, sys, numpy as np
HERE = os.path.dirname(os.path.realpath(__file__))
sys.path[:0] = [os.path.join(HERE, "..", "lib"), os.path.join(HERE, "..", "lib", "mesa-town"), os.path.join(HERE, "..", "lib", "mesa-town", "v2")]
import anvil as A, mc, showcase as S

def load(world, x0, z0, x1, z1, ymin, ymax):
    R = A.AnvilWorld(world)
    w = mc.World(x1 - x0 + 1, z1 - z0 + 1, ymin, ymax)
    for cx in range(x0 >> 4, (x1 >> 4) + 1):
        for cz in range(z0 >> 4, (z1 >> 4) + 1):
            c = R.chunk(cx, cz, create=False)
            if c is None: continue
            for sec in c["sections"]:
                sy = int(sec["Y"]) * 16
                if sy + 15 < ymin or sy > ymax: continue
                pal, idx = A.section_blocks(sec)
                ids = np.array([w.id(p.replace("minecraft:", "")) if p.split("[")[0].replace("minecraft:", "") not in ("cave_air", "void_air") else 0
                                for p in pal], np.uint16)
                g = ids[idx.reshape(16, 16, 16)].transpose(2, 0, 1)          # [x, y, z]
                ax0, ax1 = max(x0, cx * 16), min(x1, cx * 16 + 15); az0, az1 = max(z0, cz * 16), min(z1, cz * 16 + 15)
                ay0, ay1 = max(ymin, sy), min(ymax, sy + 15)
                w.v[ax0 - x0:ax1 - x0 + 1, ay0 - ymin:ay1 - ymin + 1, az0 - z0:az1 - z0 + 1] = \
                    g[ax0 - cx * 16:ax1 - cx * 16 + 1, ay0 - sy:ay1 - sy + 1, az0 - cz * 16:az1 - cz * 16 + 1]
    return w

if __name__ == "__main__":
    a = sys.argv
    x0, z0, x1, z1, ymin, ymax = map(int, a[3:9])
    az = float(a[9]) if len(a) > 9 else 35.0; el = float(a[10]) if len(a) > 10 else 40.0
    w = load(a[1], x0, z0, x1, z1, ymin, ymax)
    S.render(w, a[2], 0, 0, w.W - 1, w.L - 1, az=az, el=el, width=1800, height=1150, title=a[11] if len(a) > 11 else None,
             sub=f"read back from the region files: x {x0}..{x1}, z {z0}..{z1}")
